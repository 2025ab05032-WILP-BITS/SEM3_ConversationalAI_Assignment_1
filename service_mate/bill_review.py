"""Collect confirmed bill requests and look up their saved status."""

from calendar import month_name
from dataclasses import dataclass
from datetime import date
from pathlib import Path
import re
import sqlite3
from time import monotonic
from uuid import uuid4

from .audit import AuditLog, customer_reference, open_log
from .contracts import Bill, normalize_code, parse_period
from .db import DatabaseError, open_db, write_database
from .tools import get_bill


MONTHS = {name.casefold(): number for number, name in enumerate(month_name) if number}
NAMED_PERIOD = re.compile(rf"\b({'|'.join(MONTHS)})(?:\s+(\d{{4}}))?\b", re.I)
ISO_PERIOD = re.compile(r"\b\d{4}-\d{2}(?![-\d])")
BILL_ID = re.compile(r"\bB\d+\b", re.I)
REFERENCE = re.compile(r"\bBR-(\d{1,16})\b", re.I)
AMOUNT = re.compile(r"(?<![\w.,])([+-]?\d[\d,]*(?:\.\d+)?)\s*(?:missing\s+)?(?:kwh|units?)\b", re.I)
USAGE_WORDS = re.compile(r"\b(?:usage|consumption|units?|kwh)\b", re.I)
SIMPLE_BILL = re.compile(
    rf"(?:please\s+)?(?:show(?: me)?|check|look up|can you show(?: me)?)\s+(?:my |the )?"
    rf"(?:latest bill|bill(?: (?:for )?(?:{ISO_PERIOD.pattern}|{BILL_ID.pattern}))?"
    rf"|(?:{'|'.join(MONTHS)})(?:\s+\d{{4}})? bill)[?!.]?", re.I,
)
STATUS = re.compile(r"\b(?:update|status|progress|still open|how is|what happened)\b", re.I)
BILL_TOPIC = re.compile(r"\b(?:bills?|billing|invoices?)\b", re.I)
BILL_ISSUE = re.compile(
    r"\b(?:wrong|incorrect|dispute|overcharged|overbilled|mistake|error|correct(?:ion)?|fix"
    r"|too (?:high|low)|charged (?:me )?twice|duplicate charge)\b", re.I,
)
REVIEW_TOPIC = re.compile(r"\b(?:reviews?|disputes?|requests?|cases?|corrections?)\b", re.I)
METER_READING = re.compile(r"\b(?:meter|actual reading|reading shown|reading on the display)\b", re.I)
MISSING_USAGE = re.compile(
    r"\b(?:missing|missed|unbilled|underbilled|not included"
    r"|(?:add|left out|omitted)\b.{0,45}\b(?:units?|kwh|usage))\b",
    re.I,
)
EDIT = re.compile(
    r"^(?:actually[,.! ]*|edit\b|change\b|(?:the )?(?:amount|reason|details) (?:is|should be)\b|make it\b)"
    r"\s*(?:it |the (?:amount|reason|details) )?(?:to\s+)?[ :]*", re.I,
)
AFFIRMATIVE = {"yes", "yes please", "yes submit it", "submit", "submit it", "please submit it", "confirm", "go ahead"}
NEGATIVE = {"no", "no thanks", "cancel", "cancel it", "do not submit", "don t submit"}
REFERENCE_OFFSET = 1041


@dataclass(frozen=True)
class BillReview:
    id: int
    bill_period: str
    missing_kwh: int | None
    filed_on: str
    status: str
    kind: str
    details: str

    @property
    def reference(self) -> str:
        """Return the human-readable BR-NNNN reference code for this review."""
        return f"BR-{self.id + REFERENCE_OFFSET}"

    @property
    def title(self) -> str:
        """Return a short display label that describes the kind of review."""
        return "Missing usage" if self.kind == "MISSING_USAGE" else "Bill correction"


