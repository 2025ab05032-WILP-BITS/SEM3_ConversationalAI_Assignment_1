"""..Read-only electricity service tools."""

from datetime import date, timedelta
import sqlite3
from dataclasses import dataclass
from typing import Callable
from uuid import uuid4
import re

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


@dataclass(frozen=True)
class ReadingReceipt:
    operation_id: str
    meter_id: str
    reading_date: date
    value_kwh: int


@dataclass(frozen=True)
class PendingReading:
    operation_id: str
    meter_id: str
    reading_date: date
    value_kwh: int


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


def reading_problem(
    connection: sqlite3.Connection, customer_id: str, meter_id: str,
    session_date: date, reading_date: date, value_kwh: int,
) -> Outcome | None:
    """Validate reading date and value, return error if invalid."""
    if not session_date - timedelta(days=7) <= reading_date <= session_date:
        return Outcome.READING_EXPIRED
    if type(value_kwh) is not int or not 0 <= value_kwh <= 999999:
        return Outcome.READING_INVALID
    owner = connection.execute("SELECT customer_id FROM meters WHERE meter_id = ?", (meter_id,)).fetchone()
    if owner is None or owner["customer_id"] != customer_id:
        return Outcome.READING_SCOPE_REFUSED
    previous = connection.execute(
        "SELECT value_kwh FROM readings WHERE meter_id = ? ORDER BY reading_date DESC LIMIT 1", (meter_id,),
    ).fetchone()
    if previous is not None and not 0 <= value_kwh - previous["value_kwh"] <= 1000:
        return Outcome.READING_INVALID
    return None


def pending_readings(connection: sqlite3.Connection, customer_id: str) -> list[sqlite3.Row]:
    """Return awaiting-approval and approved readings for customer."""
    return connection.execute(
        """SELECT operation_id, meter_id, reading_date, value_kwh, state FROM reading_operations
           WHERE customer_id = ? AND state IN ('PENDING_APPROVAL', 'APPROVED')
           ORDER BY created_turn DESC, rowid DESC""", (customer_id,),
    ).fetchall()


def prepare_reading(
    connection: sqlite3.Connection,
    customer_id: str,
    meter_id: str | None,
    session_date: date,
    value_kwh: int,
    reading_date: date | None = None,
    *, revisit_existing: bool = False,
    read_existing_receipt: Callable[[str], ToolResult] | None = None,
) -> ToolResult:
    """Validate and create pending reading operation."""
    customer = normalize_code(customer_id)
    row = connection.execute(
        "SELECT meter_id FROM meters WHERE customer_id = ?",
        (customer,),
    ).fetchone()
    if row is None:
        return ToolResult(Outcome.READING_SCOPE_REFUSED)

    owned_meter = row["meter_id"]
    if meter_id is not None:
        if normalize_code(meter_id) != owned_meter:
            return ToolResult(Outcome.READING_SCOPE_REFUSED)
    day = reading_date or session_date
    problem = reading_problem(connection, customer, owned_meter, session_date, day, value_kwh)
    if problem is not None:
        return ToolResult(Outcome.READING_INVALID if problem is Outcome.READING_EXPIRED else problem)

    existing = connection.execute(
        "SELECT operation_id, state, value_kwh FROM reading_operations WHERE meter_id = ? AND reading_date = ?",
        (owned_meter, day.isoformat()),
    ).fetchone()
    if existing is not None:
        if revisit_existing and existing["state"] == "COMMITTED" and existing["value_kwh"] == value_kwh:
            operation_id = existing["operation_id"]
            if read_existing_receipt is not None:
                return read_existing_receipt(operation_id)
            return get_reading_receipt(connection, customer, operation_id)
        if existing["state"] != "CANCELED":
            return ToolResult(Outcome.READING_CONFLICT)

    operation_id = uuid4().hex
    try:
        if existing is not None:
            connection.execute(
                "DELETE FROM reading_operations WHERE operation_id = ? AND state = 'CANCELED'",
                (existing["operation_id"],),
            )
        connection.execute(
            """INSERT INTO reading_operations
               (operation_id, customer_id, meter_id, reading_date, value_kwh, state, created_turn)
               VALUES (?, ?, ?, ?, ?, 'PENDING_APPROVAL', 1)""",
            (operation_id, customer, owned_meter, day.isoformat(), value_kwh),
        )
        connection.commit()
    except sqlite3.Error:
        connection.rollback()
        return ToolResult(Outcome.READING_CONFLICT)

    return ToolResult(
        Outcome.READING_CONFIRMATION_REQUIRED,
        PendingReading(operation_id, owned_meter, day, value_kwh),
    )


