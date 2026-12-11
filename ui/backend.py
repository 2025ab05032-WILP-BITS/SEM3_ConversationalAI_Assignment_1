"""Bridge Streamlit controls to the ServiceMate agent and audit trail."""

from dataclasses import dataclass, field
from datetime import date
import json
import os
from pathlib import Path
import sqlite3
from typing import Callable
from uuid import uuid4

from service_mate.agent import Agent, PendingPlan, Reply
from service_mate.audit import AuditLog, customer_reference, open_log
from service_mate.billing_import import import_billing
from service_mate.bill_review import AFFIRMATIVE, NEGATIVE, BillReview, BillReviewFlow, list_bill_reviews, review_choice
from service_mate.db import DatabaseError, open_db, write_database
from service_mate.intents import Intent
from service_mate.llm import (
    DEFAULT_URL, ModelError, ModelSettings, OllamaInterpreter, measure_prompt_tokens, resolve_default_model,
)
from service_mate.memory import FIRST_SERVICE_QUESTION, MemoryStore, recall_first_service
from service_mate.reliability import DEFAULT_FAILURE_RATE, DEFAULT_FAILURE_SEED, FailureSimulator
from service_mate.tools import ReadingReceipt, pending_readings, reading_problem


ROOT = Path(__file__).resolve().parent.parent
PRESENT_DATE = date(2026, 11, 20)
DEMO_DATE = date(2026, 11, 21)
DEMO_ACCOUNT = "2453076000"


def runtime_root() -> Path:
    """Return the resolved path to the Streamlit runtime directory."""
    return Path(os.environ.get("SERVICEMATE_UI_RUNTIME", ROOT / "runtime" / "streamlit")).resolve()


def import_snapshot(database: Path) -> None:
    """Import the November 2026 billing snapshot CSV into the given database file."""
    import_billing(
        database, ROOT / "data" / "Sample_billing_data_45.csv", csv_input=True,
        service_data=ROOT / "data" / "service_areas_outages.json",
        period="2026-11", due=date(2026, 11, 25),
        previous=date(2026, 10, 20), present=PRESENT_DATE,
    )


def demo_accounts(database: Path) -> list[str]:
    """Return all customer IDs from the database in sorted order."""
    with open_db(database) as connection:
        return [row["customer_id"] for row in connection.execute(
            "SELECT customer_id FROM customers ORDER BY customer_id"
        )]


@dataclass(frozen=True)
class AccountView:
    meter_id: str
    reading: dict | None
    preference_proposal: dict | None
    preferences: dict[str, str]
    receipts: list[dict]
    history: list[dict]
    requests: list[BillReview]

    @property
    def approval_target(self) -> str | None:
        """Return the operation ID or preference key awaiting customer approval, or None."""
        if self.reading is not None:
            return self.reading["operation_id"]
        if self.preference_proposal is not None:
            return f"preference:{self.preference_proposal['pending_id']}"
        return None


def _latest_reading_approval(connection: sqlite3.Connection, customer: str, day: date) -> dict | None:
    """Return the most recent pending reading that has no validation problem, or None."""
    return next((dict(row) for row in pending_readings(connection, customer)
                 if reading_problem(connection, customer, row["meter_id"], day,
                                    date.fromisoformat(row["reading_date"]), row["value_kwh"]) is None), None)


@dataclass(frozen=True)
class ChatTurn:
    text: str
    reply: Reply
    model_tokens: tuple[tuple[int | None, int | None], ...] | None = None


class TurnAudit(AuditLog):
    def __init__(self, stream, session_id, callback):
        """Initialise the audit log with an optional progress callback."""
        super().__init__(stream, session_id)
        self.callback = callback
        self.model_tokens: list[tuple[int | None, int | None]] = []
        self.preference_replaced = False

    def emit(self, event, *, turn_index=None, **fields):
        """Emit an audit event and track preference replacements, model token usage, and progress callbacks."""
        super().emit(event, turn_index=turn_index, **fields)
        if event == "decision" and fields.get("code") == "MEMORY_REPLACED":
            self.preference_replaced = True
        if event == "model_end":
            self.model_tokens.append((fields["input_tokens"], fields["output_tokens"]))
        if self.callback is not None:
            self.callback(event, fields)