def list_bill_reviews(
    connection: sqlite3.Connection, customer: str, number: int | None = None,
) -> list[BillReview]:
    """Return up to 15 recent bill reviews for the customer, optionally filtered by ID."""
    rows = connection.execute(
        """SELECT r.id, b.period, r.missing_kwh, r.filed_on, r.status, r.kind, r.details
           FROM service_requests AS r JOIN bills AS b ON b.bill_id = r.bill_id
           WHERE r.customer_id = ? AND (? IS NULL OR r.id = ?)
           ORDER BY r.id DESC LIMIT 15""",
        (customer, number, number),
    )
    return [BillReview(*row) for row in rows]


@dataclass
class ReviewDraft:
    bill: Bill
    kind: str
    amount: int | None = None
    details: str = ""
    missing_usage_confirmed: bool = False

    @property
    def ready(self) -> bool:
        """Return True when the draft has all required fields to be submitted."""
        if self.kind == "MISSING_USAGE":
            return self.amount is not None and self.missing_usage_confirmed
        return bool(self.details)

    @property
    def summary(self) -> str:
        """Return a one-line description of the draft's issue for use in confirmation messages."""
        if self.kind == "MISSING_USAGE":
            return f"{self.amount:,} kWh of missing usage"
        return self.details


def _file_review(connection: sqlite3.Connection, customer: str, draft: ReviewDraft, day: date):
    """Insert the review into service_requests and return the resulting row with a created flag."""
    if not draft.ready:
        raise ValueError("The request details must be complete before submission.")
    with connection:
        created = connection.execute(
            """INSERT INTO service_requests
                   (customer_id, bill_id, kind, details, missing_kwh, filed_on, updated_on)
               SELECT customer_id, bill_id, ?, ?, ?, ?, ?
               FROM bills WHERE bill_id = ? AND customer_id = ?
               ON CONFLICT DO NOTHING""",
            (draft.kind, draft.details, draft.amount, day.isoformat(), day.isoformat(),
             draft.bill.bill_id, customer),
        ).rowcount == 1
        row = connection.execute(
            """SELECT r.id, b.period, r.missing_kwh, r.filed_on, r.status, r.kind, r.details
               FROM service_requests AS r JOIN bills AS b ON b.bill_id = r.bill_id
               WHERE r.customer_id = ? AND r.bill_id = ? AND r.kind = ?
                 AND r.missing_kwh IS ? AND r.details = ? COLLATE NOCASE""",
            (customer, draft.bill.bill_id, draft.kind, draft.amount, draft.details),
        ).fetchone()
        if row is not None:
            connection.execute(
                """INSERT INTO service_episodes
                   (episode_id, customer_id, review_id, kind, created_at, summary_code)
                   VALUES (?, ?, ?, 'BILL_REVIEW', ?, 'REVIEW_FILED') ON CONFLICT DO NOTHING""",
                (f"BR-E-{row['id']}", customer, row["id"], row["filed_on"]),
            )
    return (BillReview(*row) if row else None), created


def billing_period(text: str, day: date) -> str | None:
    """Extract an ISO or named billing period from free text, defaulting the year to the session date."""
    if exact := ISO_PERIOD.search(text):
        return parse_period(exact[0])
    if named := NAMED_PERIOD.search(text):
        month = MONTHS[named[1].casefold()]
        year = int(named[2]) if named[2] else day.year - (month > day.month)
        return date(year, month, 1).isoformat()[:7]
    return None


def _amount(text: str) -> int | None:
    """Parse a single unambiguous positive integer kWh amount from customer text."""
    values = {match[1].replace(",", "") for match in AMOUNT.finditer(text)}
    if len(values) > 1:
        return None
    number = next(iter(values), text.strip())
    if not re.fullmatch(r"\+?[0-9]{1,6}", number):
        return None
    value = int(number)
    return value if value > 0 else None


def review_choice(text: str) -> str:
    """Normalise text to a whitespace-separated lowercase word sequence for command matching."""
    return " ".join(re.findall(r"\w+", text.casefold()))


