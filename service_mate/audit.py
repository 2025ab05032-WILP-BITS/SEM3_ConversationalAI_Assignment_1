"""Append structured audit events without recording customer input or model text."""

from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
from typing import TextIO


def customer_reference(customer_id: str) -> str:
    """Return a 12-character hex digest that identifies a customer without storing their ID."""
    return sha256(f"servicemate:{customer_id}".encode("utf-8")).hexdigest()[:12]


class AuditLog:
    def __init__(self, stream: TextIO, session_id: str):
        """Initialise the log with an output stream and a unique session identifier."""
        self.stream = stream
        self.session_id = session_id
        self.event_index = 0

    def emit(self, event: str, *, turn_index: int | None = None, **fields) -> None:
        """Write a single structured audit entry to the stream and flush immediately."""
        self.event_index += 1
        entry = {
            "schema_version": 1,
            "event_id": f"{self.session_id}:{self.event_index}",
            "ts_utc": datetime.now(timezone.utc).isoformat(timespec="milliseconds"),
            "session_id": self.session_id,
            "event": event,
            "turn_index": turn_index,
            **fields,
        }
        self.stream.write(json.dumps(entry, ensure_ascii=True) + "\n")
        self.stream.flush()


def open_log(path: Path) -> TextIO:
    """Create missing parent directories and open the log file in append mode."""
    path.parent.mkdir(parents=True, exist_ok=True)
    return path.open("a", encoding="utf-8")
