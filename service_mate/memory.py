"""Customer-scoped conversation history and consented preferences."""

from datetime import date
import json
from math import ceil
import sqlite3


PREFERENCE_KEYS = frozenset({"preferred_area", "reply_style"})
FIRST_SERVICE_QUESTION = "What was the first service I asked about in this session?"
FIRST_SERVICE_WINDOW = 6
DEFAULT_HISTORY_POLICY = "recency"
HISTORY_POLICIES = ("recency", "relevance", "summary", "full")
RECENT_IN_RELEVANCE = 1
RETRIEVAL_WEIGHTS = (0.55, 0.30, 0.15)
RECENCY_HALF_LIFE_DAYS = 7
SERVICE_INTENTS = {"bill_lookup": "bill_lookup", "outage": "outage_lookup", "meter_reading": "reading_submit", "bill_review": "bill_review"}
SLOT_FIELDS = ("intent_kinds", "outcome_codes", "bill_id", "period", "area")
IMPORTANT_FAILURES = frozenset({"READING_SUBMIT_FAILED", "CIRCUIT_OPEN", "TOOL_UNAVAILABLE"})


def estimate_tokens(value) -> int:
    """Estimate token count for JSON-serialized value."""
    return ceil(len(json.dumps(value, ensure_ascii=False, separators=(",", ":")).encode("utf-8")) / 4)


def recall_first_service(entries: list[dict]) -> str | None:
    """Return the first service only when retained turns establish it."""
    turns = (row for row in entries if "turn_index" in row)
    for expected, entry in enumerate(sorted(turns, key=lambda row: row["turn_index"]), 1):
        if entry["turn_index"] != expected:
            return None
        if entry["summary_code"] != "conversation":
            return entry["summary_code"]
    return None


def retained_slot_sources(entries, areas, preferred_area):
    """Build grounding map from preferences and conversation history."""
    sources = {"area": {}, "bill_id": {}, "period": {}}
    if preferred_area in areas:
        sources["area"][preferred_area] = "preference"
    for entry in entries:
        slots = entry.get("slots", {})
        for key, values in sources.items():
            value = slots.get(key)
            if isinstance(value, str) and (key != "area" or value in areas):
                values[value] = "history"
    return sources


def _turn_data(row) -> dict:
    """Extract turn record from database row."""
    return {
        "turn_index": row["turn_index"], "session_date": row["session_date"],
        "summary_code": row["summary_code"], "outcomes": row["outcomes"],
        "slots": json.loads(row["slots_json"]) if "slots_json" in row.keys() else {},
    }


def _turn_kinds(row) -> set[str]:
    """Extract intent kinds from turn record."""
    return set(row["slots"].get("intent_kinds", [])) or {SERVICE_INTENTS.get(row["summary_code"], "")}


