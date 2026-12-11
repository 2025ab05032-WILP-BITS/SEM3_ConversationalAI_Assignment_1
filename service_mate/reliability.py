"""Persistent per-tool retry and circuit-breaker support for V34."""

from collections import deque
from dataclasses import dataclass
from datetime import datetime, timezone
from math import ceil
from random import Random
import sqlite3
import time
from typing import Callable

from .contracts import Outcome, ToolResult


RETRY_DELAY_SECONDS = 0.150
MAX_FAILURES = 3
CIRCUIT_RESET_SECONDS = 31.0
DEFAULT_FAILURE_RATE = 0.20
DEFAULT_FAILURE_SEED = 34
FAILURE_TOOLS = frozenset({
    "get_bill", "get_outage", "prepare_reading", "submit_reading", "get_reading_receipt", "cancel_reading",
    "get_bill_review", "file_bill_review",
})


class CircuitOpenError(RuntimeError):
    """The tool is blocked while its persisted circuit is open."""

    def __init__(self, tool_name: str, retry_after: int):
        """Carry the affected tool and wait time back to the caller when a circuit blocks a call."""
        super().__init__(tool_name)
        self.retry_after = retry_after


class FailureSimulator:
    """Choose faults by seed or by an explicit sequence of backend attempts."""

    def __init__(self, rate: float = 0.0, seed: int = DEFAULT_FAILURE_SEED, scripts: tuple[str, ...] = ()):
        """Set up repeatable fault sampling and validate any scripted faults for individual tools."""
        if not 0 <= rate <= 1:
            raise ValueError("Failure rate must be between 0 and 1.")
        self.rate = rate
        self.random = Random(seed)
        self.scripts: dict[str, deque[str]] = {}
        for script in scripts:
            tool, separator, steps = script.partition("=")
            if not separator or tool not in FAILURE_TOOLS or tool in self.scripts:
                raise ValueError("Specify one failure script per supported tool as TOOL=STEP,STEP.")
            allowed = {"ok", "fail"}
            if tool == "submit_reading":
                allowed.add("commit-timeout")
            sequence = steps.split(",")
            if any(step not in allowed for step in sequence):
                raise ValueError(f"Invalid step in the failure script for {tool}.")
            self.scripts[tool] = deque(sequence)

    def next_fault(self, tool: str) -> str | None:
        """Take the next scripted fault for a tool or sample one from the configured failure rate."""
        script = self.scripts.get(tool)
        if script:
            step = script.popleft()
            return None if step == "ok" else step
        if tool in FAILURE_TOOLS and self.rate and self.random.random() < self.rate:
            return "fail"
        return None


@dataclass(frozen=True)
class ReliabilityResult:
    value: object
    attempts: int


@dataclass(frozen=True)
class ToolAttempt:
    number: int
    status: str
    probe: bool
    fault: str | None
    error: str | None


