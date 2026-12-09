"""Conversation and local storage for bill usage reviews."""

from calendar import month_name
from contextlib import closing
from dataclasses import dataclass
from datetime import date
from pathlib import Path
import re
import sqlite3
from uuid import uuid4

from .audit import AuditLog, open_log
from .contracts import Bill, parse_period
from .db import DatabaseError, open_db
from .tools import get_bill


MONTHS = {name.casefold(): number for number, name in enumerate(month_name) if number}
NAMED_PERIOD = re.compile(rf"\b({'|'.join(MONTHS)})(?:\s+(\d{{4}}))?\b", re.I)
ISO_PERIOD = re.compile(r"\b\d{4}-\d{2}(?![-\d])")
BILL_ID = re.compile(r"\bB\d+\b", re.I)
REFERENCE = re.compile(r"\bBR-(\d{1,16})\b", re.I)
AMOUNT = re.compile(r"(?<![\w.,])([+-]?\d[\d,]*(?:\.\d+)?)\s*(?:kwh|units?)\b", re.I)
STATUS = re.compile(r"\b(?:update|status|progress|still open|how is|what happened)\b", re.I)
METER_READING = re.compile(r"\b(?:meter|actual reading|reading shown|reading on the display)\b", re.I)
MISSING_USAGE = re.compile(r"\b(?:missing|missed|difference|unbilled|underbilled|not included)\b", re.I)
AFFIRMATIVE = {"yes", "yes please", "yes submit it", "submit", "submit it", "please submit it", "confirm", "go ahead"}
NEGATIVE = {"no", "no thanks", "cancel", "cancel it", "do not submit", "don t submit"}
REFERENCE_OFFSET = 1041


@dataclass(frozen=True)
class BillReview:
    id: int
    bill_period: str
    missing_kwh: int
    filed_on: str
    status: str

    @property
    def reference(self) -> str:
        return f"BR-{self.id + REFERENCE_OFFSET}"


@dataclass
class ReviewDraft:
    bill: Bill
    amount: int | None
    missing_usage_confirmed: bool = False

    @property
    def month(self) -> str:
        return month_name[int(self.bill.period[-2:])]


class BillReviewStore:
    def __init__(self, billing_database: Path, customer: str):
        self.database = billing_database.resolve().with_name(f"{billing_database.stem}-bill-reviews.sqlite")
        self.customer = customer

    def file(self, bill: Bill, amount: int, day: date) -> tuple[BillReview, bool]:
        if type(amount) is not int or not 1 <= amount <= 999999:
            raise ValueError("Expected a positive whole number of kWh.")
        with closing(sqlite3.connect(self.database)) as connection, connection:
            connection.execute(
                """CREATE TABLE IF NOT EXISTS bill_reviews (
                       id INTEGER PRIMARY KEY,
                       customer_id TEXT NOT NULL,
                       bill_id TEXT NOT NULL,
                       bill_period TEXT NOT NULL,
                       missing_kwh INTEGER NOT NULL CHECK (missing_kwh BETWEEN 1 AND 999999),
                       filed_on TEXT NOT NULL,
                       status TEXT NOT NULL DEFAULT 'OPEN' CHECK (status IN ('OPEN', 'IN_REVIEW', 'CLOSED')),
                       UNIQUE (customer_id, bill_id, missing_kwh)
                   )"""
            )
            created = connection.execute(
                """INSERT INTO bill_reviews (customer_id, bill_id, bill_period, missing_kwh, filed_on)
                   VALUES (?, ?, ?, ?, ?) ON CONFLICT (customer_id, bill_id, missing_kwh) DO NOTHING""",
                (self.customer, bill.bill_id, bill.period, amount, day.isoformat()),
            ).rowcount == 1
            row = connection.execute(
                """SELECT id, bill_period, missing_kwh, filed_on, status FROM bill_reviews
                   WHERE customer_id = ? AND bill_id = ? AND missing_kwh = ?""",
                (self.customer, bill.bill_id, amount),
            ).fetchone()
        return BillReview(*row), created

    def recent(self, number: int | None = None) -> list[BillReview]:
        if not self.database.is_file():
            return []
        with closing(sqlite3.connect(self.database.as_uri() + "?mode=ro", uri=True)) as connection:
            rows = connection.execute(
                """SELECT id, bill_period, missing_kwh, filed_on, status FROM bill_reviews
                   WHERE customer_id = ? AND (? IS NULL OR id = ?) ORDER BY id DESC LIMIT 8""",
                (self.customer, number, number),
            )
            return [BillReview(*row) for row in rows]


