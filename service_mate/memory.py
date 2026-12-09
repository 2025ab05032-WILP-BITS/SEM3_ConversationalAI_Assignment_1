"""Session-scoped short-term history and approved customer preferences."""

from datetime import date
import sqlite3


PREFERENCE_KEYS = frozenset({"preferred_area", "reply_style"})
FIRST_SERVICE_QUESTION = "What was the first service I asked about in this session?"
FIRST_SERVICE_WINDOW = 6


def recall_first_service(entries: list[dict]) -> str | None:
    """Return the first service only when retained turns establish it."""
    for expected, entry in enumerate(sorted(entries, key=lambda row: row["turn_index"]), 1):
        if entry["turn_index"] != expected:
            return None
        if entry["summary_code"] != "conversation":
            return entry["summary_code"]
    return None


class MemoryStore:
    def __init__(self, connection: sqlite3.Connection, customer_id: str, session_id: str):
        self.connection = connection
        self.customer_id = customer_id
        self.session_id = session_id

    def record_turn(self, turn_index: int, session_date: date, summary: str,
                    outcomes: tuple[str, ...] = ()) -> None:
        self.connection.execute(
            """INSERT OR REPLACE INTO conversation_turns
               (customer_id, session_id, turn_index, session_date, summary_code, outcomes)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (self.customer_id, self.session_id, turn_index, session_date.isoformat(),
             summary[:80], ",".join(outcomes)[:240]),
        )
        self.connection.commit()

    def first_service(self, *, current_session: bool = False) -> str | None:
        if current_session:
            return recall_first_service(self.short_history(limit=FIRST_SERVICE_WINDOW))
        row = self.connection.execute(
            """SELECT summary_code FROM conversation_turns
               WHERE customer_id = ? AND summary_code != 'conversation'
               ORDER BY session_date, conversation_turn_id LIMIT 1""",
            (self.customer_id,),
        ).fetchone()
        return row["summary_code"] if row is not None else None

    def last_service(self) -> str | None:
        row = self.connection.execute(
            """SELECT summary_code FROM conversation_turns
               WHERE customer_id = ? AND summary_code != 'conversation'
               ORDER BY session_date DESC, conversation_turn_id DESC LIMIT 1""",
            (self.customer_id,),
        ).fetchone()
        return row["summary_code"] if row is not None else None

    def short_history(self, limit: int = FIRST_SERVICE_WINDOW, policy: str = "recency") -> list[dict]:
        if policy not in {"recency", "relevance"}:
            raise ValueError("Memory policy must be recency or relevance.")
        if limit < 0:
            raise ValueError("Memory limit must be nonnegative.")

        rows = self.connection.execute(
            """SELECT turn_index, session_date, summary_code, outcomes
               FROM conversation_turns WHERE customer_id = ? AND session_id = ?
               ORDER BY CASE WHEN ? = 'relevance'
                   AND (outcomes LIKE '%OUTAGE%' OR summary_code LIKE '%outage%') THEN 0 ELSE 1 END,
                   turn_index DESC LIMIT ?""",
            (self.customer_id, self.session_id, policy, limit),
        ).fetchall()
        return [dict(row) for row in (reversed(rows) if policy == "recency" else rows)]

    def get_preference(self, key: str) -> str | None:
        if key not in PREFERENCE_KEYS:
            raise ValueError("Unknown preference key.")
        row = self.connection.execute(
            """SELECT value FROM customer_preferences
               WHERE customer_id = ? AND key = ? AND consented = 1""",
            (self.customer_id, key),
        ).fetchone()
        return row["value"] if row is not None else None

    def propose_preference(self, key: str, value: str, session_date: date) -> str:
        if key not in PREFERENCE_KEYS:
            raise ValueError("Unknown preference key.")
        self.connection.execute(
            """INSERT INTO pending_preferences
               (customer_id, key, value, proposed_date)
               VALUES (?, ?, ?, ?)""",
            (self.customer_id, key, value, session_date.isoformat()),
        )
        self.connection.commit()
        return value

    def approve_pending(self, key: str | None = None) -> str | None:
        if key is None:
            row = self.connection.execute(
                """SELECT key, value, proposed_date FROM pending_preferences
                   WHERE customer_id = ? ORDER BY rowid DESC LIMIT 1""",
                (self.customer_id,),
            ).fetchone()
        else:
            row = self.connection.execute(
                """SELECT key, value, proposed_date FROM pending_preferences
                   WHERE customer_id = ? AND key = ? ORDER BY rowid DESC LIMIT 1""",
                (self.customer_id, key),
            ).fetchone()
        if row is None:
            return None
        self.connection.execute(
            """INSERT INTO customer_preferences (customer_id, key, value, consented, updated_date)
               VALUES (?, ?, ?, 1, ?)
               ON CONFLICT(customer_id, key) DO UPDATE SET
               value = excluded.value, consented = 1, updated_date = excluded.updated_date""",
            (self.customer_id, row["key"], row["value"], row["proposed_date"]),
        )
        self.connection.execute(
            "DELETE FROM pending_preferences WHERE customer_id = ? AND key = ?",
            (self.customer_id, row["key"]),
        )
        self.connection.commit()
        return row["value"]

    def decline_pending(self) -> None:
        self.connection.execute(
            "DELETE FROM pending_preferences WHERE customer_id = ?",
            (self.customer_id,),
        )
        self.connection.commit()

    def forget_all(self) -> None:
        self.connection.execute(
            "DELETE FROM customer_preferences WHERE customer_id = ?",
            (self.customer_id,),
        )
        self.connection.execute(
            "DELETE FROM pending_preferences WHERE customer_id = ?",
            (self.customer_id,),
        )
        self.connection.commit()

    def forget_preference(self, key: str) -> None:
        if key not in PREFERENCE_KEYS:
            raise ValueError("Unknown preference key.")
        self.connection.execute(
            "DELETE FROM customer_preferences WHERE customer_id = ? AND key = ?",
            (self.customer_id, key),
        )
        self.connection.execute(
            "DELETE FROM pending_preferences WHERE customer_id = ? AND key = ?",
            (self.customer_id, key),
        )
        self.connection.commit()

    def summary(self) -> str:
        rows = self.connection.execute(
            """SELECT key, value FROM customer_preferences
               WHERE customer_id = ? AND consented = 1
               ORDER BY key""",
            (self.customer_id,),
        ).fetchall()
        if not rows:
            return "I do not remember any approved preferences for you."
        details = ", ".join(f"{row['key']}={row['value']}" for row in rows)
        return "I remember these approved preferences: " + details + "."
