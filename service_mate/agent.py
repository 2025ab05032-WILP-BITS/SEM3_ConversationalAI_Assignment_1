"""A bounded, read-only turn loop driven by actual tool observations."""

from contextlib import nullcontext, suppress
from dataclasses import dataclass, field, replace
from datetime import date
import json
import re
import sqlite3
from time import monotonic
from typing import Callable
from uuid import uuid4

from .audit import AuditLog
from .bill_review import (
    AFFIRMATIVE, BILL_ID, EDIT, NEGATIVE, SIMPLE_BILL, BillReview, BillReviewFlow,
    billing_period, review_choice,
)
from .contracts import Bill, Outcome, Outage, ToolResult, normalize_code, parse_date
from .intents import (
    AREA_FOLLOWUP, BILL_WORDS, MEMORY_FORGET, MEMORY_SAVE, OUTAGE_WORDS, READING_WORDS,
    Condition, Intent, IntentKind, PlanError, parse_plan, unpack_checks,
)
from .llm import Interpreter, ModelError, ModelResult, ModelSettings, OllamaInterpreter
from .memory import MemoryStore, recall_first_service, retained_slot_sources
from .react import (
    DECISIONS, DEVIATIONS, MAX_REPLAN_CALLS, MAX_TOOL_ACTIONS, QUESTIONS, REASONS, intent_payload, validate_adaptation,
)
from .replies import (
    cancellation_failure_message, circuit_message, display, lookup_failure_message, react_question,
    reading_failure_message, remaining_steps_message,
)
from .reliability import CircuitOpenError, FailureSimulator, ReliabilityController, ToolAttempt
from .tool_specs import TOOL_SPECS, ToolContext, validate_tool_args
from .tools import (
    PendingReading, ReadingReceipt, cancel_reading, get_bill, get_outage,
    get_reading_receipt, pending_readings, prepare_reading, reading_problem, submit_reading,
)


MAX_INPUT_LENGTH = 1200
TURN_TIMEOUT_SECONDS = 120
ACCOUNT_CODE = re.compile(r"\b(?:C[0-9]+|[0-9]{10})\b", re.IGNORECASE)
RR_CODE = re.compile(r"\bAEH[0-9]+\b", re.IGNORECASE)
AREA_REPLY = re.compile(r"(?:area\s+)?([A-Z0-9_]{1,40})[?!.]?", re.I | re.ASCII)
SIMPLE_OUTAGE_REQUEST = re.compile(
    r"(?:(?:any|is\s+there\s+(?:an?|any)|are\s+there\s+any"
    r"|check(?:\s+for)?(?:\s+(?:an?|any|the))?)\s+)?"
    r"(?:power\s+)?outages?\s*[?!.]*",
    re.I,
)
AREA_PREFERENCE = re.compile(r"\b(?:preferred|preference)\b|\b(?:save|remember|set)\b.*\barea\b")
READING_COMMAND = re.compile(r"submit\s+(?:meter\s+)?reading\s+([0-9]{1,6})(?:\s*kwh)?[.!]?", re.I)


@dataclass(frozen=True)
class ReplyStep:
    code: str
    text: str
    data: Bill | Outage | PendingReading | ReadingReceipt | BillReview | None = None


@dataclass(frozen=True)
class Reply:
    text: str
    outcomes: tuple[str, ...]
    steps: tuple[ReplyStep, ...] = ()


@dataclass
class PendingPlan:
    intents: tuple[Intent, ...]
    foreign_account_requested: bool
    next_index: int = 0
    observations: dict[int, str] = field(default_factory=dict)
    trace: dict[int, dict] = field(default_factory=dict)

    def advance(self, code: str) -> None:
        """Record observation and move to next step."""
        self.observations[self.next_index] = code
        self.next_index += 1