def _period(text: str, day: date) -> str | None:
    if exact := ISO_PERIOD.search(text):
        return parse_period(exact[0])
    if named := NAMED_PERIOD.search(text):
        month = MONTHS[named[1].casefold()]
        year = int(named[2]) if named[2] else day.year - (month > day.month)
        return date(year, month, 1).isoformat()[:7]
    return None


def _amount(text: str) -> int:
    values = {match[1].replace(",", "") for match in AMOUNT.finditer(text)}
    if len(values) > 1:
        raise ValueError("Ask which amount to review.")
    number = next(iter(values), text.strip())
    if not re.fullmatch(r"[+]?[0-9]{1,6}", number) or not 1 <= int(number) <= 999999:
        raise ValueError("Expected whole kWh.")
    return int(number)


class BillReviewConversation:
    def __init__(self, billing_database: Path, customer: str, day: date, log_dir: Path):
        self.billing_database = billing_database
        self.customer = customer
        self.day = day
        self.store = BillReviewStore(billing_database, customer)
        self.session_id = uuid4().hex
        self.log = log_dir / f"{self.session_id}-bill-review.jsonl"
        self.turn_index = 0
        self.event_index = 0
        self.draft: ReviewDraft | None = None
        self.last_reference: int | None = None

    def turn(self, text: str) -> str:
        text = text.strip()
        if not text or len(text) > 1200:
            return "Tell me what looks wrong on your bill, or ask for an update on a review request."
        self.turn_index += 1
        with open_log(self.log) as stream:
            audit = AuditLog(stream, self.session_id)
            audit.event_index = self.event_index

            def trace(event, **fields):
                audit.emit(event, turn_index=self.turn_index, **fields)

            try:
                trace("turn_start", source="bill_review")
                try:
                    outcome, reply = self._respond(text, trace)
                except (DatabaseError, sqlite3.Error):
                    outcome = "REVIEW_SERVICE_UNAVAILABLE"
                    reply = "I couldn’t verify the result. Check your review status before trying to submit again."
                trace("reply", outcome_codes=(outcome,))
                return reply
            finally:
                self.event_index = audit.event_index

    def _bill(self, trace, *, period: str | None = None, bill_id: str | None = None) -> Bill | None:
        trace("tool_start", tool="get_bill")
        try:
            with open_db(self.billing_database) as connection:
                result = get_bill(connection, self.customer, self.day, period=period, bill_id=bill_id)
        except (DatabaseError, sqlite3.Error):
            trace("tool_end", tool="get_bill", code="TOOL_UNAVAILABLE")
            raise
        trace("tool_end", tool="get_bill", code=result.code.value)
        return result.data

    def _status(self, reference: int | None, trace) -> tuple[str, str]:
        trace("tool_start", tool="get_bill_review")
        try:
            reviews = self.store.recent(reference)
        except sqlite3.Error:
            trace("tool_end", tool="get_bill_review", code="TOOL_UNAVAILABLE")
            raise
        if not reviews:
            code = "REVIEW_NOT_FOUND"
            message = ("I couldn’t find that review request for this account." if reference is not None
                       else "There are no filed bill reviews for this account yet.")
        else:
            review = reviews[0]
            self.last_reference = review.id
            code = f"REVIEW_{review.status}"
            message = {
                "OPEN": f"**{review.reference}** is still open for review.",
                "IN_REVIEW": f"**{review.reference}** is being reviewed.",
                "CLOSED": f"**{review.reference}** is closed.",
            }[review.status]
        trace("tool_end", tool="get_bill_review", code=code)
        return code, message

    def _submit(self, draft: ReviewDraft, trace) -> tuple[str, str]:
        bill = self._bill(trace, bill_id=draft.bill.bill_id)
        if bill is None:
            self.draft = None
            return "BILL_NOT_FOUND", "I can’t find that bill for this account. Please start a new review."
        trace("tool_start", tool="file_bill_review")
        try:
            review, created = self.store.file(bill, draft.amount, self.day)
        except sqlite3.Error:
            trace("tool_end", tool="file_bill_review", code="TOOL_UNAVAILABLE")
            raise
        self.draft = None
        self.last_reference = review.id
        code = "REVIEW_FILED" if created else "REVIEW_ALREADY_FILED"
        trace("tool_end", tool="file_bill_review", code=code)
        if created:
            return code, f"Submitted as **{review.reference}**. It’s open for review."
        return code, f"**{review.reference}** was already filed for the same bill and amount."

    def _respond(self, text: str, trace) -> tuple[str, str]:
        command = " ".join(re.findall(r"\w+", text.casefold()))
        reference = REFERENCE.search(text)
        if reference is not None or STATUS.search(text):
            if reference:
                selected = int(reference[1]) - REFERENCE_OFFSET
            else:
                selected = None if re.search(r"\b(?:latest|most recent)\b", text, re.I) else self.last_reference
            return self._status(selected, trace)

        if self.draft is None:
            if command in AFFIRMATIVE or command in NEGATIVE:
                return "NO_PENDING_REVIEW", "There’s no review waiting for confirmation. Tell me which bill looks wrong."
            return self._start(text, trace)

        draft = self.draft
        if command in NEGATIVE:
            self.draft = None
            return "REVIEW_CANCELED", "Canceled the bill review request."
        if draft.missing_usage_confirmed:
            if command in AFFIRMATIVE:
                return self._submit(draft, trace)
            return "REVIEW_CONFIRMATION_REQUIRED", self._confirmation(draft)
        if draft.amount is None:
            try:
                draft.amount = _amount(text)
            except ValueError:
                return "REVIEW_AMOUNT_REQUIRED", "How many kWh are missing? Enter a positive whole number."
            return "REVIEW_MEANING_REQUIRED", self._clarification(draft)
        missing, meter = bool(MISSING_USAGE.search(text)), bool(METER_READING.search(text))
        if meter and not missing:
            draft.amount = None
            return "REVIEW_AMOUNT_REQUIRED", (
                "I can review the amount missing from the bill. How many kWh are missing? "
                "To submit the meter reading itself, use Chat."
            )
        if missing and not meter:
            if AMOUNT.search(text):
                try:
                    draft.amount = _amount(text)
                except ValueError:
                    draft.amount = None
                    return "REVIEW_AMOUNT_REQUIRED", "How many kWh are missing? Enter a positive whole number."
            draft.missing_usage_confirmed = True
            return "REVIEW_CONFIRMATION_REQUIRED", self._confirmation(draft)
        return "REVIEW_MEANING_REQUIRED", self._clarification(draft)

    def _start(self, text: str, trace) -> tuple[str, str]:
        bill_id = BILL_ID.search(text)
        try:
            period = None if bill_id else _period(text, self.day)
        except ValueError:
            return "BILL_PERIOD_REQUIRED", "Which billing month should I check? Use a month and year such as November 2026."
        if not (bill_id or period or re.search(r"\bbills?\b", text, re.I)):
            return "BILL_PERIOD_REQUIRED", "Which bill should I review? Try “My November bill is missing 42 units.”"
        bill = self._bill(trace, period=period, bill_id=bill_id[0] if bill_id else None)
        if bill is None:
            return "BILL_NOT_FOUND", "I couldn’t find that bill for this account. Check the billing month or bill ID."
        try:
            amount = _amount(text)
        except ValueError:
            amount = None
        draft = self.draft = ReviewDraft(bill, amount)
        found = f"I found your {draft.month} bill."
        if amount is None:
            return "REVIEW_AMOUNT_REQUIRED", f"{found} How many kWh would you like me to check?"
        return "REVIEW_MEANING_REQUIRED", f"{found} {self._clarification(draft)}"

    @staticmethod
    def _clarification(draft: ReviewDraft) -> str:
        return f"Is {draft.amount:,} kWh the amount missing from the bill, or is {draft.amount:,} the reading shown on your meter?"

    @staticmethod
    def _confirmation(draft: ReviewDraft) -> str:
        return (f"I can file a request to review {draft.amount:,} kWh of missing usage "
                f"on your {draft.month} bill. Should I submit it?")
