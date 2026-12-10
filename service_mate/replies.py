"""Render authoritative database results for both terminal entry points."""

from dataclasses import asdict
import json

from .contracts import Bill, Outcome, Outage, ToolResult


def _money(paise: int) -> str:
    rupees, fraction = divmod(abs(paise), 100)
    sign = "-" if paise < 0 else ""
    return f"INR {sign}{rupees}.{fraction:02d}"


def display(result: ToolResult, *, structured: bool = False) -> str:
    if structured:
        payload = asdict(result.data) if result.data is not None else None
        if isinstance(result.data, Bill) and result.data.breakdown is None:
            payload.pop("breakdown")
        return json.dumps({
            "code": result.code.value,
            "data": payload,
            "retryable": result.retryable,
        }, default=str)
    data = result.data
    if isinstance(data, Bill):
        summary = (
            f"Bill {data.bill_id} for {data.period}: {_money(data.amount_paise)}, "
            f"{data.status.value}, due {data.due_date}."
        )
        if data.breakdown is None:
            return summary
        detail = data.breakdown
        return (
            f"Bill {data.bill_id} for {data.period}. Net payable {_money(data.amount_paise)}, "
            f"{data.status.value}, due {data.due_date}. "
            f"Current bill {_money(detail.current_bill_paise)}, "
            f"arrears {_money(detail.arrears_paise)}, tax {_money(detail.tax_9_percent_paise)}, "
            f"subsidy {_money(detail.subsidy_subtotal_paise)}, and "
            f"consumption of {detail.consumption_kwh} kWh."
        )
    if isinstance(data, Outage):
        return (
            f"Active outage in {data.area_id}: {data.summary_code}. "
            f"Active from {data.start_date} until {data.end_date} (exclusive)."
        )
    return {
        Outcome.BILL_NOT_FOUND: "No matching bill was found for this account.",
        Outcome.OUTAGE_CLEAR: "No active outage was found in that area.",
        Outcome.AREA_UNKNOWN: "Unknown service area. Check the area name and try again.",
    }[result.code]


def react_question(code: str) -> str:
    return {
        "NEED_AREA": "Which service area should I check?",
        "NEED_VALUE": "What meter reading in kWh should I submit?",
    }[code]


def remaining_steps_message(reason: str) -> str:
    message = {
        "DEPENDENCY_UNKNOWN": "a required observation could not be verified",
        "TOOL_FAILED_TRY_INDEPENDENT": "a required service was unavailable",
        "NEED_AREA": "a service area is missing",
        "NEED_VALUE": "a meter reading value is missing",
        "INVALID_INPUT": "the supplied details could not be validated",
        "NOTHING_ELSE_POSSIBLE": "no remaining action could be completed safely",
    }[reason]
    return f"I skipped the remaining steps because {message}."