@dataclass
class CustomerSession:
    database: Path
    log_dir: Path
    account: str
    day: date = DEMO_DATE
    settings: ModelSettings = field(default_factory=lambda: ModelSettings(
        model=os.environ.get("SERVICEMATE_UI_MODEL") or resolve_default_model(),
        base_url=os.environ.get("SERVICEMATE_OLLAMA_URL", DEFAULT_URL),
        prompt="v5",
    ))
    mode: str = "react"
    failure_rate: float = DEFAULT_FAILURE_RATE
    failure_seed: int = DEFAULT_FAILURE_SEED
    scripts: tuple[str, ...] = ()
    session_id: str = field(default_factory=lambda: uuid4().hex, init=False)
    transcript: list[ChatTurn] = field(default_factory=list, init=False)
    _pending: PendingPlan | None = field(default=None, init=False)
    _awaiting_value: bool = field(default=False, init=False)
    _turn_index: int = field(default=0, init=False)
    _event_index: int = field(default=0, init=False)
    _receipt_id: str | None = field(default=None, init=False)
    _preference_proposal: dict | None = field(default=None, init=False)
    _privacy_revision: int | None = field(default=None, init=False)
    transcript_revision: int = field(default=0, init=False)
    _tool_outputs: list[dict] = field(default_factory=list, init=False)
    reviews: BillReviewFlow = field(default_factory=BillReviewFlow, init=False)
    _failures: FailureSimulator = field(init=False)
    _logged_failure_rate: float | None = field(default=None, init=False)

    def __post_init__(self):
        """Initialise the failure simulator after the dataclass fields are set."""
        self._failures = FailureSimulator(self.failure_rate, self.failure_seed, self.scripts)

    def set_failure_simulation(self, enabled: bool) -> None:
        """Enable or disable backend failure simulation at the default 20% rate."""
        self.failure_rate = DEFAULT_FAILURE_RATE if enabled else 0.0
        self._failures.rate = self.failure_rate

    @property
    def log(self) -> Path:
        """Return the path to this session's audit JSONL log file."""
        return self.log_dir / f"{self.session_id}.jsonl"

    def _invalidate_preference_context(self):
        """Clear the transcript and all in-flight preference state after a privacy change."""
        self.transcript.clear()
        self._preference_proposal = None
        self._pending = None
        self._awaiting_value = False
        self._tool_outputs.clear()
        self.transcript_revision += 1

    def _sync_preferences(self, connection):
        """Invalidate the preference context if the privacy revision has changed in the database."""
        memory = MemoryStore(connection, self.account, self.session_id)
        revision = memory.privacy_revision()
        if self._privacy_revision is not None and revision != self._privacy_revision:
            self._invalidate_preference_context()
        self._privacy_revision = revision

    def account_view(self) -> AccountView:
        """Build and return a snapshot of the customer's current account state from the database."""
        with open_db(self.database) as connection:
            self._sync_preferences(connection)
            reading = _latest_reading_approval(connection, self.account, self.day)
            proposal = self._preference_proposal
            preferences = dict(connection.execute(
                "SELECT key, value FROM customer_preferences WHERE customer_id = ? AND consented = 1",
                (self.account,),
            ).fetchall())
            meter = connection.execute(
                "SELECT meter_id FROM meters WHERE customer_id = ?", (self.account,),
            ).fetchone()["meter_id"]
            receipts = connection.execute(
                """SELECT operation_id, meter_id, reading_date, value_kwh FROM reading_operations
                   WHERE customer_id = ? AND state = 'COMMITTED' ORDER BY reading_date DESC LIMIT 15""",
                (self.account,),
            )
            history = connection.execute(
                """SELECT session_date, summary_code FROM conversation_turns
                   WHERE customer_id = ? AND session_id = ?
                     AND summary_code IN ('bill_lookup', 'outage', 'meter_reading')
                   ORDER BY turn_index DESC LIMIT 15""",
                (self.account, self.session_id),
            )
            return AccountView(meter, reading, proposal, preferences, list(map(dict, receipts)),
                               list(map(dict, history)), list_bill_reviews(connection, self.account))

    def turn(
        self, text: str, plan: tuple[Intent, ...] | None = None, *,
        approval: str | None = None,
        force_model: bool = False,
        direct_bills: bool = False,
        on_event: Callable[[str, dict], None] | None = None,
    ) -> Reply:
        """Process one conversational turn and return the agent's reply, updating session state."""
        with write_database(self.database) as (connection, _), open_log(self.log) as stream:
            connection.commit()
            self._sync_preferences(connection)
            audit = TurnAudit(stream, self.session_id, on_event)
            audit.event_index = self._event_index
            model = OllamaInterpreter(self.settings)
            if self._event_index == 0:
                audit.emit("session_started", source="streamlit", session_date=self.day.isoformat(),
                           customer_ref=customer_reference(self.account.strip().upper()),
                           mode=self.mode, model=self.settings.model, prompt=self.settings.prompt,
                           prompt_sha256=model.prompt_hash, temperature=self.settings.temperature,
                           seed=self.settings.seed, few_shot=self.settings.few_shot,
                           failure_rate=self.failure_rate, failure_seed=self.failure_seed,
                           failure_scripts=self.scripts)
            elif self._logged_failure_rate is not None and self._logged_failure_rate != self.failure_rate:
                audit.emit("failure_policy_changed", failure_rate=self.failure_rate, failure_seed=self.failure_seed)
            self._logged_failure_rate = self.failure_rate

            agent = Agent(connection, self.account, self.day, model, audit, mode=self.mode,
                          session_id=self.session_id, failures=self._failures, revisit_existing_readings=True,
                          pending_preference=self._preference_proposal, tool_outputs=self._tool_outputs,
                          reviews=self.reviews, direct_bills=direct_bills)
            agent.turn_index = self._turn_index
            agent.pending = self._pending
            agent.awaiting_reading_value = self._awaiting_value

            effective_text = text
            reading = _latest_reading_approval(connection, self.account, self.day)
            proposal = self._preference_proposal
            target = reading["operation_id"] if reading else (
                f"preference:{proposal['pending_id']}" if proposal else None)
            is_decision = text.strip().casefold().rstrip(".! ") in {"yes", "no", "continue", "/cancel"}
            if agent.expired_reading and target is None:
                approval = None
            if is_decision and (approval is not None or target is not None) and approval != target:
                reply = Reply("The pending request changed. Review the current details before continuing.",
                              ("APPROVAL_CHANGED",))
                audit.emit("decision", code="APPROVAL_CHANGED")
                self._event_index = audit.event_index
            else:
                if (not target and not agent.expired_reading and text.strip().casefold() == "yes"
                        and self._receipt_id and not self.reviews.handles(text)):
                    effective_text = f"find receipt {self._receipt_id}"
                try:
                    reply = agent.turn(effective_text, plan=plan, force_model=force_model)
                finally:
                    self._pending = agent.pending
                    self._preference_proposal = agent.memory.pending_preference
                    self._tool_outputs = agent.tool_outputs[-8:]
                    if self._preference_proposal is not None:
                        self._preference_proposal.setdefault("pending_id", uuid4().hex)
                    self._awaiting_value = agent.awaiting_reading_value
                    self._turn_index = agent.turn_index
                    self._event_index = audit.event_index
            self._privacy_revision = agent.memory.privacy_revision()

        for step in reply.steps:
            if isinstance(step.data, ReadingReceipt):
                self._receipt_id = step.data.operation_id
        if "MEMORY_DELETED" in reply.outcomes or audit.preference_replaced:
            self._invalidate_preference_context()
            text = "Updated saved preferences"
        self.transcript.append(ChatTurn(text, reply, tuple(audit.model_tokens)))
        return reply


