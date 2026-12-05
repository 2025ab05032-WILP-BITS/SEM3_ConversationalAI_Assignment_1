"""..Read-only electricity service tools."""

from datetime import date
import sqlite3

from .contracts import (
    Bill,
    BillStatus,
    BillingBreakdown,
    Outcome,
    Outage,
    ToolResult,
    normalize_code,
    parse_date,
    parse_period,
)


def get_bill(
    connection: sqlite3.Connection,
    customer_id: str,
    session_date: date,
    *,
    bill_id: str | None = None,
    period: str | None = None,
) -> ToolResult[Bill]:
    """Look up a visible bill within the supplied customer scope."""
    if bill_id is not None and period is not None:
        raise ValueError("Supply either a bill ID or a billing period.")
    params = [normalize_code(customer_id), session_date.isoformat()[:7]]
    where = "b.customer_id = ? AND b.period <= ?"
    if bill_id is not None:
        where += " AND b.bill_id = ?"
        params.append(normalize_code(bill_id))
    if period is not None:
        where += " AND b.period = ?"
        params.append(parse_period(period))
    row = connection.execute(
        f"""SELECT b.bill_id, b.period, b.amount_paise, b.status, b.due_date,
                   l.rr_no, l.previous_reading_kwh, l.present_reading_kwh, l.consumption_kwh,
                   l.tax_9_percent_paise, l.subsidy_subtotal_paise, l.arrears_paise, l.current_bill_paise
            FROM bills b LEFT JOIN billing_ledger l ON l.bill_id = b.bill_id
            WHERE {where} ORDER BY b.period DESC LIMIT 1""",
        params,
    ).fetchone()
    if row is None:
        return ToolResult(Outcome.BILL_NOT_FOUND)
    breakdown = None
    if row["rr_no"] is not None:
        breakdown = BillingBreakdown(
            rr_no=row["rr_no"],
            previous_reading_kwh=row["previous_reading_kwh"],
            present_reading_kwh=row["present_reading_kwh"],
            consumption_kwh=row["consumption_kwh"],
            tax_9_percent_paise=row["tax_9_percent_paise"],
            subsidy_subtotal_paise=row["subsidy_subtotal_paise"],
            arrears_paise=row["arrears_paise"],
            current_bill_paise=row["current_bill_paise"],
        )
    return ToolResult(
        Outcome.BILL_FOUND,
        Bill(
            bill_id=row["bill_id"],
            period=row["period"],
            amount_paise=row["amount_paise"],
            status=BillStatus(row["status"]),
            due_date=parse_date(row["due_date"]),
            breakdown=breakdown,
        ),
    )


def get_outage(
    connection: sqlite3.Connection, area_id: str, session_date: date
) -> ToolResult[Outage]:
    """Find the latest-starting active outage for a known area."""
    try:
        area = normalize_code(area_id)
    except ValueError:
        return ToolResult(Outcome.AREA_UNKNOWN)
    session_day = session_date.isoformat()
    row = connection.execute(
        """
        SELECT areas.area_id, outages.outage_id, outages.start_date,
               outages.end_date, outages.summary_code
        FROM areas
        LEFT JOIN outages ON outages.area_id = areas.area_id
            AND outages.start_date <= ? AND ? < outages.end_date
        WHERE areas.area_id = ?
        ORDER BY outages.start_date DESC, outages.outage_id ASC
        LIMIT 1
        """,
        (session_day, session_day, area),
    ).fetchone()
    if row is None:
        return ToolResult(Outcome.AREA_UNKNOWN)
    if row["outage_id"] is None:
        return ToolResult(Outcome.OUTAGE_CLEAR)
    return ToolResult(
        Outcome.OUTAGE_ACTIVE,
        Outage(
            outage_id=row["outage_id"],
            area_id=row["area_id"],
            start_date=parse_date(row["start_date"]),
            end_date=parse_date(row["end_date"]),
            summary_code=row["summary_code"],
        ),
    )