class Agent:
    def __init__(
        self, connection: sqlite3.Connection, customer_id: str, session_date: date,
        interpreter: Interpreter, audit: AuditLog, *, mode: str = "react",
        session_id: str | None = None, failures: FailureSimulator | None = None,
        revisit_existing_readings: bool = True,
        pending_preference: dict | None = None,
        tool_outputs: list[dict] | None = None,
        reviews: BillReviewFlow | None = None,
        direct_bills: bool = False,
        bill_review_enabled: bool = True,
    ):
        """Set up the account-scoped tools, memory, and approval state for a conversation."""
        if mode not in {"react", "plan", "baseline"}:
            raise ValueError("Expected react, plan or baseline mode.")
        self.connection = connection
        self.customer_id = normalize_code(customer_id)
        account = connection.execute(
            """SELECT meters.meter_id FROM customers
               LEFT JOIN meters ON meters.customer_id = customers.customer_id
               WHERE customers.customer_id = ?""",
            (self.customer_id,),
        ).fetchone()
        if account is None:
            raise ValueError("Unknown demo customer.")
        self.meter_id = account["meter_id"]
        self.areas = frozenset(row[0] for row in connection.execute("SELECT area_id FROM areas"))
        self.session_date = session_date
        self.interpreter = interpreter
        self.audit = audit
        self.mode = mode
        self.revisit_existing_readings = revisit_existing_readings
        self.tool_context = ToolContext(self.areas, self.meter_id)
        self.pending: PendingPlan | None = None
        self.pending_reading_operation: str | None = None
        self.awaiting_reading_value = False
        self.turn_index = 0
        self.reliability = ReliabilityController(connection, failures)
        self.memory = MemoryStore(connection, self.customer_id, session_id or uuid4().hex)
        self.memory.pending_preference = pending_preference
        self.tool_outputs = [{key: item[key] for key in ("index", "tool", "outcome") if key in item}
                             for item in (tool_outputs or []) if "outcome" in item]
        self.reviews = reviews if reviews is not None else BillReviewFlow()
        self.direct_bills = direct_bills
        self.bill_review_enabled = bill_review_enabled
        self._tool_actions = 0
        self._replan_calls = 0
        self._failed_actions = set()
        self._tool_observation = None
        self.expired_reading = False
        for pending in pending_readings(connection, self.customer_id):
            operation_id = pending["operation_id"]
            if reading_problem(connection, self.customer_id, pending["meter_id"], session_date,
                               parse_date(pending["reading_date"]), pending["value_kwh"]) is not None:
                # Date-invalid approvals are ineligible even if the cleanup call fails.
                self._cancel_reading(operation_id)
                self.expired_reading = True
                self.audit.emit("decision", code="READING_EXPIRED")
            elif self.pending_reading_operation is None:
                self.pending_reading_operation = operation_id

    def _emit(self, event: str, **fields) -> None:
        """Emit audit event with current turn context."""
        self.audit.emit(event, turn_index=self.turn_index, **fields)

    def turn(self, text: str, *, plan: tuple[Intent, ...] | None = None, force_model: bool = False) -> Reply:
        """Run free text or optionally verify guided intents through the model."""
        self.turn_index += 1
        self._tool_actions = 0
        self._replan_calls = 0
        self._failed_actions.clear()
        self._tool_observation = None
        self._turn_slots = {"intent_kinds": []}
        start = monotonic()
        self._emit("turn_start")
        control = text.strip().casefold().rstrip(".!")
        if self.expired_reading and self.pending_reading_operation is None and control in {"yes", "no", "continue"}:
            reply = Reply("You can start a new reading request if you still want to submit one.", ())
        else:
            reply = self._handle(text.strip(), start + TURN_TIMEOUT_SECONDS, plan, force_model)
        if self.expired_reading:
            self.expired_reading = False
            message = "Your earlier unconfirmed reading expired and nothing was saved."
            notice = ReplyStep("READING_EXPIRED", message)
            reply = Reply(f"{message}\n{reply.text}", (notice.code, *reply.outcomes), (notice, *reply.steps))
        for step in reply.steps:
            if step.code == "BILL_FOUND" or step.code == "BILL_NOT_FOUND":
                self.reviews.last_bill = step.data if isinstance(step.data, Bill) else None
        self._react_trace("respond", self._tool_actions, outcome_code=reply.outcomes[-1] if reply.outcomes else None)
        self._emit("reply", outcome_codes=reply.outcomes, latency_ms=round((monotonic() - start) * 1000, 3))
        services = {
            "OUTAGE_ACTIVE": "outage", "OUTAGE_CLEAR": "outage", "BILL_FOUND": "bill_lookup",
            "BILL_NOT_FOUND": "bill_lookup", "READING_SUBMITTED": "meter_reading",
            "READING_RECEIPT_FOUND": "meter_reading",
            "REVIEW_FILED": "bill_review", "REVIEW_ALREADY_FILED": "bill_review", "REVIEW_OPEN": "bill_review",
            "REVIEW_IN_REVIEW": "bill_review", "REVIEW_CLOSED": "bill_review",
        }
        summary = next((services[code] for code in reversed(reply.outcomes) if code in services), "conversation")
        self._turn_slots["outcome_codes"] = list(reply.outcomes)
        self.memory.record_turn(self.turn_index, self.session_date, summary, reply.outcomes, slots=self._turn_slots)
        snapshot = self.state_snapshot()
        snapshot.pop("turn_index")
        self._emit("state_snapshot", **snapshot)
        return reply

    def state_snapshot(self) -> dict:
        """Return current agent state for session tracking."""
        pending = self.pending
        operation = None
        if self.pending_reading_operation is not None:
            operation = self.connection.execute(
                "SELECT state FROM reading_operations WHERE customer_id = ? AND operation_id = ?",
                (self.customer_id, self.pending_reading_operation),
            ).fetchone()
        preference = self.memory.pending_preference
        circuits = self.connection.execute("SELECT tool_name, state FROM tool_circuits ORDER BY tool_name")
        return {
            "pending_intents": [intent.kind.value for intent in pending.intents] if pending else [],
            "next_index": pending.next_index if pending else None,
            "observations": pending.observations.copy() if pending else {},
            "pending_reading": operation is not None,
            "reading_state": operation["state"] if operation else None,
            "awaiting_reading_value": self.awaiting_reading_value,
            "pending_preference": preference is not None,
            "preference_key": preference["key"] if preference else None,
            "turn_index": self.turn_index,
            "session_date": self.session_date.isoformat(),
            "tool_actions": self._tool_actions, "replan_calls": self._replan_calls,
            "circuits": dict(circuits.fetchall()),
        }

    def _ask_area(self) -> str:
        """Prompt user for service area."""
        return "Which service area should I check?"

    def _handle(self, text: str, deadline: float, plan: tuple[Intent, ...] | None, force_model: bool) -> Reply:
        """Process user input and dispatch to appropriate handler."""
        if not text and self.pending_reading_operation is None:
            return Reply("Please enter a bill or outage request.", ("EMPTY_INPUT",))
        if len(text) > MAX_INPUT_LENGTH and self.pending_reading_operation is None:
            return Reply("Please shorten your request.", ("INPUT_TOO_LONG",))
        if self.awaiting_reading_value and text.casefold() == "/cancel":
            self.awaiting_reading_value = False
        if self.awaiting_reading_value:
            normalized = text.strip()
            if re.fullmatch(r"[0-9]{1,6}", normalized):
                value = int(normalized)
                self.awaiting_reading_value = False
                if self.pending is not None:
                    pending_plan = self.pending
                    index = pending_plan.next_index
                    self.pending = None
                    pending_plan.intents = (
                        pending_plan.intents[:index]
                        + (replace(pending_plan.intents[index], reading_kwh=value),)
                        + pending_plan.intents[index + 1:]
                    )
                    return self._execute(pending_plan, deadline, text)
                result = self._prepare_reading(None, value, self.session_date)
                code = result.code.value
                if result.code is Outcome.READING_CONFIRMATION_REQUIRED:
                    pending = result.data
                    self.pending_reading_operation = pending.operation_id
                    return Reply(
                        f"Submit meter reading {pending.value_kwh} kWh for meter {pending.meter_id} "
                        f"on {pending.reading_date}? Reply exactly yes or no.",
                        (code,),
                    )
                if code in {"CIRCUIT_OPEN", "TOOL_UNAVAILABLE"}:
                    return Reply(self._unavailable("meter-reading", code), (code,))
                return Reply("That reading is invalid for this account or meter.", (code,))
            return Reply("Please provide the meter reading as a whole kWh number.",
                         ("READING_VALUE_REQUIRED",))

        if text.casefold() == "/cancel" and not self.reviews.pending:
            if self.pending_reading_operation is not None:
                return self._discard_reading(lookup_cancel=True)
            self.pending = None
            if self._has_pending_preference():
                self.memory.decline_pending()
                return Reply("I left your saved preferences as they were.", ("MEMORY_DECLINED",))
            return Reply("Cleared any pending lookup or reading.", ("LOOKUP_CANCELED",))

        if self.pending_reading_operation is not None:
            normalized = text.strip().casefold().rstrip(".! ")
            pending = self.connection.execute(
                """SELECT meter_id, reading_date, value_kwh, state FROM reading_operations
                   WHERE operation_id = ? AND customer_id = ?""",
                (self.pending_reading_operation, self.customer_id),
            ).fetchone()
            may_continue = pending is not None and pending["state"] in {"APPROVED", "COMMITTED"}
            if normalized == "yes" or (normalized == "continue" and may_continue):
                self._turn_slots["intent_kinds"] = [IntentKind.READING.value]
                continuation = self.pending
                step_index = continuation.next_index if continuation is not None else 0
                self._react_trace("act", step_index, tool="submit_reading")
                result = self._submit_approved_reading(self.pending_reading_operation, grant=normalized == "yes")
                code = result.outcomes[0]
                observation = self._tool_observation or {"tool": "submit_reading", "outcome_code": code,
                                                         "attempts": 0, "circuit_state": None}
                self._react_trace("observe", step_index, **observation)
                adapted = None
                if code in DEVIATIONS:
                    observed_plan = continuation or PendingPlan((), False)
                    observed_plan.trace[step_index] = {"index": step_index, **observation}
                    adapted = self._adapt(observed_plan, step_index, deadline, text)
                if adapted is not None and adapted.decision == "ask_user":
                    return Reply(f"{result.text}\n{react_question(adapted.question)}", result.outcomes, result.steps)
                if continuation is None or self.pending_reading_operation is not None:
                    return result
                if adapted is not None and adapted.decision in {"skip_remaining", "stop_and_report"}:
                    self.pending = None
                    if step_index + 1 < len(continuation.intents):
                        skipped = ReplyStep("REMAINING_SKIPPED", remaining_steps_message(adapted.reason))
                        return Reply(f"{result.text}\n{skipped.text}", (*result.outcomes, skipped.code),
                                     (*result.steps, skipped))
                    return result
                if adapted is not None and adapted.decision == "replace_remaining":
                    continuation.intents = adapted.steps
                remaining = continuation
                self.pending = None
                remaining.advance(result.outcomes[0])
                tail = self._execute(remaining, deadline, text)
                if not tail.outcomes:
                    return result
                return Reply(f"{result.text}\n{tail.text}", result.outcomes + tail.outcomes,
                             result.steps + tail.steps)
            if normalized == "no":
                return self._discard_reading()
            if pending is not None and pending["state"] in {"PENDING_APPROVAL", "APPROVED"}:
                return Reply(
                    f"Your pending request is to submit {pending['value_kwh']} kWh for meter "
                    f"{pending['meter_id']} on {pending['reading_date']}. Reply yes to submit or no to discard.",
                    ("READING_CONFIRMATION_REQUIRED",),
                )
            self.pending_reading_operation = None
            self.pending = None

        if (text.casefold() in {"yes", "continue"} and not self._has_pending_preference()
                and not (self.bill_review_enabled and self.reviews.handles(text))):
            prior = self.connection.execute(
                """SELECT operation_id FROM reading_operations WHERE customer_id = ?
                   AND reading_date = ? AND state = 'COMMITTED' ORDER BY rowid DESC LIMIT 1""",
                (self.customer_id, self.session_date.isoformat()),
            ).fetchone()
            if prior is not None:
                result, receipt_code = self._customer_receipt(prior["operation_id"])
                if result is None:
                    return Reply(self._unavailable("meter-reading", receipt_code), (receipt_code,))
                if result.data is not None:
                    receipt = result.data
                    message = (f"Receipt {receipt.operation_id}: {receipt.value_kwh} kWh "
                               f"for meter {receipt.meter_id} on {receipt.reading_date}.")
                    return Reply(message, (result.code.value,), (ReplyStep(result.code.value, message, receipt),))

        if self.bill_review_enabled and self.reviews.pending and plan is not None:
            return Reply("Please confirm or cancel your pending bill review first.", ("REVIEW_PENDING",))
        lowered = text.casefold()
        preference_recall = "what do you remember" in lowered or "remember about me" in lowered
        explicit_review = plan is None and self.reviews.recognizes(text)
        settings = getattr(self.interpreter, "settings", None)
        structured_review = (
            force_model and getattr(settings, "prompt", "v5") == "v5" and explicit_review
            and not self.reviews.pending
            and review_choice(text) not in AFFIRMATIVE | NEGATIVE
        )
        review_turn = plan is None and (self.reviews.pending or explicit_review and not structured_review)
        if review_turn and not self.bill_review_enabled:
            return self._bill_review_turn(text)
        review_control = review_turn and (
            review_choice(text) in AFFIRMATIVE | NEGATIVE or EDIT.fullmatch(text) or text.isdecimal()
        )
        route = None
        if force_model and plan is None and not review_control and (preference_recall or review_turn):
            route = self._classify_conversation(text, deadline)
            preference_recall = preference_recall or (route == "preference_recall" and not explicit_review)

        if preference_recall:
            self.reviews.last_submission = None
            return self._memory_reply("recall", text=text)

        if review_turn:
            if route == "other" and not explicit_review:
                return Reply("Your bill review is still pending. Answer the review question or say ‘cancel’ to start another request.",
                             ("REVIEW_PENDING",))
            return self._bill_review_turn(text)
        self.reviews.last_submission = None

        previous = self.pending
        area_reply = AREA_REPLY.fullmatch(text)
        if (plan is None and previous is not None and previous.intents[previous.next_index].kind is IntentKind.OUTAGE
                and area_reply is not None):
            candidate = normalize_code(area_reply.group(1))
            if candidate in self.areas:
                index = previous.next_index
                previous.intents = (
                    previous.intents[:index]
                    + (replace(previous.intents[index], area=candidate, grounding=(("area", "text"),)),)
                    + previous.intents[index + 1:]
                )
                self.pending = None
                self._emit("decision", code="AREA_CLARIFIED")
                return self._execute(previous, deadline, text)
            if candidate not in {"BILL", "BILLS", "OUTAGE", "OUTAGES", "HELP", "INVOICE", "BALANCE"}:
                return Reply(self._ask_area(), ("AREA_REQUIRED",))

        if self._has_pending_preference():
            proposal = self.memory.pending_preference
            if lowered == "yes":
                if proposal.get("operation") == "forget":
                    key = proposal["key"]
                    count = self.memory.forget_all() if key is None else self.memory.forget_preference(key)
                    self.memory.decline_pending()
                    self._clear_preference_context(count)
                    return Reply("Deleted the requested saved preferences. Operational service history is retained.",
                                 ("MEMORY_DELETED",))
                value = self.memory.approve_pending()
                if value is not None:
                    if self.memory.last_preference_changed:
                        self._clear_preference_context(self.memory.last_scrub_count)
                        self._emit("decision", code="MEMORY_REPLACED")
                    return Reply(f"Saved your approved preference: {value}.", ("MEMORY_SAVED",))
            if lowered == "no":
                self.memory.decline_pending()
                return Reply("I left your saved preferences as they were.", ("MEMORY_DECLINED",))

        if "what was my last service" in lowered:
            return self._memory_reply("last_service", text=text)
        if "what was the first service" in lowered:
            first = recall_first_service(self.memory.short_history())
            if first is None:
                return Reply("I cannot tell which service was first from the turns I retained.", ("MEMORY_UNKNOWN",))
            return Reply(f"Your first service request this session was {first.replace('_', ' ')}.", ("MEMORY_RECALL",))
        if lowered in {"forget all preferences", "delete all preferences", "forget everything"}:
            return self._memory_reply("forget", text=text)
        if lowered in {"forget preferred area", "delete preferred area", "forget my preferred area"}:
            return self._memory_reply("forget", "preferred_area", text=text)
        if lowered == "forget reply style":
            return self._memory_reply("forget", "reply_style", text=text)

        receipt_request = re.fullmatch(r"(?:find|check|show) (?:reading )?receipt\s+(\S+)", lowered)
        if receipt_request:
            result, code = self._customer_receipt(receipt_request[1])
            receipt = result.data if result is not None else None
            if receipt is not None:
                message = (f"Receipt {receipt.operation_id}: {receipt.value_kwh} kWh "
                           f"for meter {receipt.meter_id} on {receipt.reading_date}.")
            elif result is None:
                message = self._unavailable("meter-reading", code)
            else:
                message = "No matching receipt was found for this account."
            return Reply(message, (code,), (ReplyStep(code, message, receipt),))

        if (MEMORY_SAVE.search(lowered) and not MEMORY_FORGET.search(lowered)
                and AREA_PREFERENCE.search(lowered) and "area" in lowered):
            areas = self.areas.intersection(re.findall(r"\b[A-Z0-9_]+\b", text.upper()))
            if len(areas) == 1:
                area, = areas
                return self._memory_reply("save", "preferred_area", area, text=text)

        style_match = re.search(r"(?:save|remember|set|prefer).*(brief|detailed).*(?:reply|style)", lowered)
        if style_match and not MEMORY_FORGET.search(lowered):
            style = style_match.group(1).upper()
            return self._memory_reply("save", "reply_style", style, text=text)

        try:
            if plan is not None and not force_model:
                intents = plan
                if any(intent.kind is IntentKind.MEMORY for intent in plan):
                    intents = parse_plan(json.dumps({"intents": [intent_payload(intent) for intent in plan]}),
                                         text, self.areas)
                self._emit("decision", code="GUIDED_REQUEST", intents=[intent.kind.value for intent in intents])
            else:
                intents = self._interpret(text, deadline, force_model=force_model, expected_plan=plan)
        except ModelError:
            return Reply(
                "I couldn’t reach or get a usable response from the model. Please try again.",
                ("MODEL_UNAVAILABLE",),
            )
        except PlanError:
            if plan is not None:
                return Reply("The model couldn’t match the options you selected. Try again or turn off the Ollama switch.",
                             ("CLARIFICATION_REQUIRED",))
            return Reply(
                "I couldn’t interpret the request safely. Please rephrase the bill or outage lookup.",
                ("CLARIFICATION_REQUIRED",),
            )

        if len(intents) == 1 and intents[0].kind is IntentKind.BILL_REVIEW:
            intent = intents[0]
            if plan is not None and not force_model:
                try:
                    intent, = parse_plan(json.dumps({"intents": [intent_payload(intent)]}), text, self.areas)
                except PlanError:
                    return Reply("Please restate the bill or claimed usage you want reviewed.", ("CLARIFICATION_REQUIRED",))
            return self._bill_review_turn(text, intent)

        if len(intents) == 1 and intents[0].kind is IntentKind.MEMORY:
            intent = intents[0]
            return self._memory_reply(intent.memory_action, intent.memory_key, intent.memory_value, text=text)

        if previous is not None:
            self._emit("decision", code="REPLACED_PENDING_LOOKUP")
        self.pending = None
        return self._execute(PendingPlan(intents, self._foreign_account(text)), deadline, text)

    def _bill_review_turn(self, text, intent=None):
        """Handle bill review request or response."""
        if not self.bill_review_enabled:
            return Reply("I can help with electricity bill and outage lookups.", ("UNSUPPORTED",))
        if self._has_pending_preference():
            return Reply("Please confirm or cancel your pending preference first.", ("MEMORY_CONSENT_REQUIRED",))
        if self._foreign_account(text):
            return Reply("I can review bills and requests for the current demo account.", ("BILL_SCOPE_REFUSED",))
        self.pending = None
        self._turn_slots["intent_kinds"] = [IntentKind.BILL_REVIEW.value]

        def dispatch(tool, args, operation, describe):
            """Route bill review tools through Agent._run_tool so they share retry and audit handling."""
            return self._run_tool(tool, args, operation, failure_code="REVIEW_SERVICE_UNAVAILABLE", describe=describe)

        code, message = self.reviews.respond(text, self.connection, self.customer_id, self.session_date, self._emit,
                                             dispatch=dispatch, intent=intent, exact_approval=True)
        if code == "CIRCUIT_OPEN":
            message = self._unavailable("bill-review", code)
            if self.reviews.draft is not None:
                message += " The review draft is still waiting for your confirmation."
        if code == "REVIEW_CONFIRMATION_REQUIRED" and "exactly" not in message:
            message += " Reply exactly yes or no."
        return Reply(message, (code,), (ReplyStep(code, message, self.reviews.last_result),))

    def _clear_preference_context(self, scrub_count: int) -> None:
        """Clear context after preference change."""
        self.tool_outputs.clear()
        self.pending = None
        self.awaiting_reading_value = False
        self._emit("decision", code="MEMORY_SCRUBBED", count=scrub_count)

    def _memory_reply(self, action, key=None, value=None, *, text):
        """Handle memory save, recall, or forget actions."""
        if self._foreign_account(text):
            return Reply("I can only use preferences and history for this account.", ("MEMORY_SCOPE_REFUSED",))
        self._turn_slots["intent_kinds"] = [IntentKind.MEMORY.value]
        if action == "recall":
            return Reply(f"{self.memory.summary()} {self.memory.operational_summary()}", ("MEMORY_RECALL",))
        if action == "last_service":
            if "this session" in text.casefold():
                last = next((row["summary_code"] for row in reversed(self.memory.short_history())
                             if row["summary_code"] != "conversation"), None)
            else:
                last = self.memory.last_customer_service()
            if last is None:
                return Reply("I do not have an earlier service request in my history.", ("MEMORY_UNKNOWN",))
            return Reply(f"Your last service request was {last.replace('_', ' ')}.", ("MEMORY_RECALL",))
        if self._has_pending_preference():
            return Reply("Please confirm or discard your pending preference request first.", ("MEMORY_CONSENT_REQUIRED",))
        if action == "forget":
            self.memory.pending_preference = {"operation": "forget", "key": key}
            return Reply("Delete the requested saved preferences? Reply exactly yes or no.",
                         ("MEMORY_CONSENT_REQUIRED",))
        if action == "save":
            self.memory.propose_preference(key, value, self.session_date)
            label = {"preferred_area": "outage area", "reply_style": "reply style"}[key]
            return Reply(f"May I remember {value} as your preferred {label}? Reply exactly yes or no.",
                         ("MEMORY_CONSENT_REQUIRED",))
        return Reply("I can save, recall or forget approved preferences.", ("CLARIFICATION_REQUIRED",))

    def _memory_context(self, text):
        """Build context for LLM with history and preferences."""
        kinds = [kind.value for kind, pattern in ((IntentKind.BILL, BILL_WORDS), (IntentKind.OUTAGE, OUTAGE_WORDS),
                                                   (IntentKind.READING, READING_WORDS)) if pattern.search(text)]
        if AREA_FOLLOWUP.search(text) and IntentKind.OUTAGE.value not in kinds:
            kinds.append(IntentKind.OUTAGE.value)
        history = self.memory.short_history(current_intents=kinds)
        settings = getattr(self.interpreter, "settings", None)
        context_tokens = settings.context_tokens if isinstance(settings, ModelSettings) else 8192
        memories = self.memory.retrieve(kinds, self.session_date, k=6, token_budget=min(512, context_tokens // 8))
        preferences = {row["key"]: row["value"] for row in memories if row["kind"] == "preference"}
        return {
            "history": history,
            "saved_preferences": preferences,
            "long_term": [row for row in memories if row["kind"] != "preference"],
            "tool_outputs": self.tool_outputs[-8:],
        }

    def _foreign_account(self, text: str) -> bool:
        """Check if text references non-current accounts."""
        account_codes = {match.group().upper() for match in ACCOUNT_CODE.finditer(text)}
        meter_codes = {match.group().upper() for match in RR_CODE.finditer(text)}
        return bool(account_codes - {self.customer_id} or meter_codes - {self.meter_id})

    def _audit_model_calls(self, call_id: str, llm_call_ids=None):
        """Create audit context for model calls."""
        if not isinstance(self.interpreter, OllamaInterpreter):
            return nullcontext()

        def publish(event):
            """Send a model event to the audit log and collect its call ID when requested."""
            if llm_call_ids is not None:
                llm_call_ids.append(event["call_id"])
            self._emit("llm_call", **event)

        return self.interpreter.audit_calls(call_id, publish)

    def _classify_conversation(self, text: str, deadline: float) -> str | None:
        """Classify text as bill review, preference recall, or other."""
        classify = getattr(self.interpreter, "classify_conversation", None)
        remaining = deadline - monotonic()
        if classify is None or remaining <= 0:
            return None
        call_id = f"{self.turn_index}:model:1"
        self._emit("model_start", call_id=call_id, attempt=1, input_chars=len(text), purpose="conversation_routing")
        start = monotonic()
        try:
            with self._audit_model_calls(call_id):
                result = classify(text, review_stage=self.reviews.stage, timeout=remaining)
        except ModelError as error:
            self._record_model_end(call_id, error.code, start)
            return None

        route = None
        status = "OUTPUT_TRUNCATED" if result.truncated else "INVALID_ROUTE"
        if not result.truncated:
            try:
                payload = json.loads(result.content)
            except (ValueError, RecursionError):
                payload = None
            if (isinstance(payload, dict) and set(payload) == {"route"}
                    and payload["route"] in ("bill_review", "preference_recall", "other")):
                route, status = payload["route"], "VALID"
        self._record_model_end(call_id, status, start, result)
        return route

    def _record_model_end(self, call_id: str, status: str, start: float, result: ModelResult | None = None) -> None:
        """Emit model call completion with metrics."""
        metrics = {}
        if result is not None:
            metrics = {
                "total_duration_ns": result.total_duration_ns,
                "load_duration_ns": result.load_duration_ns,
                "prompt_eval_duration_ns": result.prompt_eval_duration_ns,
                "eval_duration_ns": result.eval_duration_ns,
                "prompt_parts": result.prompt_parts if isinstance(result.prompt_parts, dict) else None,
                "trimmed_parts": result.trimmed_parts if isinstance(result.trimmed_parts, dict) else None,
            }
        self._emit("model_end", call_id=call_id, status=status,
                   input_tokens=result.input_tokens if result is not None else None,
                   output_tokens=result.output_tokens if result is not None else None,
                   latency_ms=round((monotonic() - start) * 1000, 3), **metrics)

    def _interpret(self, text: str, deadline: float, *, force_model: bool = False,
                   expected_plan: tuple[Intent, ...] | None = None) -> tuple[Intent, ...]:
        """Parse user input into structured intents."""
        if self.direct_bills and not force_model and SIMPLE_BILL.fullmatch(text):
            bill_id = BILL_ID.search(text)
            try:
                period = billing_period(text, self.session_date)
            except ValueError as error:
                raise PlanError("INVALID_ARGUMENT") from error
            return (Intent(IntentKind.BILL, bill_id=bill_id[0].upper() if bill_id else None, period=period),)
        reading = READING_COMMAND.fullmatch(text)
        if reading:
            simple_reading = (Intent(IntentKind.READING, reading_kwh=int(reading.group(1))),)
            if not force_model:
                return simple_reading
            if expected_plan is None:
                expected_plan = simple_reading

        outage_fallback = None
        if expected_plan is None and SIMPLE_OUTAGE_REQUEST.fullmatch(text):
            outage_fallback = (Intent(IntentKind.OUTAGE),)
            expected_plan = outage_fallback

        context = self._memory_context(text)
        grounds = retained_slot_sources(context["history"], self.areas, self.memory.get_preference("preferred_area"))
        repair_code = None
        attempts = (1,) if outage_fallback is not None or self.mode == "baseline" else (1, 2)
        for attempt in attempts:
            remaining = deadline - monotonic()
            if remaining <= 0:
                raise ModelError("TIMEOUT", "The turn timed out.")
            call_id = f"{self.turn_index}:model:{attempt}"
            self._emit("model_start", call_id=call_id, attempt=attempt, input_chars=len(text))
            start = monotonic()
            try:
                with self._audit_model_calls(call_id):
                    contextual = getattr(type(self.interpreter), "complete_with_context", None)
                    if contextual is not None and self.mode != "baseline":
                        result = contextual(self.interpreter, text, repair_code=repair_code, timeout=remaining,
                                            context=context)
                    else:
                        result = self.interpreter.complete(text, repair_code=repair_code, timeout=remaining)
            except ModelError as error:
                self._record_model_end(call_id, error.code, start)
                if outage_fallback is not None:
                    break
                raise
            try:
                if result.truncated:
                    raise PlanError("OUTPUT_TRUNCATED")
                content = unpack_checks(result.content)[0] if result.steps else result.content
                intents = parse_plan(content, text, self.areas, memory_sources=grounds)
                if expected_plan is not None and intents != expected_plan:
                    raise PlanError("REQUEST_PLAN_MISMATCH")
                status = "VALID"
            except PlanError as error:
                status = error.code
                repair_code = error.code
            self._record_model_end(call_id, status, start, result)
            if status == "VALID":
                self._emit("decision", code="PLAN_ACCEPTED", intents=[intent.kind.value for intent in intents],
                           grounding=[dict(intent.grounding) for intent in intents])
                return intents
        if outage_fallback is not None:
            self._emit("decision", code="SIMPLE_OUTAGE_FALLBACK")
            return outage_fallback
        raise PlanError(repair_code or "INVALID_PLAN")

    def _react_trace(self, phase, step, *, tool=None, outcome_code=None, decision=None, reason_code=None,
                     llm_call_ids=(), **fields):
        """Emit ReAct step for tracing agent reasoning."""
        if self.mode == "react":
            self._emit("react_step", step=step, phase=phase, tool=tool, outcome_code=outcome_code,
                       decision=decision, reason_code=reason_code, llm_call_ids=llm_call_ids, **fields)

    def _adapt(self, plan, index, deadline, text):
        """Replan remaining steps based on tool observations."""
        replan = getattr(type(self.interpreter), "replan", None)
        if self.mode != "react" or replan is None:
            return None
        next_index = index + 1
        payload = {
            "customer_request": text,
            "plan": [intent_payload(intent) for intent in plan.intents],
            "observations": list(plan.trace.values()),
            "remaining_steps": [intent_payload(intent) for intent in plan.intents[next_index:]],
            "tools": TOOL_SPECS, "allowed_decisions": DECISIONS,
            "reason_codes": REASONS, "question_codes": QUESTIONS,
        }
        repair_code = None
        for attempt in (1, 2):
            timeout = deadline - monotonic()
            if timeout <= 0 or self._replan_calls >= MAX_REPLAN_CALLS:
                break
            self._replan_calls += 1
            call_id = f"{self.turn_index}:react:{self._replan_calls}"
            started, llm_call_ids = monotonic(), []
            self._emit("model_start", call_id=call_id, attempt=attempt, input_chars=len(text), purpose="react_replan")
            result = None
            try:
                with self._audit_model_calls(call_id, llm_call_ids):
                    result = replan(self.interpreter, payload, repair_code=repair_code, timeout=timeout)
                if result.truncated:
                    raise PlanError("OUTPUT_TRUNCATED")
                adapted = validate_adaptation(result.content, text, self.areas, plan.intents, next_index)
            except (ModelError, PlanError) as error:
                repair_code = error.code
                self._record_model_end(call_id, repair_code, started, result)
                self._react_trace("think", index, decision="repair" if attempt == 1 and isinstance(error, PlanError)
                                  else "fallback", reason_code=repair_code, llm_call_ids=llm_call_ids)
                if isinstance(error, ModelError):
                    break
            else:
                self._record_model_end(call_id, "VALID", started, result)
                self._react_trace("think", index, decision=adapted.decision, reason_code=adapted.reason,
                                  llm_call_ids=llm_call_ids)
                return adapted
        return None

    def _execute(self, plan: PendingPlan, deadline: float, text: str) -> Reply:
        """Execute plan steps and return outcomes."""
        steps = []
        self._react_trace("plan", plan.next_index)
        while plan.next_index < len(plan.intents):
            index = plan.next_index
            intent = plan.intents[index]
            if intent.kind.value not in self._turn_slots["intent_kinds"]:
                self._turn_slots["intent_kinds"].append(intent.kind.value)
            if monotonic() >= deadline:
                steps.append(ReplyStep("TURN_TIMEOUT", "I ran out of time before completing the remaining lookups."))
                break
            if self.mode == "react" and self._tool_actions >= MAX_TOOL_ACTIONS:
                steps.append(ReplyStep("TOOL_ACTION_LIMIT", "I reached the action limit for this request."))
                break

            self._tool_observation = None
            tool = {IntentKind.BILL: "get_bill", IntentKind.OUTAGE: "get_outage",
                    IntentKind.READING: "prepare_reading"}.get(intent.kind)
            self._react_trace("act", index, tool=tool)
            stop, step = self._step(intent, plan)
            self._emit("decision", action_index=index, code=step.code)
            steps.append(step)
            observation = self._tool_observation or {
                "tool": None, "outcome_code": step.code, "attempts": 0, "circuit_state": None,
            }
            plan.trace[index] = {"index": index, **observation}
            self._react_trace("observe", index, **observation)

            adapted = self._adapt(plan, index, deadline, text) if step.code in DEVIATIONS else None
            if adapted is not None:
                if adapted.decision in {"skip_remaining", "stop_and_report"}:
                    if index + 1 < len(plan.intents):
                        steps.append(ReplyStep("REMAINING_SKIPPED", remaining_steps_message(adapted.reason)))
                    break
                if adapted.decision == "ask_user":
                    if stop and step.code == "AREA_UNKNOWN" and adapted.question == "NEED_AREA":
                        self.pending = plan
                    steps[-1] = replace(step, text=react_question(adapted.question))
                    break
                if adapted.decision == "replace_remaining":
                    plan.intents = adapted.steps
                stop = stop and adapted.decision == "continue" and index + 1 == len(plan.intents)

            if stop:
                self.pending = plan
                break
            plan.advance(step.code)
        return Reply("\n".join(step.text for step in steps), tuple(step.code for step in steps), tuple(steps))

    def _step(self, intent: Intent, plan: PendingPlan) -> tuple[bool, ReplyStep]:
        """Execute single intent and return stop flag with result step."""
        if intent.when is not None and self.mode != "baseline":
            outcome = plan.observations.get(intent.when.after)
            action = "bill" if intent.kind is IntentKind.BILL else "reading submission"
            if outcome not in {Outcome.OUTAGE_ACTIVE.value, Outcome.OUTAGE_CLEAR.value}:
                return False, ReplyStep("CONDITION_UNKNOWN",
                                        f"I skipped the {action} because I couldn’t verify the outage status.")
            expected = Outcome.OUTAGE_ACTIVE if intent.when.condition is Condition.ACTIVE else Outcome.OUTAGE_CLEAR
            if outcome != expected.value:
                return False, ReplyStep("CONDITION_NOT_MET",
                                        f"I skipped the {action} because the outage condition was not met.")
        if intent.kind is IntentKind.READING:
            if intent.reading_kwh is None:
                self.awaiting_reading_value = True
                return True, ReplyStep("READING_VALUE_REQUIRED", "What meter reading in kWh should I submit?")
            day = parse_date(intent.reading_date) if intent.reading_date else self.session_date
            result = self._prepare_reading(intent.meter_id, intent.reading_kwh, day)
            code = result.code.value
            if result.code is Outcome.READING_CONFIRMATION_REQUIRED:
                pending = result.data
                self.pending_reading_operation = pending.operation_id
                message = (
                    f"Submit meter reading {pending.value_kwh} kWh for meter {pending.meter_id} "
                    f"on {pending.reading_date}? Reply exactly yes or no."
                )
                return True, ReplyStep(code, message, pending)
            if result.code is Outcome.READING_RECEIPT_FOUND:
                receipt = result.data
                message = (f"That reading was already saved. Receipt {receipt.operation_id}: "
                           f"{receipt.value_kwh} kWh for meter {receipt.meter_id} on {receipt.reading_date}.")
                return False, ReplyStep(code, message, receipt)
            if code in {"CIRCUIT_OPEN", "TOOL_UNAVAILABLE"}:
                message = self._unavailable("meter-reading", code)
            elif result.code is Outcome.READING_SCOPE_REFUSED:
                message = "I can submit readings only for the meter owned by this account."
            elif result.code is Outcome.READING_CONFLICT:
                message = "That reading date or operation conflicts with an existing reading."
            else:
                message = "That reading is invalid: check the date and kWh delta from the previous reading."
            return False, ReplyStep(code, message)
        if intent.kind in {IntentKind.UNSUPPORTED, IntentKind.BILL_REVIEW, IntentKind.MEMORY}:
            return False, ReplyStep("UNSUPPORTED", "I can help with electricity bill and outage lookups.")
        if intent.kind is IntentKind.BILL and plan.foreign_account_requested:
            return False, ReplyStep("BILL_SCOPE_REFUSED", "I can check bills for the current demo account.")
        if intent.kind is IntentKind.OUTAGE and intent.area is None:
            preferred = self.memory.get_preference("preferred_area")
            if preferred in self.areas:
                intent = replace(intent, area=preferred, grounding=(("area", "preference"),))
                self._emit("decision", code="AREA_DEFAULTED", grounding={"area": "preference"})
            else:
                return True, ReplyStep("AREA_REQUIRED", self._ask_area())
        step = self._call_tool(intent)
        if step.code == Outcome.AREA_UNKNOWN.value:
            return True, replace(step, text=self._ask_area())
        return False, step

    def _submit_approved_reading(self, operation_id: str, *, grant: bool) -> Reply:
        """Submit pending reading after approval and return result."""
        if grant:
            self.connection.execute(
                """UPDATE reading_operations SET state = 'APPROVED'
                   WHERE operation_id = ? AND customer_id = ? AND state = 'PENDING_APPROVAL'""",
                (operation_id, self.customer_id),
            )
            self.connection.commit()

        def recover_timeout() -> ToolResult | None:
            """Check for a saved receipt before retrying a reading submission that timed out."""
            self.connection.rollback()
            receipt = self._logged_receipt(operation_id)
            self._emit("reading_reconciliation", code=receipt.code.value)
            if receipt.code is Outcome.READING_RECEIPT_FOUND:
                return replace(receipt, code=Outcome.READING_SUBMITTED)
            return None

        result, code = self._run_tool(
            "submit_reading", {"operation_id": operation_id},
            lambda: submit_reading(self.connection, self.customer_id, operation_id, self.session_date),
            failure_code="READING_SUBMIT_FAILED", recover_timeout=recover_timeout,
        )
        if result is None:
            if code == "CIRCUIT_OPEN":
                return Reply(self._unavailable("meter-reading", code), (code,))
            try:
                result = recover_timeout()
            except (sqlite3.Error, OSError):
                self._emit("reading_reconciliation", code="RECONCILIATION_FAILED")
                return Reply(reading_failure_message(False), (code,))
            if result is None:
                return Reply(reading_failure_message(True), (code,))
            code = result.code.value

        self.pending_reading_operation = None
        if result.code is Outcome.READING_SUBMITTED:
            receipt = result.data
            message = (
                f"Reading submitted. Receipt {receipt.operation_id}: {receipt.value_kwh} kWh "
                f"for meter {receipt.meter_id} on {receipt.reading_date}."
            )
        elif result.code is Outcome.READING_EXPIRED:
            message = "The reading date is outside the allowed window. The request expired and nothing was saved."
        elif result.code is Outcome.READING_INVALID:
            message = "The reading no longer meets the meter or kWh requirements. Nothing was saved."
        else:
            message = "The reading could not be submitted. No change was confirmed."
        return Reply(message, (code,), (ReplyStep(code, message, result.data),))

    def _check_tool(self, tool, args):
        """Validate tool and args, return key and problem code."""
        key = (tool, tuple(sorted((name, value.upper() if isinstance(value, str) else value)
                                  for name, value in args.items())))
        if self.mode == "react" and self.turn_index and key in self._failed_actions:
            return key, "REPEATED_ACTION_BLOCKED"
        if self.mode == "react" and self.turn_index and self._tool_actions >= MAX_TOOL_ACTIONS:
            return key, "TOOL_ACTION_LIMIT"
        problem = validate_tool_args(tool, args, self.tool_context)
        if problem is None:
            self._tool_actions += 1
        return key, problem

    def _observe_tool(self, key, code, attempts, *, use_circuit=False):
        """Record tool execution outcome and circuit state."""
        tool = key[0]
        if code in {"TOOL_UNAVAILABLE", "CIRCUIT_OPEN", "READING_SUBMIT_FAILED", "AREA_UNKNOWN",
                    "READING_INVALID", "READING_CONFLICT", "READING_EXPIRED", "BILL_NOT_FOUND"}:
            self._failed_actions.add(key)
        state = None
        if use_circuit:
            with suppress(sqlite3.Error):
                row = self.connection.execute("SELECT state FROM tool_circuits WHERE tool_name = ?", (tool,)).fetchone()
                state = row["state"] if row is not None else None
        self._tool_observation = {"tool": tool, "outcome_code": code, "attempts": attempts, "circuit_state": state}

    def _log_tool(self, tool, args, operation, describe, *, returns_bool=False):
        """Execute tool and log outcome without circuit breaker."""
        call_id = uuid4().hex
        start = monotonic()
        code, status = "TOOL_UNAVAILABLE", "FAILED"
        key, problem = self._check_tool(tool, args)
        repeated_action = key in self._failed_actions
        attempts = int(problem is None)
        self._emit("tool_start", call_id=call_id, tool=tool)
        try:
            if problem is not None:
                code, status = problem, "REJECTED"
                return False if returns_bool else ToolResult(Outcome(problem))
            result = operation()
            code, status = describe(result), "SUCCESS"
            return result
        finally:
            self._observe_tool(key, code, attempts)
            self._emit("tool_end", call_id=call_id, tool=tool, code=code, status=status, backend=False,
                       attempts=attempts, repeated_action=repeated_action,
                       latency_ms=round((monotonic() - start) * 1000, 3), model_tokens=0)

    def _customer_receipt(self, operation_id):
        """Look up reading receipt by operation ID."""
        return self._run_tool(
            "get_reading_receipt", {"operation_id": operation_id},
            lambda: get_reading_receipt(self.connection, self.customer_id, operation_id),
            failure_code="TOOL_UNAVAILABLE",
        )

    def _logged_receipt(self, operation_id):
        """Look up and log reading receipt."""
        return self._log_tool(
            "get_reading_receipt", {"operation_id": operation_id},
            lambda: get_reading_receipt(self.connection, self.customer_id, operation_id),
            lambda result: result.code.value,
        )

    def _prepare_reading(self, meter_id, value, day):
        """Validate and prepare reading submission."""
        args = {"reading_kwh": value, "reading_date": day.isoformat()}
        if meter_id is not None:
            args["meter_id"] = meter_id
        result, code = self._run_tool(
            "prepare_reading", args,
            lambda: prepare_reading(
                self.connection, self.customer_id, meter_id, self.session_date, value, day,
                revisit_existing=self.revisit_existing_readings, read_existing_receipt=self._logged_receipt,
            ), failure_code="TOOL_UNAVAILABLE",
        )
        return result if result is not None else ToolResult(Outcome(code))

    def _cancel_reading(self, operation_id):
        """Revoke and cancel reading operation."""
        # Revocation is a local consent guard, independent of the cancel service.
        self.connection.execute(
            """UPDATE reading_operations SET state = 'PENDING_APPROVAL' WHERE operation_id = ?
               AND customer_id = ? AND state = 'APPROVED'""", (operation_id, self.customer_id),
        )
        self.connection.commit()

        def cancel():
            """Translate the database cancellation result into a tool outcome."""
            canceled = cancel_reading(self.connection, operation_id, customer_id=self.customer_id)
            return ToolResult(Outcome.READING_CANCELED if canceled else Outcome.READING_CONFLICT)

        return self._run_tool("cancel_reading", {"operation_id": operation_id}, cancel,
                              failure_code="READING_CANCEL_FAILED")

    def _discard_reading(self, *, lookup_cancel=False):
        """Cancel pending reading and clean up state."""
        operation_id = self.pending_reading_operation
        _, code = self._cancel_reading(operation_id)
        self.pending = None
        if code == "READING_CANCELED":
            self.pending_reading_operation = None
            return Reply("Reading submission canceled. No reading was saved.",
                         ("LOOKUP_CANCELED" if lookup_cancel else code,))
        if code == "READING_CONFLICT":
            self.pending_reading_operation = None
        prefix = self._unavailable("meter-reading", code) if code == "CIRCUIT_OPEN" else None
        row = self.connection.execute(
            "SELECT state FROM reading_operations WHERE operation_id = ? AND customer_id = ?",
            (operation_id, self.customer_id),
        ).fetchone()
        return Reply(cancellation_failure_message(prefix, approval_withdrawn=bool(row and row["state"] == "PENDING_APPROVAL")),
                     (code,))

    def _unavailable(self, service, code):
        """Format service unavailability message."""
        observation = self._tool_observation or {}
        if code == "CIRCUIT_OPEN":
            return circuit_message(service, observation.get("retry_after_seconds") or 1)
        return lookup_failure_message(service, observation.get("attempts", 0))

    def _run_tool(
        self, tool: str, args: dict, operation: Callable, *,
        failure_code: str, recover_timeout: Callable[[], ToolResult | None] | None = None, describe=None,
    ) -> tuple[object | None, str]:
        """Execute tool with reliability control and circuit breaking."""
        call_id = uuid4().hex
        self._emit("tool_start", call_id=call_id, tool=tool)
        start = monotonic()
        attempts = 0
        retry_after = None
        key, problem = self._check_tool(tool, args)
        repeated_action = key in self._failed_actions

        def record_attempt(attempt: ToolAttempt) -> None:
            """Track the latest attempt number and write its status to the audit log."""
            nonlocal attempts
            attempts = attempt.number
            self._emit("tool_attempt", call_id=call_id, tool=tool, attempt=attempt.number,
                       status=attempt.status, probe=attempt.probe, fault=attempt.fault, error=attempt.error)

        if problem is not None:
            result, code = None, problem
        else:
            try:
                call = self.reliability.call(tool, operation, on_attempt=record_attempt,
                                             recover_timeout=recover_timeout,
                                             on_circuit_open=lambda: self._emit("circuit_opened", call_id=call_id, tool=tool))
                result = call.value
                code = describe(result) if describe is not None else result.code.value
            except CircuitOpenError as error:
                retry_after = error.retry_after
                result, code = None, "CIRCUIT_OPEN"
            except (sqlite3.Error, RuntimeError, OSError):
                result, code = None, failure_code
        self._observe_tool(key, code, attempts, use_circuit=True)
        if retry_after is not None:
            self._tool_observation["retry_after_seconds"] = retry_after
        self._emit("tool_end", call_id=call_id, tool=tool, code=code,
                   attempts=attempts, repeated_action=repeated_action, retry_after_seconds=retry_after,
                   latency_ms=round((monotonic() - start) * 1000, 3), model_tokens=0)
        if result is not None:
            self.tool_outputs.append({"index": len(self.tool_outputs), "tool": tool, "outcome": code})
        return result, code

    def _call_tool(self, intent: Intent) -> ReplyStep:
        """Execute tool for bill or outage intent."""
        if intent.kind is IntentKind.BILL:
            def operation():
                """Look up the requested bill within the current customer's account."""
                return get_bill(
                    self.connection, self.customer_id, self.session_date,
                    bill_id=intent.bill_id, period=intent.period,
                )
            tool = "get_bill"
            args = {key: value for key, value in (("bill_id", intent.bill_id), ("period", intent.period))
                    if value is not None}
        else:
            def operation():
                """Check the requested area's outage status on the session date."""
                return get_outage(self.connection, intent.area, self.session_date)
            tool = "get_outage"
            args = {"area": intent.area}

        result, code = self._run_tool(tool, args, operation, failure_code="TOOL_UNAVAILABLE")
        if result is not None:
            if isinstance(result.data, Bill):
                self._turn_slots.update(bill_id=result.data.bill_id, period=result.data.period)
            if code in {"OUTAGE_ACTIVE", "OUTAGE_CLEAR"}:
                self._turn_slots["area"] = intent.area.upper()
            return ReplyStep(code, display(result, style=self.memory.get_preference("reply_style"),
                                           session_date=self.session_date, area=intent.area), result.data)
        if code in {"CIRCUIT_OPEN", "TOOL_UNAVAILABLE"}:
            service = "bill" if intent.kind is IntentKind.BILL else "outage"
            return ReplyStep(code, self._unavailable(service, code))
        message = {
            "REPEATED_ACTION_BLOCKED": "I skipped the repeated lookup because it already failed in this turn.",
            "TOOL_ACTION_LIMIT": "I reached the action limit for this request.",
            "BILL_NOT_FOUND": "No matching bill was found for this account.",
        }.get(code, "The lookup service is currently unavailable.")
        return ReplyStep(code, message)

    def _has_pending_preference(self) -> bool:
        """Check if preference confirmation is pending."""
        return self.memory.pending_preference is not None