@dataclass
class UserConversation:
    """One customer-facing transcript for service requests and bill reviews."""

    service: CustomerSession
    messages: list[tuple[str, str]] = field(default_factory=list, init=False)
    _transcript_revision: int = field(default=0, init=False)

    def synchronize_transcript(self):
        """Clear the user transcript when the service signals that stored preferences changed."""
        if self._transcript_revision != self.service.transcript_revision:
            self.messages.clear()
            self._transcript_revision = self.service.transcript_revision

    @property
    def review(self) -> BillReviewFlow:
        """Expose the session's bill review flow to the user view."""
        return self.service.reviews

    def turn(self, text: str, *, approval: str | None = None) -> str:
        """Route a user chat message through CustomerSession.turn and record the customer-facing exchange."""
        try:
            command = text
            if approval is not None:
                choice = review_choice(text)
                if choice in AFFIRMATIVE:
                    command = "yes"
                elif choice in NEGATIVE:
                    command = "no"
            reply = self.service.turn(command, approval=approval, direct_bills=True)
            message = reply.text
            if "MODEL_UNAVAILABLE" in reply.outcomes:
                message = "I’m having trouble answering that right now. Please try again."
            revision_changed = self._transcript_revision != self.service.transcript_revision
            self.synchronize_transcript()
            if revision_changed and any(code in reply.outcomes for code in ("MEMORY_SAVED", "MEMORY_DELETED")):
                text = "Updated saved preferences"
        except (DatabaseError, OSError, sqlite3.Error):
            message = "I couldn’t verify the result. Please check the request status before submitting again."
        self.messages.append((text, message))
        return message


