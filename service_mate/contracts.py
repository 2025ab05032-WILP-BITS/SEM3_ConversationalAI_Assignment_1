"""Shared validation and typed tool results for ServiceMate."""

from dataclasses import dataclass
from datetime import date
from enum import Enum
import re
from typing import Generic, TypeVar


class BillStatus(str, Enum):
    DUE = "DUE"
    PAID = "PAID"
    PENDING = "PENDING"
    OVERDUE = "OVERDUE"


class Outcome(str, Enum):
    BILL_FOUND = "BILL_FOUND"
    BILL_NOT_FOUND = "BILL_NOT_FOUND"
    OUTAGE_ACTIVE = "OUTAGE_ACTIVE"
    OUTAGE_CLEAR = "OUTAGE_CLEAR"
    AREA_UNKNOWN = "AREA_UNKNOWN"
    INVALID_TOOL_ARGUMENT = "INVALID_TOOL_ARGUMENT"
    TOOL_ACTION_LIMIT = "TOOL_ACTION_LIMIT"
    REPEATED_ACTION_BLOCKED = "REPEATED_ACTION_BLOCKED"
    READING_CONFIRMATION_REQUIRED = "READING_CONFIRMATION_REQUIRED"
    READING_SUBMITTED = "READING_SUBMITTED"
    READING_CANCELED = "READING_CANCELED"
    READING_INVALID = "READING_INVALID"
    READING_EXPIRED = "READING_EXPIRED"
    READING_SCOPE_REFUSED = "READING_SCOPE_REFUSED"
    READING_CONFLICT = "READING_CONFLICT"
    READING_CANCEL_FAILED = "READING_CANCEL_FAILED"
    TOOL_UNAVAILABLE = "TOOL_UNAVAILABLE"
    CIRCUIT_OPEN = "CIRCUIT_OPEN"
    READING_RECEIPT_FOUND = "READING_RECEIPT_FOUND"
    READING_RECEIPT_NOT_FOUND = "READING_RECEIPT_NOT_FOUND"


@dataclass(frozen=True)
class BillingBreakdown:
    rr_no: str
    previous_reading_kwh: int
    present_reading_kwh: int
    consumption_kwh: int
    tax_9_percent_paise: int
    subsidy_subtotal_paise: int
    arrears_paise: int
    current_bill_paise: int


@dataclass(frozen=True)
class Bill:
    bill_id: str
    period: str
    amount_paise: int
    status: BillStatus
    due_date: date
    breakdown: BillingBreakdown | None = None


@dataclass(frozen=True)
class Outage:
    outage_id: str
    area_id: str
    start_date: date
    end_date: date
    summary_code: str


Payload = TypeVar("Payload", Bill, Outage)


@dataclass(frozen=True)
class ToolResult(Generic[Payload]):
    code: Outcome
    data: Payload | None = None
    retryable: bool = False


def parse_date(value: str) -> date:
    """Validate a calendar date in YYYY-MM-DD format."""
    if not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value):
        raise ValueError("Expected a date in YYYY-MM-DD format.")
    try:
        return date.fromisoformat(value)
    except ValueError as error:
        raise ValueError("Expected a valid calendar date in YYYY-MM-DD format.") from error


def parse_period(value: str) -> str:
    """Accept only real calendar months written in YYYY-MM format."""
    if not re.fullmatch(r"[0-9]{4}-[0-9]{2}", value):
        raise ValueError("Expected a billing period in YYYY-MM format.")
    parse_date(value + "-01")
    return value


def normalize_code(value: str) -> str:
    """Standardize and validate identifiers used by the service."""
    code = value.strip().upper()
    if not re.fullmatch(r"[A-Z0-9_]{1,40}", code):
        raise ValueError("Expected a short ID containing letters, numbers, or underscores.")
    return code
