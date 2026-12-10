"""A bounded, read-only turn loop driven by actual tool observations."""

from contextlib import nullcontext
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
    AFFIRMATIVE, BILL_ID, EDIT, NEGATIVE, SIMPLE_BILL, BillReviewFlow, billing_period, review_choice,
)
from .contracts import Bill, Outcome, Outage, ToolResult, normalize_code, parse_date
from .intents import Condition, Intent, IntentKind, PlanError, parse_plan
from .llm import Interpreter, ModelError, ModelResult, OllamaInterpreter
from .memory import MemoryStore, recall_first_service
from .replies import display
from .reliability import CircuitOpenError, FailureSimulator, ReliabilityController, ToolAttempt
from .tools import (
    PendingReading, ReadingReceipt, cancel_reading, get_bill, get_outage,
    get_reading_receipt, prepare_reading, submit_reading,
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
    data: Bill | Outage | PendingReading | ReadingReceipt | None = None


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

    def advance(self, code: str) -> None:
        self.observations[self.next_index] = code
        self.next_index += 1


class Agent:
    def __init__(
        self, connection: sqlite3.Connection, customer_id: str, session_date: date,
        interpreter: Interpreter, audit: AuditLog, *, mode: str = "react",
        session_id: str | None = None, failures: FailureSimulator | None = None,
        revisit_existing_readings: bool = False,
        pending_preference: dict | None = None,
        tool_outputs: list[dict] | None = None,
        reviews: BillReviewFlow | None = None,
        direct_bills: bool = False,
    ):
        if mode not in {"react", "baseline"}:
            raise ValueError("Expected react or baseline mode.")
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
        self.pending: PendingPlan | None = None
        self.pending_reading_operation: str | None = None
        self.awaiting_reading_value = False
        self.turn_index = 0
        self.reliability = ReliabilityController(connection, failures)
        self.memory = MemoryStore(connection, self.customer_id, session_id or uuid4().hex)
        self.memory.pending_preference = pending_preference
        self.tool_outputs = list(tool_outputs or [])
        self.reviews = reviews if reviews is not None else BillReviewFlow()
        self.direct_bills = direct_bills
        pending = connection.execute(
            """SELECT operation_id FROM reading_operations
               WHERE customer_id = ? AND state IN ('PENDING_APPROVAL', 'APPROVED')
               ORDER BY created_turn DESC LIMIT 1""",
            (self.customer_id,),
        ).fetchone()
        self.pending_reading_operation = pending["operation_id"] if pending is not None else None

    def _emit(self, event: str, **fields) -> None:
        self.audit.emit(event, turn_index=self.turn_index, **fields)

    def turn(self, text: str, *, plan: tuple[Intent, ...] | None = None, force_model: bool = False) -> Reply:
        """Run free text or optionally verify guided intents through the model."""
        self.turn_index += 1
        start = monotonic()
        self._emit("turn_start")
        reply = self._handle(text.strip(), start + TURN_TIMEOUT_SECONDS, plan, force_model)
        for step in reply.steps:
            if step.code == "BILL_FOUND" or step.code == "BILL_NOT_FOUND":
                self.reviews.last_bill = step.data if isinstance(step.data, Bill) else None
        self._emit("reply", outcome_codes=reply.outcomes, latency_ms=round((monotonic() - start) * 1000, 3))
        services = {
            "OUTAGE_ACTIVE": "outage", "OUTAGE_CLEAR": "outage", "BILL_FOUND": "bill_lookup",
            "BILL_NOT_FOUND": "bill_lookup", "READING_SUBMITTED": "meter_reading",
            "READING_RECEIPT_FOUND": "meter_reading",
        }
        summary = next((services[code] for code in reversed(reply.outcomes) if code in services), "conversation")
        self.memory.record_turn(self.turn_index, self.session_date, summary, reply.outcomes)
        return reply

    def _ask_area(self) -> str:
        return "Which service area should I check?"

    def _handle(self, text: str, deadline: float, plan: tuple[Intent, ...] | None, force_model: bool) -> Reply:
        if not text:
            return Reply("Please enter a bill or outage request.", ("EMPTY_INPUT",))
        if len(text) > MAX_INPUT_LENGTH:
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
                    return self._execute(pending_plan, deadline)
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
                return Reply("That reading is invalid for this account or meter.", (code,))
            return Reply("Please provide the meter reading as a whole kWh number.",
                         ("READING_VALUE_REQUIRED",))

        if text.casefold() == "/cancel" and not self.reviews.pending:
            if self.pending_reading_operation is not None:
                self._cancel_reading()
                self.pending_reading_operation = None
            self.pending = None
            return Reply("Cleared any pending lookup or reading.", ("LOOKUP_CANCELED",))

        if self.pending_reading_operation is not None:
            normalized = text.strip().casefold().rstrip(".! ")
            approved = normalized == "continue" and self.connection.execute(
                "SELECT 1 FROM reading_operations WHERE operation_id = ? AND state = 'APPROVED'",
                (self.pending_reading_operation,),
            ).fetchone() is not None
            if normalized == "yes" or approved:
                result = self._submit_approved_reading(self.pending_reading_operation)
                if self.pending is None or self.pending_reading_operation is not None:
                    return result
                remaining = self.pending
                self.pending = None
                remaining.advance(result.outcomes[0])
                tail = self._execute(remaining, deadline)
                if not tail.outcomes:
                    return result
                return Reply(f"{result.text}\n{tail.text}", result.outcomes + tail.outcomes,
                             result.steps + tail.steps)
            if normalized == "no":
                canceled = self._cancel_reading()
                self.pending_reading_operation = None
                self.pending = None
                if canceled:
                    return Reply("Reading submission canceled. No reading was saved.", ("READING_CANCELED",))
                return Reply("The reading operation could not be canceled.", ("READING_CONFLICT",))
            if self.reviews.handles(text):
                return Reply("Please confirm or cancel your pending request first.",
                             ("READING_CONFIRMATION_REQUIRED",))
            return Reply("Please reply exactly yes or no. No reading will be changed until you approve.",
                         ("READING_CONFIRMATION_REQUIRED",))

        if self.reviews.pending and plan is not None:
            return Reply("Please confirm or cancel your pending bill review first.", ("REVIEW_PENDING",))
        lowered = text.casefold()
        preference_recall = "what do you remember" in lowered or "remember about me" in lowered
        explicit_review = plan is None and self.reviews.recognizes(text)
        review_turn = plan is None and (self.reviews.pending or explicit_review)
        review_control = review_turn and (
            review_choice(text) in AFFIRMATIVE | NEGATIVE or EDIT.fullmatch(text) or text.isdecimal()
        )
        route = None
        if force_model and plan is None and not review_control and (preference_recall or review_turn):
            route = self._classify_conversation(text, deadline)
            preference_recall = preference_recall or (route == "preference_recall" and not explicit_review)

        if preference_recall:
            self.reviews.last_submission = None
            return Reply(self.memory.summary() + " Operational service history is kept separately; ask for your last service request to recall it.",
                         ("MEMORY_RECALL",))

        if review_turn:
            if route == "other" and not explicit_review:
                return Reply("Your bill review is still pending. Answer the review question or say ‘cancel’ to start another request.",
                             ("REVIEW_PENDING",))
            if self._has_pending_preference():
                return Reply("Please confirm or cancel your pending preference first.",
                             ("MEMORY_CONSENT_REQUIRED",))
            if self._foreign_account(text):
                return Reply("I can review bills and requests for the current demo account.",
                             ("BILL_SCOPE_REFUSED",))
            self.pending = None
            code, message = self.reviews.respond(
                text, self.connection, self.customer_id, self.session_date, self._emit,
            )
            return Reply(message, (code,))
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
                    + (replace(previous.intents[index], area=candidate),)
                    + previous.intents[index + 1:]
                )
                self.pending = None
                self._emit("decision", code="AREA_CLARIFIED")
                return self._execute(previous, deadline)
            if candidate not in {"BILL", "BILLS", "OUTAGE", "OUTAGES", "HELP", "INVOICE", "BALANCE"}:
                return Reply(self._ask_area(), ("AREA_REQUIRED",))

        if text.strip().casefold() == "yes" and self._has_pending_preference():
            value = self.memory.approve_pending()
            if value is not None:
                return Reply(f"Saved your approved preference: {value}.", ("MEMORY_SAVED",))
        if text.strip().casefold() == "no" and self._has_pending_preference():
            self.memory.decline_pending()
            return Reply("I did not save that preference.", ("MEMORY_DECLINED",))

        if "what was my last service" in lowered:
            if "this session" in lowered:
                last = next((row["summary_code"] for row in reversed(self.memory.short_history())
                             if row["summary_code"] != "conversation"), None)
            else:
                last = self.memory.last_customer_service()
            if last is None:
                return Reply("I do not have an earlier service request in my history.", ("MEMORY_UNKNOWN",))
            return Reply(f"Your last service request was {last.replace('_', ' ')}.", ("MEMORY_RECALL",))
        if "what was the first service" in lowered:
            first = recall_first_service(self.memory.short_history())
            if first is None:
                return Reply("I cannot tell which service was first from the turns I retained.", ("MEMORY_UNKNOWN",))
            return Reply(f"Your first service request this session was {first.replace('_', ' ')}.", ("MEMORY_RECALL",))
        if lowered in {"forget all preferences", "delete all preferences", "forget everything"}:
            self.memory.forget_all()
            self.tool_outputs.clear()
            return Reply("Deleted your saved personal preferences. Operational service history is retained separately.",
                         ("MEMORY_DELETED",))
        if lowered in {"forget preferred area", "delete preferred area", "forget my preferred area"}:
            self.memory.forget_preference("preferred_area")
            self.tool_outputs.clear()
            return Reply("Deleted your saved personal preference for an outage area. Operational service history is retained separately.",
                         ("MEMORY_DELETED",))
        if lowered == "forget reply style":
            self.memory.forget_preference("reply_style")
            self.tool_outputs.clear()
            return Reply("Deleted your saved personal reply style preference. Operational service history is retained separately.",
                         ("MEMORY_DELETED",))

        receipt_request = re.fullmatch(r"(?:find|check|show) (?:reading )?receipt\s+(\S+)", lowered)
        if receipt_request:
            result, code = self._run_tool(
                "get_reading_receipt", 0,
                lambda: get_reading_receipt(self.connection, self.customer_id, receipt_request[1]),
                failure_code="TOOL_UNAVAILABLE",
            )
            receipt = result.data if result is not None else None
            if receipt is not None:
                message = (f"Receipt {receipt.operation_id}: {receipt.value_kwh} kWh "
                           f"for meter {receipt.meter_id} on {receipt.reading_date}.")
            elif result is None:
                message = "Receipt lookup is currently unavailable."
            else:
                message = "No matching receipt was found for this account."
            return Reply(message, (code,), (ReplyStep(code, message, receipt),))

        if AREA_PREFERENCE.search(lowered):
            areas = self.areas.intersection(re.findall(r"\b[A-Z0-9_]+\b", text.upper()))
            if len(areas) == 1:
                area, = areas
                self.memory.propose_preference("preferred_area", area, self.session_date)
                return Reply(f"May I remember {area} as your preferred outage area? Reply exactly yes or no.",
                             ("MEMORY_CONSENT_REQUIRED",))

        style_match = re.search(r"(?:save|remember|set|prefer).*(brief|detailed).*(?:reply|style)", lowered)
        if style_match:
            style = style_match.group(1).upper()
            self.memory.propose_preference("reply_style", style, self.session_date)
            return Reply(f"May I remember your preferred reply style as {style.lower()}? Reply exactly yes or no.",
                         ("MEMORY_CONSENT_REQUIRED",))

        try:
            if plan is not None and not force_model:
                intents = plan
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

        if previous is not None:
            self._emit("decision", code="REPLACED_PENDING_LOOKUP")
        self.pending = None
        return self._execute(PendingPlan(intents, self._foreign_account(text)), deadline)

    def _foreign_account(self, text: str) -> bool:
        account_codes = {match.group().upper() for match in ACCOUNT_CODE.finditer(text)}
        meter_codes = {match.group().upper() for match in RR_CODE.finditer(text)}
        return bool(account_codes - {self.customer_id} or meter_codes - {self.meter_id})

    def _audit_model_calls(self, call_id: str):
        if isinstance(self.interpreter, OllamaInterpreter):
            return self.interpreter.audit_calls(call_id, lambda event: self._emit("llm_call", **event))
        return nullcontext()

    def _classify_conversation(self, text: str, deadline: float) -> str | None:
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

        repair_code = None
        attempts = (1,) if outage_fallback is not None else (1, 2)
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
                    if contextual is not None:
                        preferences = dict(self.connection.execute(
                            "SELECT key, value FROM customer_preferences WHERE customer_id = ? AND consented = 1",
                            (self.customer_id,),
                        ).fetchall())
                        result = contextual(self.interpreter,
                            text, repair_code=repair_code, timeout=remaining,
                            context={
                                "history": self.memory.short_history(),
                                "saved_preferences": preferences,
                                "tool_outputs": self.tool_outputs[-8:],
                            },
                        )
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
                intents = parse_plan(result.content, text, self.areas)
                if expected_plan is not None and intents != expected_plan:
                    raise PlanError("REQUEST_PLAN_MISMATCH")
                status = "VALID"
            except PlanError as error:
                status = error.code
                repair_code = error.code
            self._record_model_end(call_id, status, start, result)
            if status == "VALID":
                self._emit("decision", code="PLAN_ACCEPTED", intents=[intent.kind.value for intent in intents])
                return intents
        if outage_fallback is not None:
            self._emit("decision", code="SIMPLE_OUTAGE_FALLBACK")
            return outage_fallback
        raise PlanError(repair_code or "INVALID_PLAN")

    def _execute(self, plan: PendingPlan, deadline: float) -> Reply:
        steps = []
        while plan.next_index < len(plan.intents):
            index = plan.next_index
            intent = plan.intents[index]
            if monotonic() >= deadline:
                steps.append(ReplyStep("TURN_TIMEOUT", "I ran out of time before completing the remaining lookups."))
                break

            stop, step = self._step(intent, plan)
            self._emit("decision", action_index=index, code=step.code)
            steps.append(step)
            if stop:
                self.pending = plan
                break
            plan.advance(step.code)
        return Reply("\n".join(step.text for step in steps), tuple(step.code for step in steps), tuple(steps))

    def _step(self, intent: Intent, plan: PendingPlan) -> tuple[bool, ReplyStep]:
        if intent.when is not None:
            outcome = plan.observations.get(intent.when.after)
            action = "bill" if intent.kind is IntentKind.BILL else "reading submission"
            if self.mode == "baseline":
                message = "Please request the conditional bill lookup separately." if action == "bill" else (
                    "Please request the reading submission separately.")
                return False, ReplyStep("BASELINE_CONDITIONAL", message)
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
                return False, ReplyStep(code, "That reading was already saved.", result.data)
            if result.code is Outcome.READING_SCOPE_REFUSED:
                message = "I can submit readings only for the meter owned by this account."
            elif result.code is Outcome.READING_CONFLICT:
                message = "That reading date or operation conflicts with an existing reading."
            else:
                message = "That reading is invalid: check the date and kWh delta from the previous reading."
            return False, ReplyStep(code, message)
        if intent.kind is IntentKind.UNSUPPORTED:
            return False, ReplyStep("UNSUPPORTED", "I can help with electricity bill and outage lookups.")
        if intent.kind is IntentKind.BILL and plan.foreign_account_requested:
            return False, ReplyStep("BILL_SCOPE_REFUSED", "I can check bills for the current demo account.")
        if intent.kind is IntentKind.OUTAGE and intent.area is None:
            preferred = self.memory.get_preference("preferred_area")
            if preferred in self.areas:
                intent = replace(intent, area=preferred)
            else:
                return True, ReplyStep("AREA_REQUIRED", self._ask_area())
        step = self._call_tool(intent, plan.next_index)
        if step.code == Outcome.AREA_UNKNOWN.value:
            return True, replace(step, text=self._ask_area())
        return False, step

    def _submit_approved_reading(self, operation_id: str) -> Reply:
        self.connection.execute(
            """UPDATE reading_operations SET state = 'APPROVED'
               WHERE operation_id = ? AND customer_id = ? AND state = 'PENDING_APPROVAL'""",
            (operation_id, self.customer_id),
        )
        self.connection.commit()

        def recover_timeout() -> ToolResult | None:
            self.connection.rollback()
            receipt = self._logged_receipt(operation_id)
            self._emit("reading_reconciliation", code=receipt.code.value)
            if receipt.code is Outcome.READING_RECEIPT_FOUND:
                return replace(receipt, code=Outcome.READING_SUBMITTED)
            return None

        result, code = self._run_tool(
            "submit_reading", 0, lambda: submit_reading(self.connection, self.customer_id, operation_id),
            failure_code="READING_SUBMIT_FAILED", recover_timeout=recover_timeout,
        )
        if result is None:
            message = "I couldn't confirm whether the reading was saved. No receipt is available."
            return Reply(message, (code,))

        self.pending_reading_operation = None
        if result.code is Outcome.READING_SUBMITTED:
            receipt = result.data
            message = (
                f"Reading submitted. Receipt {receipt.operation_id}: {receipt.value_kwh} kWh "
                f"for meter {receipt.meter_id} on {receipt.reading_date}."
            )
        else:
            message = "The reading could not be submitted. No change was confirmed."
        return Reply(message, (code,), (ReplyStep(code, message, result.data),))

    def _log_tool(self, tool, operation, describe):
        call_id = uuid4().hex
        start = monotonic()
        code, status = "TOOL_UNAVAILABLE", "FAILED"
        self._emit("tool_start", call_id=call_id, tool=tool)
        try:
            result = operation()
            code, status = describe(result), "SUCCESS"
            return result
        finally:
            self._emit("tool_end", call_id=call_id, tool=tool, code=code, status=status,
                       attempts=1, latency_ms=round((monotonic() - start) * 1000, 3), model_tokens=0)

    def _logged_receipt(self, operation_id):
        return self._log_tool(
            "get_reading_receipt", lambda: get_reading_receipt(self.connection, self.customer_id, operation_id),
            lambda result: result.code.value,
        )

    def _prepare_reading(self, meter_id, value, day):
        return self._log_tool(
            "prepare_reading",
            lambda: prepare_reading(
                self.connection, self.customer_id, meter_id, self.session_date, value, day,
                revisit_existing=self.revisit_existing_readings, read_existing_receipt=self._logged_receipt,
            ),
            lambda result: result.code.value,
        )

    def _cancel_reading(self):
        return self._log_tool(
            "cancel_reading", lambda: cancel_reading(self.connection, self.pending_reading_operation),
            lambda canceled: "READING_CANCELED" if canceled else "READING_CONFLICT",
        )

    def _run_tool(
        self, tool: str, index: int, operation: Callable[[], ToolResult], *,
        failure_code: str, recover_timeout: Callable[[], ToolResult | None] | None = None,
    ) -> tuple[ToolResult | None, str]:
        call_id = f"{self.turn_index}:tool:{index + 1}"
        self._emit("tool_start", call_id=call_id, tool=tool)
        start = monotonic()
        attempts = 0

        def record_attempt(attempt: ToolAttempt) -> None:
            nonlocal attempts
            attempts = attempt.number
            self._emit("tool_attempt", call_id=call_id, tool=tool, attempt=attempt.number,
                       status=attempt.status, probe=attempt.probe, fault=attempt.fault, error=attempt.error)

        try:
            call = self.reliability.call(tool, operation, on_attempt=record_attempt,
                                         recover_timeout=recover_timeout,
                                         on_circuit_open=lambda: self._emit("circuit_opened", call_id=call_id, tool=tool))
            result = call.value
            code = result.code.value
        except CircuitOpenError:
            result, code = None, "CIRCUIT_OPEN"
        except (sqlite3.Error, RuntimeError, OSError):
            result, code = None, failure_code
        self._emit("tool_end", call_id=call_id, tool=tool, code=code,
                   attempts=attempts,
                   latency_ms=round((monotonic() - start) * 1000, 3), model_tokens=0)
        if result is not None:
            try:
                output = display(result)
            except KeyError:
                output = result.code.value
            self.tool_outputs.append({"index": len(self.tool_outputs), "tool": tool, "result": output})
        return result, code

    def _call_tool(self, intent: Intent, index: int) -> ReplyStep:
        if intent.kind is IntentKind.BILL:
            def operation():
                return get_bill(
                    self.connection, self.customer_id, self.session_date,
                    bill_id=intent.bill_id, period=intent.period,
                )
            tool = "get_bill"
        else:
            def operation():
                return get_outage(self.connection, intent.area, self.session_date)
            tool = "get_outage"

        result, code = self._run_tool(tool, index, operation, failure_code="TOOL_UNAVAILABLE")
        if result is not None:
            return ReplyStep(code, display(result), result.data)
        message = ("The lookup service is temporarily unavailable." if code == "CIRCUIT_OPEN"
                   else "The lookup service is currently unavailable.")
        return ReplyStep(code, message)

    def _has_pending_preference(self) -> bool:
        return self.memory.pending_preference is not None
