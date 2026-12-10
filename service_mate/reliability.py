"""Persistent per-tool retry and circuit-breaker support for V34."""

from collections import deque
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from random import Random
import sqlite3
import time
from typing import Callable

from .contracts import Outcome, ToolResult


RETRY_DELAY_SECONDS = 0.150
MAX_FAILURES = 3
CIRCUIT_RESET_SECONDS = 31.0
FAILURE_TOOLS = frozenset({"get_bill", "get_outage", "submit_reading"})


class CircuitOpenError(RuntimeError):
    """The tool is blocked while its persisted circuit is open."""


class FailureSimulator:
    """Choose faults by seed or by an explicit sequence of backend attempts."""

    def __init__(self, rate: float = 0.0, seed: int = 34, scripts: tuple[str, ...] = ()):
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
        script = self.scripts.get(tool)
        if script:
            step = script.popleft()
            return None if step == "ok" else step
        if self.rate and self.random.random() < self.rate:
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
    def __init__(self, connection: sqlite3.Connection, failures: FailureSimulator | None = None):
        self.connection = connection
        self.failures = failures

    def _utcnow(self) -> datetime:
        return datetime.now(timezone.utc)

    def _row(self, tool_name: str) -> sqlite3.Row:
        row = self.connection.execute(
            "SELECT * FROM tool_circuits WHERE tool_name = ?",
            (tool_name,),
        ).fetchone()
        if row is None:
            now = self._utcnow().isoformat()
            self.connection.execute(
                """INSERT INTO tool_circuits
                   (tool_name, state, consecutive_failures, opened_at, updated_at)
                   VALUES (?, 'CLOSED', 0, NULL, ?)""",
                (tool_name, now),
            )
            self.connection.commit()
            row = self.connection.execute(
                "SELECT * FROM tool_circuits WHERE tool_name = ?",
                (tool_name,),
            ).fetchone()
        return row

    def _record_success(self, tool_name: str) -> None:
        now = self._utcnow().isoformat()
        self.connection.execute(
            """UPDATE tool_circuits
               SET state = 'CLOSED', consecutive_failures = 0,
                   opened_at = NULL, updated_at = ?
               WHERE tool_name = ?""",
            (now, tool_name),
        )
        self.connection.commit()

    def _record_failure(self, tool_name: str) -> int:
        row = self._row(tool_name)
        failures = row["consecutive_failures"] + 1
        now = self._utcnow()
        opened_at = row["opened_at"]
        if failures >= MAX_FAILURES:
            opened_at = now.isoformat()
            state = "OPEN"
        else:
            state = row["state"]
        self.connection.execute(
            """UPDATE tool_circuits
               SET state = ?, consecutive_failures = ?, opened_at = ?, updated_at = ?
               WHERE tool_name = ?""",
            (state, failures, opened_at, now.isoformat(), tool_name),
        )
        self.connection.commit()
        return failures

    def call(
        self, tool_name: str, operation: Callable[[], object], *,
        on_attempt: Callable[[ToolAttempt], None] | None = None,
        recover_timeout: Callable[[], object | None] | None = None,
        on_circuit_open: Callable[[], None] | None = None,
    ) -> ReliabilityResult:
        """Retry backend failures and reconcile a timed-out write before retrying it."""
        row = self._row(tool_name)
        probe = False
        if row["state"] == "OPEN":
            if row["opened_at"]:
                opened = datetime.fromisoformat(row["opened_at"])
                if opened.tzinfo is None:
                    opened = opened.replace(tzinfo=timezone.utc)
                if self._utcnow() - opened < timedelta(seconds=CIRCUIT_RESET_SECONDS):
                    raise CircuitOpenError(tool_name)
                probe = True

        limit = 1 if probe else MAX_FAILURES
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

            failures = self._record_failure(tool_name)
            if failures >= MAX_FAILURES and on_circuit_open is not None:
                on_circuit_open()
            if attempt == limit or failures >= MAX_FAILURES or status == "RECONCILIATION_FAILED":
                break
            time.sleep(RETRY_DELAY_SECONDS)

        raise RuntimeError(f"{tool_name} failed.") from error
