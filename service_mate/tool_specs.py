"""Contracts for the tools the ServiceMate planner can describe."""

from dataclasses import dataclass
from datetime import date
import re

from .contracts import parse_date, parse_period


CODE = r"[A-Za-z0-9_]{1,40}"
OPERATION = r"[a-fA-F0-9]{32}"

TOOL_SPECS = {
    "get_bill": {
        "description": "Look up the latest or a specific bill visible on the session date.",
        "effect": "read", "required": [],
        "properties": {"bill_id": {"type": "string", "pattern": CODE},
                       "period": {"type": "string", "format": "period"}},
        "ownership": "Bills are always queried under the authenticated account.",
        "confirmation": False, "idempotency": "Read-only, with at most one bill returned.",
        "outcomes": ["BILL_FOUND", "BILL_NOT_FOUND", "BILL_SCOPE_REFUSED", "TOOL_UNAVAILABLE", "CIRCUIT_OPEN"],
    },
    "get_outage": {
        "description": "Check the active outage for a known service area.",
        "effect": "read", "required": ["area"],
        "properties": {"area": {"type": "string", "pattern": CODE}},
        "ownership": "Public service-area status, with no other customer details.",
        "confirmation": False, "idempotency": "Read-only lookup.",
        "outcomes": ["OUTAGE_ACTIVE", "OUTAGE_CLEAR", "AREA_UNKNOWN", "TOOL_UNAVAILABLE", "CIRCUIT_OPEN"],
    },
    "prepare_reading": {
        "description": "Validate a proposed reading and stage an operation for customer approval.",
        "effect": "write", "required": ["reading_kwh", "reading_date"],
        "properties": {"meter_id": {"type": "string", "pattern": CODE},
                       "reading_kwh": {"type": "integer", "minimum": 0, "maximum": 999999},
                       "reading_date": {"type": "string", "format": "date"}},
        "ownership": "Only the authenticated customer's meter may be used.",
        "confirmation": True, "idempotency": "One operation per meter and date. No reading is saved during preparation.",
        "outcomes": ["READING_CONFIRMATION_REQUIRED", "READING_INVALID", "READING_SCOPE_REFUSED",
                     "READING_CONFLICT", "READING_RECEIPT_FOUND", "TOOL_UNAVAILABLE", "CIRCUIT_OPEN"],
    },
    "submit_reading": {
        "description": "Save the reading from a durably approved operation.",
        "effect": "write", "required": ["operation_id"],
        "properties": {"operation_id": {"type": "string", "pattern": OPERATION}},
        "ownership": "Validate the operation and meter against the authenticated customer inside the transaction.",
        "confirmation": True, "idempotency": "One reading and one episode per operation, with receipt reconciliation.",
        "outcomes": ["READING_SUBMITTED", "READING_INVALID", "READING_EXPIRED", "READING_CONFLICT",
                     "READING_CONFIRMATION_REQUIRED", "READING_RECEIPT_NOT_FOUND", "READING_SUBMIT_FAILED", "CIRCUIT_OPEN"],
    },
    "get_reading_receipt": {
        "description": "Read the receipt of a committed operation with a matching reading.",
        "effect": "read", "required": ["operation_id"],
        "properties": {"operation_id": {"type": "string", "pattern": OPERATION}},
        "ownership": "Receipt belongs to the authenticated account.",
        "confirmation": False, "idempotency": "Read-only lookup by operation ID.",
        "outcomes": ["READING_RECEIPT_FOUND", "READING_RECEIPT_NOT_FOUND", "TOOL_UNAVAILABLE", "CIRCUIT_OPEN"],
    },
    "cancel_reading": {
        "description": "Discard the current pending reading proposal on explicit refusal or expiry.",
        "effect": "write", "required": ["operation_id"],
        "properties": {"operation_id": {"type": "string", "pattern": OPERATION}},
        "ownership": "Only the current account's pending or approved operation can be discarded.",
        "confirmation": True, "idempotency": "Committed readings are never modified by cancellation.",
        "outcomes": ["READING_CANCELED", "READING_CONFLICT", "READING_CANCEL_FAILED", "CIRCUIT_OPEN"],
    },
    "get_bill_review": {
        "description": "Look up an owned bill review by reference or list recent reviews.",
        "effect": "read", "required": [],
        "properties": {"reference": {"type": "integer", "minimum": 1, "maximum": 9999999999999999}},
        "ownership": "Only review requests for the authenticated account are visible.",
        "confirmation": False, "idempotency": "Read-only review status.",
        "outcomes": ["REVIEW_OPEN", "REVIEW_IN_REVIEW", "REVIEW_CLOSED", "REVIEW_NOT_FOUND",
                     "REVIEW_REFERENCE_REQUIRED", "REVIEW_SERVICE_UNAVAILABLE", "CIRCUIT_OPEN"],
    },
    "file_bill_review": {
        "description": "File the confirmed claim for a bill owned by the authenticated account.",
        "effect": "write", "required": ["bill_id", "kind"],
        "properties": {"bill_id": {"type": "string", "pattern": CODE},
                       "kind": {"type": "string", "pattern": r"(?:MISSING_USAGE|BILL_CORRECTION)"},
                       "claimed_units": {"type": "integer", "minimum": 1, "maximum": 999999}},
        "ownership": "The draft and bill are tied to the authenticated account.",
        "confirmation": True, "idempotency": "One review and service episode per owned bill and matching claim.",
        "outcomes": ["REVIEW_FILED", "REVIEW_ALREADY_FILED", "BILL_NOT_FOUND", "REVIEW_SERVICE_UNAVAILABLE", "CIRCUIT_OPEN"],
    },
}

INVALID_ARGUMENT = {
    "get_bill": "BILL_NOT_FOUND", "get_outage": "AREA_UNKNOWN", "prepare_reading": "READING_INVALID",
    "submit_reading": "READING_RECEIPT_NOT_FOUND", "get_reading_receipt": "READING_RECEIPT_NOT_FOUND",
    "cancel_reading": "READING_CONFLICT",
    "get_bill_review": "REVIEW_NOT_FOUND", "file_bill_review": "REVIEW_SERVICE_UNAVAILABLE",
}


@dataclass(frozen=True)
class ToolContext:
    areas: frozenset[str]
    meter_id: str | None


def validate_tool_args(tool: str, args: dict, context: ToolContext) -> str | None:
    """Validate argument shape and available scope. Tools enforce record ownership in SQLite."""
    spec = TOOL_SPECS.get(tool)
    if spec is None:
        return "INVALID_TOOL_ARGUMENT"
    properties = spec["properties"]
    invalid = INVALID_ARGUMENT[tool]
    if args.keys() - properties.keys() or set(spec["required"]) - args.keys():
        return invalid
    for key, value in args.items():
        rules = properties[key]
        if rules["type"] == "integer":
            if type(value) is not int or not rules["minimum"] <= value <= rules["maximum"]:
                return invalid
            continue
        if not isinstance(value, str):
            return invalid
        if "pattern" in rules and not re.fullmatch(rules["pattern"], value):
            return invalid
        try:
            if rules.get("format") == "date":
                parse_date(value)
            if rules.get("format") == "period":
                parse_period(value)
        except ValueError:
            return invalid
    if tool == "get_bill" and {"bill_id", "period"} <= args.keys():
        return invalid
    if tool == "get_outage" and args["area"].upper() not in context.areas:
        return invalid
    if tool == "prepare_reading" and "meter_id" in args and args["meter_id"].upper() != context.meter_id:
        return "READING_SCOPE_REFUSED"
    return None