class ReliabilityController:
    def __init__(self, connection: sqlite3.Connection, failures: FailureSimulator | None = None, *,
                 retry: bool = True, circuit: bool = True):
        """Set up tool retries and circuit tracking against the shared database."""
        self.connection = connection
        self.failures = failures
        self.retry = retry
        self.circuit = circuit

    def _utcnow(self) -> datetime:
        """Use UTC for all circuit timestamps and cooldown checks."""
        return datetime.now(timezone.utc)

    def _row(self, tool_name: str) -> sqlite3.Row:
        """Load a tool's circuit state, creating a closed circuit on first use."""
        row = self.connection.execute(
            "SELECT * FROM tool_circuits WHERE tool_name = ?",
            (tool_name,),
        ).fetchone()
        if row is None:
            now = self._utcnow().isoformat()
            self.connection.execute(
                """INSERT INTO tool_circuits
                   (tool_name, state, consecutive_failures, opened_at, updated_at)
                   VALUES (?, 'CLOSED', 0, NULL, ?) ON CONFLICT(tool_name) DO NOTHING""",
                (tool_name, now),
            )
            self.connection.commit()
            row = self.connection.execute(
                "SELECT * FROM tool_circuits WHERE tool_name = ?",
                (tool_name,),
            ).fetchone()
        return row

    def _record_success(self, tool_name: str) -> None:
        """Close the tool's circuit and reset its failure streak after a successful call."""
        now = self._utcnow().isoformat()
        self.connection.execute(
            """UPDATE tool_circuits
               SET state = 'CLOSED', consecutive_failures = 0,
                   opened_at = NULL, updated_at = ?
               WHERE tool_name = ?""",
            (now, tool_name),
        )
        self.connection.commit()

    def _record_failure(self, tool_name: str) -> tuple[int, bool]:
        """Persist a failed attempt and report whether it opened the circuit."""
        now = self._utcnow().isoformat()
        with self.connection:
            result = self.connection.execute(
                """UPDATE tool_circuits SET consecutive_failures = consecutive_failures + 1,
                   state = CASE WHEN ? AND consecutive_failures + 1 >= ? THEN 'OPEN' ELSE 'CLOSED' END,
                   opened_at = CASE WHEN ? AND consecutive_failures + 1 >= ? THEN ? ELSE NULL END,
                   updated_at = ?
                   WHERE tool_name = ? RETURNING consecutive_failures, state""",
                (self.circuit, MAX_FAILURES, self.circuit, MAX_FAILURES, now, now, tool_name),
            ).fetchone()
        return result["consecutive_failures"], result["state"] == "OPEN"

    def _claim_probe(self, tool_name, row) -> None:
        now = self._utcnow()
        if row["opened_at"]:
            opened = datetime.fromisoformat(row["opened_at"])
            if opened.tzinfo is None:
                opened = opened.replace(tzinfo=timezone.utc)
            remaining = ceil(CIRCUIT_RESET_SECONDS - (now - opened).total_seconds())
            if remaining > 0:
                raise CircuitOpenError(tool_name, remaining)
        # One connection can claim an expired circuit. A crashed probe ages out again.
        with self.connection:
            claimed = self.connection.execute(
                """UPDATE tool_circuits SET opened_at = ? WHERE tool_name = ?
                   AND state = 'OPEN' AND opened_at IS ?""",
                (now.isoformat(), tool_name, row["opened_at"]),
            ).rowcount
        if not claimed:
            raise CircuitOpenError(tool_name, ceil(CIRCUIT_RESET_SECONDS))

    def call(
        self, tool_name: str, operation: Callable[[], object], *,
        on_attempt: Callable[[ToolAttempt], None] | None = None,
        recover_timeout: Callable[[], object | None] | None = None,
        on_circuit_open: Callable[[], None] | None = None,
    ) -> ReliabilityResult:
        """Retry backend failures and reconcile a timed-out write before retrying it."""
        row = self._row(tool_name)
        probe = self.circuit and row["state"] == "OPEN"
        if probe:
            self._claim_probe(tool_name, row)

        limit = 1 if probe or not self.retry else MAX_FAILURES
        for attempt in range(1, limit + 1):
            scheduled = self.failures.next_fault(tool_name) if self.failures else None
            fault = None
            error = None
            status = "SUCCESS"
            try:
                if scheduled == "fail":
                    fault = scheduled
                    raise ConnectionError("Simulated backend failure.")
                value = operation()
                if (scheduled == "commit-timeout" and isinstance(value, ToolResult)
                        and value.code is Outcome.READING_SUBMITTED):
                    fault = scheduled
                    raise TimeoutError("Simulated lost response after commit.")
            except Exception as exc:
                status = "FAILED"
                error = exc
                if isinstance(exc, TimeoutError) and recover_timeout is not None:
                    try:
                        receipt = recover_timeout()
                    except (sqlite3.Error, OSError) as lookup_error:
                        status = "RECONCILIATION_FAILED"
                        error = lookup_error
                    else:
                        if receipt is not None:
                            value = receipt
                            status = "RECOVERED"

            if on_attempt is not None:
                on_attempt(ToolAttempt(attempt, status, probe, fault,
                                       type(error).__name__ if error is not None else None))
            if status in {"SUCCESS", "RECOVERED"}:
                self._record_success(tool_name)
                return ReliabilityResult(value, attempt)

            _, opened = self._record_failure(tool_name)
            if opened and on_circuit_open is not None:
                on_circuit_open()
            if attempt == limit or opened or status == "RECONCILIATION_FAILED":
                break
            time.sleep(RETRY_DELAY_SECONDS)

        raise RuntimeError(f"{tool_name} failed.") from error
