"""A bounded, read-only turn loop driven by actual tool observations."""

from dataclasses import dataclass, field, replace
from datetime import date
import re
import sqlite3
from time import monotonic

from .audit import AuditLog
from .contracts import Outcome, normalize_code, parse_date
from .intents import Condition, Intent, IntentKind, PlanError, parse_plan
from .llm import Interpreter, ModelError
from .memory import MemoryStore
from .replies import display
from .reliability import CircuitOpenError, ReliabilityController
from .tools import cancel_reading, get_bill, get_outage, prepare_reading, submit_reading


MAX_INPUT_LENGTH = 1200
TURN_TIMEOUT_SECONDS = 120
ACCOUNT_CODE = re.compile(r"\b(?:C[0-9]+|[0-9]{10})\b", re.IGNORECASE)
RR_CODE = re.compile(r"\bAEH[0-9]+\b", re.IGNORECASE)
AREA_REPLY = re.compile(r"(?:area\s+)?([A-Za-z][A-Za-z0-9_]{0,39})[?!.]?", re.IGNORECASE)


@dataclass(frozen=True)
class Reply:
    text: str
    outcomes: tuple[str, ...]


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
        session_id: str = "in-process",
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
        self.pending: PendingPlan | None = None
        self.pending_reading_operation: str | None = None
        self.awaiting_reading_value = False
        self.turn_index = 0
        self.reliability = ReliabilityController(connection)
        self.memory = MemoryStore(connection, self.customer_id, session_id)
        pending = connection.execute(
            """SELECT operation_id FROM reading_operations
               WHERE customer_id = ? AND state IN ('PENDING_APPROVAL', 'APPROVED')
               ORDER BY created_turn DESC LIMIT 1""",
            (self.customer_id,),
        ).fetchone()
        self.pending_reading_operation = pending["operation_id"] if pending is not None else None

    def _emit(self, event: str, **fields) -> None:
        self.audit.emit(event, turn_index=self.turn_index, **fields)

    def turn(self, text: str) -> Reply:
        self.turn_index += 1
        start = monotonic()
        self._emit("turn_start")
        reply = self._handle(text.strip(), start + TURN_TIMEOUT_SECONDS)
        self._emit("reply", outcome_codes=reply.outcomes, latency_ms=round((monotonic() - start) * 1000, 3))
        summary = "outage" if any("OUTAGE" in code for code in reply.outcomes) else (
            "meter_reading" if any("READING" in code for code in reply.outcomes) else "bill_lookup"
        )
        self.memory.record_turn(self.turn_index, self.session_date, summary, reply.outcomes)
        return reply

    def _ask_area(self) -> str:
        return "Which area should I check? Available areas: " + ", ".join(sorted(self.areas)) + "."

    def _handle(self, text: str, deadline: float) -> Reply:
        if not text:
            return Reply("Please enter a bill or outage request.", ("EMPTY_INPUT",))
        if len(text) > MAX_INPUT_LENGTH:
            return Reply("Please shorten your request.", ("INPUT_TOO_LONG",))
        if self.awaiting_reading_value:
            normalized = text.strip()
            if re.fullmatch(r"[0-9]{1,6}", normalized):
                value = int(normalized)
                self.awaiting_reading_value = False
                result = prepare_reading(
                    self.connection, self.customer_id, None,
                    self.session_date, value, self.session_date,
                )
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

        if text.casefold() == "/cancel":
            if self.pending_reading_operation is not None:
                cancel_reading(self.connection, self.pending_reading_operation)
                self.pending_reading_operation = None
            self.pending = None
            return Reply("Cleared any pending lookup or reading.", ("LOOKUP_CANCELED",))

        if self.pending_reading_operation is not None:
            normalized = text.strip().casefold().rstrip(".! ")
            if normalized == "yes":
                operation_id = self.pending_reading_operation
                self.connection.execute(
                    "UPDATE reading_operations SET state = 'APPROVED' WHERE operation_id = ?",
                    (operation_id,),
                )
                self.connection.commit()
                try:
                    retry = self.reliability.call(
                        "submit_reading",
                        lambda: submit_reading(self.connection, self.customer_id, operation_id),
                    )
                    result = retry.value
                    code = result.code.value
                except CircuitOpenError:
                    code = "CIRCUIT_OPEN"
                    result = None
                except (sqlite3.Error, RuntimeError, TimeoutError, OSError):
                    code = "READING_SUBMIT_FAILED"
                    result = None

                if result is None:
                    message = "The reading could not be submitted. No confirmed result or receipt is available."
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
                return Reply(message, (code,))
            if normalized == "no":
                cancel_reading(self.connection, self.pending_reading_operation)
                self.pending_reading_operation = None
                return Reply("Reading submission canceled. No reading was saved.", ("READING_CANCELED",))
            return Reply("Please reply exactly yes or no. No reading will be changed until you approve.",
                         ("READING_CONFIRMATION_REQUIRED",))

        previous = self.pending
        area_reply = AREA_REPLY.fullmatch(text)
        if previous is not None and area_reply is not None:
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

        lowered = text.strip().casefold()
        if "what do you remember" in lowered or "remember about me" in lowered:
            return Reply(self.memory.summary(), ("MEMORY_RECALL",))
        if "what was my last service" in lowered:
            last = self.memory.last_service()
            if last is None:
                return Reply("I do not have an earlier service request in my history.", ("MEMORY_UNKNOWN",))
            return Reply(f"Your last service request was {last.replace('_', ' ')}.", ("MEMORY_RECALL",))
        if lowered in {"forget all preferences", "delete all preferences", "forget everything"}:
            self.memory.forget_all()
            return Reply("Deleted your approved preferences.", ("MEMORY_DELETED",))
        if lowered in {"forget preferred area", "delete preferred area", "forget my preferred area"}:
            self.memory.forget_preference("preferred_area")
            return Reply("Deleted your preferred area.", ("MEMORY_DELETED",))

        preference_match = re.search(r"(?:save|remember|set).*(north|east|west|south).*(?:preferred|preference|area)|(?:north|east|west|south).*(?:preferred|preference)", lowered)
        if preference_match:
            area_match = re.search(r"\b(north|east|west|south)\b", lowered)
            if area_match:
                area = area_match.group(1).upper()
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
            intents = self._interpret(text, deadline)
        except ModelError:
            return Reply(
                "I couldn’t reach or get a usable response from the model. Please try again.",
                ("MODEL_UNAVAILABLE",),
            )
        except PlanError:
            return Reply(
                "I couldn’t interpret the request safely. Please rephrase the bill or outage lookup.",
                ("CLARIFICATION_REQUIRED",),
            )

        if previous is not None:
            self._emit("decision", code="REPLACED_PENDING_LOOKUP")
        self.pending = None
        account_codes = {match.group().upper() for match in ACCOUNT_CODE.finditer(text)}
        meter_codes = {match.group().upper() for match in RR_CODE.finditer(text)}
        foreign_account = bool(account_codes - {self.customer_id} or meter_codes - {self.meter_id})
        return self._execute(PendingPlan(intents, foreign_account), deadline)

    def _interpret(self, text: str, deadline: float) -> tuple[Intent, ...]:
        repair_code = None
        for attempt in (1, 2):
            remaining = deadline - monotonic()
            if remaining <= 0:
                raise ModelError("TIMEOUT", "The turn timed out.")
            call_id = f"{self.turn_index}:model:{attempt}"
            self._emit("model_start", call_id=call_id, attempt=attempt, input_chars=len(text))
            start = monotonic()
            try:
                result = self.interpreter.complete(text, repair_code=repair_code, timeout=remaining)
            except ModelError as error:
                self._emit("model_end", call_id=call_id, status=error.code,
                           latency_ms=round((monotonic() - start) * 1000, 3),
                           input_tokens=None, output_tokens=None)
                raise
            try:
                if result.truncated:
                    raise PlanError("OUTPUT_TRUNCATED")
                intents = parse_plan(result.content, text, self.areas)
                status = "VALID"
            except PlanError as error:
                status = error.code
                repair_code = error.code
            self._emit(
                "model_end", call_id=call_id, status=status,
                input_tokens=result.input_tokens, output_tokens=result.output_tokens,
                total_duration_ns=result.total_duration_ns, load_duration_ns=result.load_duration_ns,
                prompt_eval_duration_ns=result.prompt_eval_duration_ns,
                eval_duration_ns=result.eval_duration_ns,
                latency_ms=round((monotonic() - start) * 1000, 3),
            )
            if status == "VALID":
                self._emit("decision", code="PLAN_ACCEPTED", intents=[intent.kind.value for intent in intents])
                return intents
        raise PlanError(repair_code or "INVALID_PLAN")

    def _execute(self, plan: PendingPlan, deadline: float) -> Reply:
        messages, codes = [], []
        while plan.next_index < len(plan.intents):
            index = plan.next_index
            intent = plan.intents[index]
            if monotonic() >= deadline:
                messages.append("I ran out of time before completing the remaining lookups.")
                codes.append("TURN_TIMEOUT")
                break

            stop, code, message = self._step(intent, plan)
            self._emit("decision", action_index=index, code=code)
            messages.append(message)
            codes.append(code)
            if stop:
                self.pending = plan
                break
            plan.advance(code)
        return Reply("\n".join(messages), tuple(codes))

    def _step(self, intent: Intent, plan: PendingPlan) -> tuple[bool, str, str]:
        if intent.kind is IntentKind.READING:
            if intent.reading_kwh is None:
                self.awaiting_reading_value = True
                return True, "READING_VALUE_REQUIRED", "What meter reading in kWh should I submit?"
            day = parse_date(intent.reading_date) if intent.reading_date else self.session_date
            result = prepare_reading(
                self.connection, self.customer_id, intent.meter_id,
                self.session_date, intent.reading_kwh, day,
            )
            code = result.code.value
            if result.code is Outcome.READING_CONFIRMATION_REQUIRED:
                pending = result.data
                self.pending_reading_operation = pending.operation_id
                message = (
                    f"Submit meter reading {pending.value_kwh} kWh for meter {pending.meter_id} "
                    f"on {pending.reading_date}? Reply exactly yes or no."
                )
                return True, code, message
            if result.code is Outcome.READING_SCOPE_REFUSED:
                message = "I can submit readings only for the meter owned by this account."
            elif result.code is Outcome.READING_CONFLICT:
                message = "That reading date or operation conflicts with an existing reading."
            else:
                message = "That reading is invalid: check the date and kWh delta from the previous reading."
            return False, code, message
        if intent.kind is IntentKind.UNSUPPORTED:
            return False, "UNSUPPORTED", "I can help with electricity bill and outage lookups."
        if intent.when is not None:
            outcome = plan.observations.get(intent.when.after)
            if self.mode == "baseline":
                return False, "BASELINE_CONDITIONAL", "Please request the conditional bill lookup separately."
            if outcome not in {Outcome.OUTAGE_ACTIVE.value, Outcome.OUTAGE_CLEAR.value}:
                return False, "CONDITION_UNKNOWN", "I skipped the bill because I couldn’t verify the outage status."
            expected = (
                Outcome.OUTAGE_ACTIVE.value if intent.when.condition is Condition.ACTIVE
                else Outcome.OUTAGE_CLEAR.value
            )
            if outcome != expected:
                return False, "CONDITION_NOT_MET", "I skipped the bill because the outage condition was not met."
        if intent.kind is IntentKind.BILL and plan.foreign_account_requested:
            return False, "BILL_SCOPE_REFUSED", "I can check bills for the current demo account."
        if intent.kind is IntentKind.OUTAGE and intent.area is None:
            preferred = self.memory.get_preference("preferred_area")
            if preferred in self.areas:
                intent = replace(intent, area=preferred)
            else:
                return True, "AREA_REQUIRED", self._ask_area()
        code, message = self._call_tool(intent, plan.next_index)
        if code == Outcome.AREA_UNKNOWN.value:
            return True, code, self._ask_area()
        return False, code, message

    def _call_tool(self, intent: Intent, index: int) -> tuple[str, str]:
        tool = "get_bill" if intent.kind is IntentKind.BILL else "get_outage"
        call_id = f"{self.turn_index}:tool:{index + 1}"
        self._emit("tool_start", call_id=call_id, tool=tool)
        start = monotonic()
        try:
            if intent.kind is IntentKind.BILL:
                def operation():
                    return get_bill(
                        self.connection, self.customer_id, self.session_date,
                        bill_id=intent.bill_id, period=intent.period,
                    )
            else:
                def operation():
                    return get_outage(self.connection, intent.area, self.session_date)

            result = self.reliability.call(tool, operation)
            code, message = result.value.code.value, display(result.value)
            attempts = result.attempts
        except CircuitOpenError:
            code, message = "CIRCUIT_OPEN", "The lookup service is temporarily unavailable."
            attempts = 0
        except (sqlite3.Error, RuntimeError, TimeoutError, OSError):
            code, message = "TOOL_UNAVAILABLE", "The lookup service is currently unavailable."
            attempts = 3
        self._emit("tool_end", call_id=call_id, tool=tool, code=code,
                   attempts=attempts,
                   latency_ms=round((monotonic() - start) * 1000, 3), model_tokens=0)
        return code, message

    def _has_pending_preference(self) -> bool:
        row = self.connection.execute(
            "SELECT 1 FROM pending_preferences WHERE customer_id = ? LIMIT 1",
            (self.customer_id,),
        ).fetchone()
        return row is not None