class MemoryStore:
    def __init__(self, connection: sqlite3.Connection, customer_id: str, session_id: str):
        """Initialize memory store for customer session."""
        self.connection = connection
        self.customer_id = customer_id
        self.session_id = session_id
        self.pending_preference: dict | None = None
        self.last_scrub_count = 0
        self.last_preference_changed = False

    def record_turn(self, turn_index: int, session_date: date, summary: str,
                    outcomes: tuple[str, ...] = (), *, slots=None) -> None:
        """Save turn to conversation history."""
        slots = slots or {}
        retained = {key: slots[key] for key in SLOT_FIELDS if key in slots}
        self.connection.execute(
            """INSERT OR REPLACE INTO conversation_turns
               (customer_id, session_id, turn_index, session_date, summary_code, outcomes, slots_json)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (self.customer_id, self.session_id, turn_index, session_date.isoformat(),
             summary[:80], ",".join(outcomes)[:240], json.dumps(retained)),
        )
        self.connection.commit()

    def last_customer_service(self) -> str | None:
        """Return most recent service from entire history."""
        row = self.connection.execute(
            """SELECT summary_code FROM conversation_turns
               WHERE customer_id = ? AND summary_code != 'conversation'
               ORDER BY session_date DESC, conversation_turn_id DESC LIMIT 1""",
            (self.customer_id,),
        ).fetchone()
        return row["summary_code"] if row is not None else None

    def short_history(self, limit: int | None = FIRST_SERVICE_WINDOW, policy: str = DEFAULT_HISTORY_POLICY,
                      current_intents=None) -> list[dict]:
        """Retrieve session turns using specified ranking policy."""
        if policy not in HISTORY_POLICIES or (limit is not None and limit < 0):
            raise ValueError("Choose a supported memory policy and a nonnegative window.")
        # Use a bounded SQL read for the default path. Other policies inspect the session to rank or summarize.
        cap = limit if policy == "recency" and limit is not None else -1
        rows = self.connection.execute(
            """SELECT * FROM conversation_turns WHERE customer_id = ? AND session_id = ?
               ORDER BY turn_index DESC LIMIT ?""", (self.customer_id, self.session_id, cap),
        )
        newest = [_turn_data(row) for row in rows]
        if policy == "full" or limit is None:
            return list(reversed(newest))
        if policy == "relevance":
            if current_intents is None:
                # Preserve the original outage-first comparison for callers without a query.
                return sorted(newest, key=lambda row: "outage_lookup" not in _turn_kinds(row))[:limit]
            kinds = set(current_intents)
            recent = newest[:min(limit, RECENT_IN_RELEVANCE)]
            ordered = sorted(newest[len(recent):], key=lambda row: not bool(kinds & _turn_kinds(row)))
            return sorted((recent + ordered)[:limit], key=lambda row: row["turn_index"])

        retained = list(reversed(newest[:limit]))
        if policy == "summary" and newest[limit:]:
            counts: dict[str, int] = {}
            for entry in newest[limit:]:
                label = entry["summary_code"].replace("_", " ")
                counts[label] = counts.get(label, 0) + 1
            return [{"summary": "Earlier turns: " + ", ".join(f"{value} {label}" for label, value in sorted(counts.items()))},
                    *retained]
        return retained

    def preferences(self) -> dict[str, str]:
        """Return all consented customer preferences."""
        return dict(self.connection.execute(
            """SELECT key, value FROM customer_preferences
               WHERE customer_id = ? AND consented = 1 ORDER BY key""", (self.customer_id,),
        ).fetchall())

    def privacy_revision(self) -> int:
        """Return memory privacy audit revision number."""
        row = self.connection.execute("SELECT * FROM customers WHERE customer_id = ?", (self.customer_id,)).fetchone()
        return row["memory_revision"] if row is not None and "memory_revision" in row.keys() else 0

    def _advance_privacy_revision(self) -> None:
        """Increment privacy audit revision on memory change."""
        self.connection.execute("UPDATE customers SET memory_revision = memory_revision + 1 WHERE customer_id = ?",
                                (self.customer_id,))

    def get_preference(self, key: str) -> str | None:
        """Return consented preference value or None."""
        if key not in PREFERENCE_KEYS:
            raise ValueError("Unknown preference key.")
        return self.preferences().get(key)

    def propose_preference(self, key: str, value: str, session_date: date) -> str:
        """Stage preference change awaiting user confirmation."""
        if key not in PREFERENCE_KEYS:
            raise ValueError("Unknown preference key.")
        self.pending_preference = {"key": key, "value": value, "proposed_date": session_date.isoformat()}
        return value

    def approve_pending(self, key: str | None = None) -> str | None:
        """Save the consented value for a pending preference and invalidate older cached context."""
        pending = self.pending_preference
        if pending is None or pending.get("operation") == "forget" or (key is not None and key != pending["key"]):
            return None
        key, value = pending["key"], pending["value"]
        with self.connection:
            if not self.connection.in_transaction:
                self.connection.execute("BEGIN IMMEDIATE")
            old = self.get_preference(key)
            self.connection.execute(
                """INSERT INTO customer_preferences (customer_id, key, value, consented, updated_date)
                   VALUES (?, ?, ?, 1, ?) ON CONFLICT(customer_id, key) DO UPDATE SET
                   value = excluded.value, consented = 1, updated_date = excluded.updated_date""",
                (self.customer_id, key, value, pending["proposed_date"]),
            )
            self.last_preference_changed = old is not None and old != value
            self.last_scrub_count = self._scrub_area(old) if key == "preferred_area" and self.last_preference_changed else 0
            self.connection.execute("DELETE FROM pending_preferences WHERE customer_id = ? AND key = ?",
                                    (self.customer_id, key))
            self._advance_privacy_revision()
        self.pending_preference = None
        return value

    def decline_pending(self) -> None:
        """Drop the in-memory proposal after the customer declines it."""
        self.pending_preference = None

    def _scrub_area(self, value: str | None) -> int:
        """Remove the old preferred area from this customer's stored turn slots."""
        if value is None:
            return 0
        rows = self.connection.execute(
            """SELECT conversation_turn_id, slots_json FROM conversation_turns WHERE customer_id = ?""",
            (self.customer_id,),
        ).fetchall()
        edits = []
        for row in rows:
            slots = json.loads(row["slots_json"])
            if slots.get("area") == value:
                slots["area"] = None
                edits.append((json.dumps(slots), self.customer_id, row["conversation_turn_id"]))
        self.connection.executemany(
            "UPDATE conversation_turns SET slots_json = ? WHERE customer_id = ? AND conversation_turn_id = ?", edits,
        )
        return len(edits)

    def forget_all(self) -> int:
        """Remove all saved and pending preferences for this customer."""
        return self._forget(None)

    def forget_preference(self, key: str) -> int:
        """Validate a preference key before removing its saved and pending values."""
        if key not in PREFERENCE_KEYS:
            raise ValueError("Unknown preference key.")
        return self._forget(key)

    def _forget(self, key: str | None) -> int:
        """Delete the requested preferences and clear any stale area context tied to them."""
        where = "customer_id = ?" if key is None else "customer_id = ? AND key = ?"
        params = (self.customer_id,) if key is None else (self.customer_id, key)
        with self.connection:
            if not self.connection.in_transaction:
                self.connection.execute("BEGIN IMMEDIATE")
            count = self._scrub_area(self.get_preference("preferred_area")) if key in (None, "preferred_area") else 0
            self.connection.execute(f"DELETE FROM customer_preferences WHERE {where}", params)
            self.connection.execute(f"DELETE FROM pending_preferences WHERE {where}", params)
            self._advance_privacy_revision()
        if self.pending_preference and (key is None or self.pending_preference["key"] == key):
            self.pending_preference = None
        return count

    def summary(self) -> str:
        """List the customer's currently approved preferences in a reply."""
        preferences = self.preferences()
        if not preferences:
            return "I do not remember any approved preferences for you."
        details = ", ".join(f"{key}={value}" for key, value in preferences.items())
        return "I remember these approved preferences: " + details + "."

    def operational_summary(self) -> str:
        """Summarize the customer's service activity and receipts without including preference values."""
        count = self.connection.execute(
            "SELECT COUNT(*) FROM conversation_turns WHERE customer_id = ? AND summary_code != 'conversation'",
            (self.customer_id,),
        ).fetchone()[0]
        receipts = self.connection.execute(
            """SELECT COUNT(*) FROM reading_operations AS o JOIN readings AS r ON r.operation_id = o.operation_id
               WHERE o.customer_id = ? AND o.state = 'COMMITTED'""", (self.customer_id,),
        ).fetchone()[0]
        last = (self.last_customer_service() or "none").replace("_", " ")
        return (f"Operational history contains {count} service request turns and {receipts} reading receipts. "
                f"Last service: {last}. Ask to forget a saved preference and confirm with yes. "
                "Operational history is retained as a service record.")

    def retrieve(self, current_intents, session_date: date, k: int, token_budget: int, *, policy="ranked") -> list[dict]:
        """Rank scoped preferences, completed readings and service history under an estimated budget."""
        if policy not in {"ranked", "recency", "insertion"} or k < 0 or token_budget < 0:
            raise ValueError("Choose a supported retrieval policy and nonnegative limits.")
        kinds = {getattr(intent, "value", intent) for intent in current_intents}
        relevant = {"preferred_area": "outage_lookup", "reply_style": "memory"}
        candidates = []
        preference_rows = self.connection.execute(
            """SELECT rowid AS ordinal, key, value, updated_date FROM customer_preferences
               WHERE customer_id = ? AND consented = 1 AND updated_date <= ?""",
            (self.customer_id, session_date.isoformat()),
        )
        for row in preference_rows:
            item = {"kind": "preference", "key": row["key"], "value": row["value"], "date": row["updated_date"]}
            candidates.append((item, relevant.get(row["key"]) in kinds or row["key"] in kinds, 0.5, row["ordinal"]))

        episodes = self.connection.execute(
            """SELECT e.rowid AS ordinal, substr(e.created_at, 1, 10) AS event_date, e.summary_code
               FROM service_episodes AS e JOIN reading_operations AS o ON o.operation_id = e.operation_id
               JOIN readings AS r ON r.operation_id = o.operation_id
               WHERE e.customer_id = ? AND o.customer_id = ? AND o.state = 'COMMITTED'
               AND substr(e.created_at, 1, 10) <= ?""",
            (self.customer_id, self.customer_id, session_date.isoformat()),
        )
        for row in episodes:
            item = {"kind": "reading_submit", "date": row["event_date"], "outcome": row["summary_code"],
                    "receipt_available": True}
            candidates.append((item, "reading_submit" in kinds, 1.0, row["ordinal"]))

        for row in self.connection.execute(
            """SELECT e.rowid AS ordinal, e.created_at, e.summary_code FROM service_episodes e
               JOIN service_requests r ON r.id = e.review_id
               WHERE e.customer_id = ? AND r.customer_id = ? AND e.created_at <= ?""",
            (self.customer_id, self.customer_id, session_date.isoformat()),
        ):
            item = {"kind": "bill_review", "date": row["created_at"], "outcome": row["summary_code"],
                    "review_available": True}
            candidates.append((item, "bill_review" in kinds, 1.0, row["ordinal"]))

        history = self.connection.execute(
            """SELECT * FROM conversation_turns WHERE customer_id = ? AND session_date <= ?
               AND (summary_code != 'conversation' OR outcomes LIKE '%FAILED%' OR outcomes LIKE '%UNAVAILABLE%'
                    OR outcomes LIKE '%CIRCUIT_OPEN%')""", (self.customer_id, session_date.isoformat()),
        )
        for row in history:
            entry = _turn_data(row)
            outcomes = entry["outcomes"].split(",")
            if {"READING_SUBMITTED", "READING_RECEIPT_FOUND", "REVIEW_FILED", "REVIEW_ALREADY_FILED"}.intersection(outcomes):
                continue  # The durable episode supplies the committed event once.
            kind = SERVICE_INTENTS.get(entry["summary_code"], "service_failure")
            if "READING_SUBMIT_FAILED" in outcomes:
                kind = "reading_submit"
            item = {"kind": kind, "date": entry["session_date"], "outcomes": outcomes,
                    "slots": entry["slots"]}
            importance = 0.9 if IMPORTANT_FAILURES.intersection(outcomes) else 0.25
            matches = kind in kinds or bool(kinds & _turn_kinds(entry))
            candidates.append((item, matches, importance, row["conversation_turn_id"]))

        def rank(candidate):
            """Score a candidate for the chosen retrieval policy using its position, date, or relevance."""
            item, matches, importance, ordinal = candidate
            if policy == "insertion":
                return ordinal, item["date"]
            if policy == "recency":
                return item["date"], ordinal
            elapsed = (session_date - date.fromisoformat(item["date"])).days
            relevance, recency, impact = RETRIEVAL_WEIGHTS
            score = relevance * matches + recency * 0.5 ** (elapsed / RECENCY_HALF_LIFE_DAYS) + impact * importance
            return score, item["date"], ordinal

        selected = []
        for item, *_ in sorted(candidates, key=rank, reverse=True):
            if len(selected) >= k:
                break
            if estimate_tokens([*selected, item]) <= token_budget:
                selected.append(item)
        return selected