def _trace_tool(trace, tool):
    """Start a tool trace entry and return a finish callback that records its outcome."""
    call_id = uuid4().hex
    started = monotonic()
    trace("tool_start", tool=tool, call_id=call_id)

    def finish(code):
        """Close the tool trace with its outcome and elapsed time."""
        trace("tool_end", tool=tool, call_id=call_id, code=code, attempts=1, model_tokens=0,
              status="FAILED" if code == "TOOL_UNAVAILABLE" else "SUCCESS",
              latency_ms=round((monotonic() - started) * 1000, 3))

    return finish


def _call_review_tool(trace, dispatch, tool, args, operation, describe):
    """Execute a review tool via the dispatch hook or directly, then emit its trace events."""
    if dispatch is not None:
        return dispatch(tool, args, operation, describe)
    finish = _trace_tool(trace, tool)
    try:
        value = operation()
    except sqlite3.Error:
        finish("TOOL_UNAVAILABLE")
        raise
    code = describe(value)
    finish(code)
    return value, code


@dataclass
class BillReviewFlow:
    """The structured context for a single customer's chat."""

    last_bill: Bill | None = None
    draft: ReviewDraft | None = None
    pending_issue: str | None = None
    last_reference: int | None = None
    last_submission: BillReview | None = None
    last_result: BillReview | None = None

    @property
    def pending(self) -> bool:
        """Indicate whether a draft or unresolved bill selection is waiting for a reply."""
        return self.draft is not None or self.pending_issue is not None

    def handles(self, text: str) -> bool:
        """Check whether the current message belongs to the bill review flow."""
        return self.pending or self.recognizes(text)

    def recognizes(self, text: str) -> bool:
        """Recognize an explicit review request without relying on a pending draft."""
        return bool(
            REFERENCE.search(text)
            or (STATUS.search(text) and REVIEW_TOPIC.search(text))
            or (self.last_reference is not None and re.fullmatch(r"any update[?.! ]*", text, re.I))
            or (self.last_submission is not None and review_choice(text) in AFFIRMATIVE)
            or (BILL_TOPIC.search(text) and (BILL_ISSUE.search(text) or MISSING_USAGE.search(text)))
            or (MISSING_USAGE.search(text) and USAGE_WORDS.search(text))
            or (self.last_bill is not None and re.match(
                r"^(?:that (?:looks|is) wrong|(?:the )?(?:tax|arrears|charge|amount|rate) (?:is|looks) wrong)\b",
                text, re.I))
        )

    @property
    def stage(self) -> str | None:
        """Summarize what the customer needs to provide next, if a review is in progress."""
        if self.pending_issue is not None:
            return "waiting for bill selection"
        if self.draft is None:
            return None
        if self.draft.ready:
            return "waiting for confirmation or an edit"
        if self.draft.kind == "BILL_CORRECTION":
            return "waiting for a description of the billing issue"
        if self.draft.amount is None:
            return "waiting for the missing kWh"
        return "waiting to clarify missing kWh vs. the reading on the meter"

    def respond(self, text, connection, customer, day, trace, *, dispatch=None, intent=None,
                exact_approval=False) -> tuple[str, str]:
        """Handle one review turn, including approvals, edits, and status requests."""
        self.last_result = None
        command = review_choice(text)
        if exact_approval:
            if command in AFFIRMATIVE and text.strip().casefold().rstrip(".!?") != "yes":
                return "REVIEW_CONFIRMATION_REQUIRED", "Reply exactly yes to submit or no to discard the bill review."
            if command in NEGATIVE and command not in {"no", "cancel"}:
                return "REVIEW_CONFIRMATION_REQUIRED", "Reply exactly yes to submit or no to discard the bill review."
        reference = REFERENCE.search(text)
        try:
            if reference or (STATUS.search(text) and (REVIEW_TOPIC.search(text) or self.draft is None)):
                latest = re.search(r"\b(?:latest|most recent)\b", text, re.I)
                selected = (int(reference[1]) - REFERENCE_OFFSET if reference else
                            None if latest else self.last_reference)
                self.last_submission = None
                return self._status(connection, customer, selected, bool(latest), trace, dispatch)
            if command in NEGATIVE and self.pending:
                self.pending_issue = None
                self.draft = None
                return "REVIEW_CANCELED", "Canceled the bill review request."
            if self.pending_issue is not None:
                if not (BILL_ID.search(text) or ISO_PERIOD.search(text) or NAMED_PERIOD.search(text)
                        or re.search(r"\blatest(?: bill)?\b", text, re.I)):
                    return "BILL_PERIOD_REQUIRED", "Which bill should I review? Give me a month, a bill ID, or say ‘latest bill’."
                return self._start(self.pending_issue, connection, customer, day, trace, dispatch, bill_hint=text)
            if self.draft is None:
                if self.last_submission and command in AFFIRMATIVE:
                    self.last_result = self.last_submission
                    return "REVIEW_ALREADY_FILED", f"Your request was already submitted as **{self.last_submission.reference}**."
                self.last_submission = None
                if command in AFFIRMATIVE or command in NEGATIVE:
                    return "NO_PENDING_REVIEW", "There’s no review waiting for confirmation. Tell me which bill looks wrong."
                return self._start(text, connection, customer, day, trace, dispatch, intent=intent)
            return self._continue(text, command, connection, customer, day, trace, dispatch)
        except sqlite3.Error:
            return "REVIEW_SERVICE_UNAVAILABLE", "I couldn’t verify the result. Check your request status before trying again."

    def _status(self, connection, customer, reference, latest, trace, dispatch):
        """Look up the customer's review and ask for a reference when several could match."""
        def describe(reviews):
            """Choose the tool outcome from the matching reviews and the requested reference."""
            if not reviews:
                return "REVIEW_NOT_FOUND"
            if len(reviews) > 1 and reference is None and not latest:
                return "REVIEW_REFERENCE_REQUIRED"
            return f"REVIEW_{reviews[0].status}"

        if reference is not None and reference < 1:
            return "REVIEW_NOT_FOUND", "I couldn’t find that review request for this account."
        args = {"reference": reference} if reference is not None else {}
        reviews, code = _call_review_tool(trace, dispatch, "get_bill_review", args,
                                          lambda: list_bill_reviews(connection, customer, reference), describe)
        if reviews is None:
            return code, "The bill-review lookup is temporarily unavailable."
        if not reviews:
            message = ("I couldn’t find that review request for this account." if reference is not None
                       else "There are no filed bill reviews for this account yet.")
        elif code == "REVIEW_REFERENCE_REQUIRED":
            choices = ", ".join(f"{item.reference} ({item.title.lower()})" for item in reviews[:4])
            message = f"Which request should I check? Your recent references are {choices}."
        else:
            review = self.last_result = reviews[0]
            self.last_reference = review.id
            message = {
                "OPEN": f"**{review.reference}** is still open for review.",
                "IN_REVIEW": f"**{review.reference}** is being reviewed.",
                "CLOSED": f"**{review.reference}** is closed.",
            }[review.status]
        return code, message

    def _start(self, text, connection, customer, day, trace, dispatch, *, bill_hint=None, intent=None):
        """Find the bill and create a draft, or ask which bill the customer means."""
        lookup = text if bill_hint is None else bill_hint
        matched_bill = BILL_ID.search(lookup)
        bill_id = intent.bill_id if intent is not None and intent.bill_id else (matched_bill[0] if matched_bill else None)
        try:
            period = None if bill_id else (intent.period if intent is not None and intent.period else billing_period(lookup, day))
        except ValueError:
            self.pending_issue = text
            return "BILL_PERIOD_REQUIRED", "Which billing month should I check? Use a month and year such as November 2026."
        explicit = bill_id or period or re.search(r"\blatest(?: bill)?\b", lookup, re.I)
        bill = self.last_bill if not explicit else None
        if bill is None:
            if not (explicit or BILL_TOPIC.search(text)):
                self.pending_issue = text
                return "BILL_PERIOD_REQUIRED", "Which bill should I review? Try “My November bill is missing 42 units.”"
            args = {key: value for key, value in (("bill_id", bill_id), ("period", period)) if value is not None}
            result, code = _call_review_tool(trace, dispatch, "get_bill", args,
                                             lambda: get_bill(connection, customer, day, **args),
                                             lambda value: value.code.value)
            if result is None:
                return code, "The bill lookup is temporarily unavailable. No review has been filed."
            bill = result.data
        if bill is None:
            self.last_bill = None
            return "BILL_NOT_FOUND", "I couldn’t find that bill for this account. Check the billing month or bill ID."
        self.last_bill = bill
        self.pending_issue = None
        units = intent.claimed_units if intent is not None else None
        missing = units is not None or bool(MISSING_USAGE.search(text) and USAGE_WORDS.search(text))
        kind = "MISSING_USAGE" if missing else "BILL_CORRECTION"
        draft = self.draft = ReviewDraft(bill, kind, units if units is not None else _amount(text) if missing else None)
        if units is not None and MISSING_USAGE.search(text) and not METER_READING.search(text):
            draft.missing_usage_confirmed = True
        if not missing and (reason := re.search(r"(?i)(?:\bbecause\s+|[.!]\s+)(.+)$", text)):
            draft.details = " ".join(reason[1].split())
        code, question = self._question(draft)
        return code, f"I found your {bill.period} bill. {question}"

    def _continue(self, text, command, connection, customer, day, trace, dispatch):
        """Apply the customer's clarification or edit and submit a ready draft only after approval."""
        draft = self.draft
        if command in AFFIRMATIVE:
            if draft.ready:
                return self._submit(draft, connection, customer, day, trace, dispatch)
            return self._question(draft)
        change = EDIT.match(text)
        if change:
            text = text[change.end():].strip()
            if not text:
                if draft.kind == "MISSING_USAGE":
                    draft.amount = None
                else:
                    draft.details = ""
                return self._question(draft)
        if draft.kind == "BILL_CORRECTION":
            if not draft.ready and MISSING_USAGE.search(text) and USAGE_WORDS.search(text):
                draft.kind = "MISSING_USAGE"
                draft.amount = _amount(text)
            elif not draft.ready or change:
                draft.details = " ".join(text.split())
            return self._question(draft)

        amount = _amount(text)
        missing = bool(MISSING_USAGE.search(text))
        meter = bool(METER_READING.search(text))
        if meter and not missing:
            draft.amount = None
            draft.missing_usage_confirmed = False
            return "REVIEW_AMOUNT_REQUIRED", (
                "How many kWh are missing? If you want to submit a meter reading, say ‘cancel’ to leave this review first."
            )
        if amount is not None:
            draft.amount = amount
            draft.missing_usage_confirmed = draft.missing_usage_confirmed and not meter
            if not missing:
                return self._question(draft)
        elif AMOUNT.search(text) or draft.amount is None or change:
            draft.amount = None
            return "REVIEW_AMOUNT_REQUIRED", "How many kWh are missing? Enter a positive whole number."
        if missing and not meter:
            draft.missing_usage_confirmed = True
        return self._question(draft)

    def _submit(self, draft, connection, customer, day, trace, dispatch):
        """File the confirmed draft and report its review reference to the customer."""
        def describe(filed):
            """Distinguish a newly filed review from an existing review or a missing bill."""
            review, created = filed
            return "BILL_NOT_FOUND" if review is None else ("REVIEW_FILED" if created else "REVIEW_ALREADY_FILED")

        args = {"bill_id": draft.bill.bill_id, "kind": draft.kind}
        if draft.amount is not None:
            args["claimed_units"] = draft.amount
        filed, code = _call_review_tool(trace, dispatch, "file_bill_review", args,
                                        lambda: _file_review(connection, customer, draft, day), describe)
        if filed is None:
            return code, "I couldn’t verify a filed review. Your draft is still waiting; reply yes later to try again."
        review, created = filed
        self.draft = None
        if review is None:
            return "BILL_NOT_FOUND", "I couldn’t find that bill for this account. Please start a new review."
        self.last_reference = review.id
        self.last_submission = self.last_result = review
        if created:
            return code, f"Submitted as **{review.reference}**. It’s open for review."
        return code, f"**{review.reference}** was already filed for this bill and issue."

    @staticmethod
    def _question(draft: ReviewDraft) -> tuple[str, str]:
        """Ask for the next missing detail or for confirmation when the draft is complete."""
        if draft.ready:
            if draft.kind == "BILL_CORRECTION":
                details = re.sub(r"([\\\\\x60*_\[\]<>!~|])", r"\\\1", draft.details)
                return "REVIEW_CONFIRMATION_REQUIRED", (
                    f"I can file a correction request for your {draft.bill.period} bill with this description."
                    f"\n\n“{details}”\n\nShould I submit it?"
                )
            return "REVIEW_CONFIRMATION_REQUIRED", (
                f"I can file a request to review {draft.summary} on your {draft.bill.period} bill. Should I submit it?"
            )
        if draft.kind == "BILL_CORRECTION":
            return "REVIEW_DETAILS_REQUIRED", "What looks wrong on this bill?"
        amount = draft.amount
        if amount is None:
            return "REVIEW_AMOUNT_REQUIRED", "How many kWh are missing?"
        return "REVIEW_MEANING_REQUIRED", (
            f"Is {amount:,} kWh the amount missing from the bill, or is {amount:,} the reading shown on your meter?"
        )


