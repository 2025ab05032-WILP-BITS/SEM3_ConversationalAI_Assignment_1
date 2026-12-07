"""Persistent per-tool retry and circuit-breaker support for V34."""

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
import sqlite3
import time


RETRY_DELAY_SECONDS = 0.150
MAX_FAILURES = 3
CIRCUIT_RESET_SECONDS = 31.0


class CircuitOpenError(RuntimeError):
    """The tool is blocked while its persisted circuit is open."""


@dataclass(frozen=True)
class ReliabilityResult:
    value: object
    attempts: int


class ReliabilityController:
    def __init__(self, connection: sqlite3.Connection):
        self.connection = connection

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

    def call(self, tool_name: str, operation):
        """Call once as part of a retry sequence; return value plus physical attempts."""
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

        last_error = None
        attempts = 0
        for attempt in range(1, (2 if probe else MAX_FAILURES + 1)):
            attempts = attempt
            try:
                value = operation()
            except (sqlite3.Error, TimeoutError, OSError) as error:
                last_error = error
                failures = self._record_failure(tool_name)
                if failures >= MAX_FAILURES:
                    break
                if attempt < MAX_FAILURES:
                    time.sleep(RETRY_DELAY_SECONDS)
                continue
            except Exception as error:
                last_error = error
                failures = self._record_failure(tool_name)
                if failures >= MAX_FAILURES:
                    break
                if attempt < MAX_FAILURES:
                    time.sleep(RETRY_DELAY_SECONDS)
                continue

            self._record_success(tool_name)
            return ReliabilityResult(value, attempts)

        raise RuntimeError(str(last_error) if last_error else f"{tool_name} failed")