def load_rows(path: Path) -> list[dict]:
    """Load valid JSON objects from a trace file for the evidence views."""
    if not path.is_file():
        return []
    with path.open(encoding="utf-8-sig") as stream:
        rows = []
        for line in stream:
            try:
                row = json.loads(line)
            except ValueError:
                continue
            if isinstance(row, dict):
                rows.append(row)
        return rows


def circuit_rows(database: Path) -> list[dict]:
    """Read the current state of each tool circuit for the developer views."""
    with open_db(database) as connection:
        return [dict(row) for row in connection.execute(
            "SELECT tool_name, state, consecutive_failures, opened_at FROM tool_circuits ORDER BY tool_name"
        )]


def reading_counts(database: Path) -> tuple[int, int]:
    """Count submitted readings and saved service episodes for the demo."""
    with open_db(database) as connection:
        readings = connection.execute("SELECT count(*) FROM readings WHERE operation_id IS NOT NULL").fetchone()[0]
        episodes = connection.execute("SELECT count(*) FROM service_episodes").fetchone()[0]
        return readings, episodes


@dataclass(frozen=True)
class HistoryWindow:
    entries: list[dict]
    omitted: list[dict]

    @property
    def first_service(self) -> str | None:
        """Recall the first service from the turns retained by this history policy."""
        return recall_first_service(self.entries)

    def input_tokens(self, settings: ModelSettings, on_llm_call=None) -> int:
        """Measure the model tokens needed to send this history window as JSON."""
        if not self.entries:
            return 0
        payload = json.dumps(self.entries, ensure_ascii=False, separators=(",", ":"))
        return measure_prompt_tokens(settings, payload, on_llm_call=on_llm_call)


def compare_history(session: CustomerSession, limit: int) -> dict[str, HistoryWindow]:
    """Capture both strategies and their full baseline from the same database snapshot."""
    with open_db(session.database) as connection:
        connection.execute("BEGIN")
        memory = MemoryStore(connection, session.account, session.session_id)
        baseline = memory.short_history(limit=None)
        retained = {policy: memory.short_history(limit, policy) for policy in ("recency", "relevance")}

    windows = {}
    for policy, entries in retained.items():
        kept_indices = {row["turn_index"] for row in entries}
        omitted = [row for row in baseline if row["turn_index"] not in kept_indices]
        windows[policy] = HistoryWindow(entries, omitted)
    return windows


def measure_history(session: CustomerSession, limit: int, windows: dict[str, HistoryWindow], on_llm_call=None) -> list[dict]:
    """Measure each detached window and produce records for display and JSONL logging."""
    def safe_entries(entries):
        """Keep slot names in the history comparison while omitting their values."""
        return [{**{key: value for key, value in row.items() if key != "slots"},
                 "slot_keys": sorted(row.get("slots", {}))} for row in entries]

    records = []
    for policy, window in windows.items():
        try:
            tokens = window.input_tokens(session.settings, on_llm_call)
            error = None
        except ModelError as failure:
            tokens = None
            error = failure.code
        records.append({
            "session_id": session.session_id,
            "question": FIRST_SERVICE_QUESTION,
            "policy": policy,
            "window_size": limit,
            "model": session.settings.model,
            "first_service": window.first_service,
            "retained": safe_entries(window.entries),
            "omitted": safe_entries(window.omitted),
            "history_input_tokens": tokens,
            "token_count_error": error,
        })
    return records