class BillReviewStore:
    """Read saved requests for the standalone Developer review view."""

    def __init__(self, database: Path, customer: str):
        """Scope bill review lookups to one customer and database."""
        self.database = database
        self.customer = customer

    def recent(self, number: int | None = None) -> list[BillReview]:
        """Load the customer's recent reviews, optionally limiting the lookup to one reference."""
        with open_db(self.database) as connection:
            return list_bill_reviews(connection, self.customer, number)


class BillReviewConversation(BillReviewFlow):
    """Run the same review workflow from the Developer review view."""

    def __init__(self, billing_database: Path, customer: str, day: date, log_dir: Path):
        """Set up the customer scope and a separate audit log for the review conversation."""
        super().__init__()
        self.store = BillReviewStore(billing_database, normalize_code(customer))
        self.day = day
        self.session_id = uuid4().hex
        self.log = log_dir / f"{self.session_id}-bill-review.jsonl"
        self.turn_index = 0
        self.event_index = 0

    def turn(self, text: str) -> str:
        """Run a review turn against the billing database and audit its outcome."""
        text = text.strip()
        if not text or len(text) > 1200:
            return "Tell me what looks wrong on your bill, or ask for an update on a review request."
        self.turn_index += 1
        try:
            with write_database(self.store.database) as (connection, _), open_log(self.log) as stream:
                audit = AuditLog(stream, self.session_id)
                audit.event_index = self.event_index

                def trace(event, **fields):
                    """Attach the current turn number to each review audit event."""
                    audit.emit(event, turn_index=self.turn_index, **fields)

                if self.event_index == 0:
                    audit.emit("session_started", source="bill_review", session_date=self.day.isoformat(),
                               customer_ref=customer_reference(self.store.customer))
                started = monotonic()
                trace("turn_start", source="bill_review")
                code, message = self.respond(text, connection, self.store.customer, self.day, trace)
                trace("reply", outcome_codes=(code,), latency_ms=round((monotonic() - started) * 1000, 3))
                self.event_index = audit.event_index
                return message
        except (DatabaseError, sqlite3.Error):
            return "I couldn’t verify the result. Check your review status before trying again."