def submit_reading(
    connection: sqlite3.Connection, customer_id: str, operation_id: str, session_date: date,
) -> ToolResult:
    """Finalize approved reading and create ledger entry."""
    customer = normalize_code(customer_id)
    # Serialize the final validation and the ledger write on the same SQLite snapshot.
    with connection:
        if not connection.in_transaction:
            connection.execute("BEGIN IMMEDIATE")
        row = connection.execute(
            """SELECT customer_id, meter_id, reading_date, value_kwh, state
               FROM reading_operations WHERE operation_id = ?""", (operation_id,),
        ).fetchone()
        if row is None or row["customer_id"] != customer:
            return ToolResult(Outcome.READING_RECEIPT_NOT_FOUND)
        if row["state"] == "COMMITTED":
            receipt = get_reading_receipt(connection, customer, operation_id)
            return ToolResult(Outcome.READING_SUBMITTED, receipt.data) if receipt.data is not None else receipt
        if row["state"] != "APPROVED":
            return ToolResult(Outcome.READING_CONFLICT if row["state"] == "CANCELED"
                              else Outcome.READING_CONFIRMATION_REQUIRED)
        day = parse_date(row["reading_date"])
        problem = reading_problem(connection, customer, row["meter_id"], session_date, day, row["value_kwh"])
        if problem is not None:
            connection.execute(
                "UPDATE reading_operations SET state = 'CANCELED' WHERE operation_id = ?", (operation_id,),
            )
            return ToolResult(Outcome.READING_EXPIRED if problem is Outcome.READING_EXPIRED else Outcome.READING_INVALID)
        connection.execute(
            """INSERT INTO readings (reading_id, meter_id, reading_date, value_kwh, operation_id)
               VALUES (?, ?, ?, ?, ?)""",
            (f"R-{operation_id}", row["meter_id"], row["reading_date"], row["value_kwh"], operation_id),
        )
        connection.execute(
            "UPDATE reading_operations SET state = 'COMMITTED' WHERE operation_id = ?", (operation_id,),
        )
        connection.execute(
            """INSERT INTO service_episodes
               (episode_id, customer_id, operation_id, kind, created_at, summary_code)
               VALUES (?, ?, ?, 'METER_READING', ?, 'READING_SUBMITTED')""",
            (f"E-{operation_id}", customer, operation_id, row["reading_date"]),
        )
    return ToolResult(Outcome.READING_SUBMITTED, ReadingReceipt(operation_id, row["meter_id"], day, row["value_kwh"]))


def get_reading_receipt(
    connection: sqlite3.Connection,
    customer_id: str,
    operation_id: str,
) -> ToolResult:
    """Look up submitted reading receipt by operation ID."""
    customer = normalize_code(customer_id)
    receipt_id = operation_id.strip().lower()
    if not re.fullmatch(r"[0-9a-f]{32}", receipt_id):
        return ToolResult(Outcome.READING_RECEIPT_NOT_FOUND)
    row = connection.execute(
        """SELECT o.operation_id, o.customer_id, o.meter_id, o.reading_date, o.value_kwh, o.state
           FROM reading_operations AS o JOIN readings AS r ON r.operation_id = o.operation_id
           AND r.meter_id = o.meter_id AND r.reading_date = o.reading_date AND r.value_kwh = o.value_kwh
           JOIN meters AS m ON m.meter_id = o.meter_id AND m.customer_id = o.customer_id
           WHERE o.operation_id = ?""", (receipt_id,),
    ).fetchone()
    if row is None or row["customer_id"] != customer:
        return ToolResult(Outcome.READING_RECEIPT_NOT_FOUND)
    if row["state"] != "COMMITTED":
        return ToolResult(Outcome.READING_RECEIPT_NOT_FOUND)
    return ToolResult(
        Outcome.READING_RECEIPT_FOUND,
        ReadingReceipt(
            row["operation_id"], row["meter_id"],
            parse_date(row["reading_date"]), row["value_kwh"],
        ),
    )


def cancel_reading(
    connection: sqlite3.Connection, operation_id: str, *, customer_id: str,
) -> bool:
    """Cancel approved or pending reading operation."""
    canceled = connection.execute(
        """UPDATE reading_operations SET state = 'CANCELED'
           WHERE operation_id = ? AND customer_id = ?
           AND state IN ('PENDING_APPROVAL', 'APPROVED')""",
        (operation_id, customer_id),
    ).rowcount == 1
    connection.commit()
    return canceled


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
