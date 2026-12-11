"""Read billing source files and atomically import a dated snapshot."""

import csv
from dataclasses import dataclass
from datetime import date, datetime
from decimal import ROUND_HALF_UP, Decimal, DecimalException
from hashlib import sha256
from io import BytesIO, StringIO
from pathlib import Path
import sqlite3
from xml.etree import ElementTree as ET
from zipfile import BadZipFile, ZipFile

from .billing_schema import LEDGER_FIELDS, WORKBOOK_COLUMNS
from .contracts import BillStatus, normalize_code, parse_date, parse_period
from .db import SEED_FIELDS, load_seed, write_database


NS = {
    "office": "urn:oasis:names:tc:opendocument:xmlns:office:1.0",
    "table": "urn:oasis:names:tc:opendocument:xmlns:table:1.0",
    "text": "urn:oasis:names:tc:opendocument:xmlns:text:1.0",
}
OFFICE = "{" + NS["office"] + "}"
TABLE = "{" + NS["table"] + "}"
MAX_CONTENT_BYTES = 16 * 1024 * 1024
SERVICE_FIELDS = {table: SEED_FIELDS[table] for table in ("areas", "outages")}
SourceValue = str | int | float


class BillingImportError(ValueError):
    """Workbook data or import options are invalid."""


@dataclass(frozen=True)
class Workbook:
    digest: str
    sheet: str
    rows: tuple[dict[str, SourceValue], ...]


@dataclass(frozen=True)
class ImportResult:
    rows: int
    already_loaded: bool = False


def _displayed(cell: ET.Element) -> str:
    """Read the visible text from the paragraphs inside a spreadsheet cell."""
    return "\n".join("".join(paragraph.itertext()) for paragraph in cell.findall("text:p", NS)).strip()


def _cells(row: ET.Element) -> list[ET.Element]:
    """Expand repeated ODS cells up to the width of the billing columns."""
    width = len(WORKBOOK_COLUMNS)
    result: list[ET.Element] = []
    for cell in row:
        if cell.tag not in {TABLE + "table-cell", TABLE + "covered-table-cell"}:
            continue
        repeats = int(cell.get(TABLE + "number-columns-repeated", "1"))
        if repeats < 1:
            raise BillingImportError("Invalid repeated cell in the workbook.")
        result.extend([cell] * min(repeats, width - len(result)))
        if len(result) == width:
            break
    return result


def _cell_value(cell: ET.Element, kind: str) -> str:
    """Read a cell's text, date, or numeric value in the form expected by the importer."""
    if kind == "text":
        return _displayed(cell)
    if kind == "date":
        return cell.get(OFFICE + "date-value") or _displayed(cell)
    return cell.get(OFFICE + "value", "")


def _value(raw: str, kind: str) -> SourceValue:
    """Validate a source value and convert it to the type used in the billing ledger."""
    raw = raw.strip()
    if kind == "text":
        if not raw:
            raise ValueError("text is missing")
        return raw
    if kind == "date":
        if len(raw) == 10 and raw[4] == "-":
            return parse_date(raw).isoformat()
        return datetime.strptime(raw, "%d-%m-%Y").date().isoformat()

    amount = Decimal(raw)
    if not amount.is_finite() or abs(amount) > 10**12:
        raise ValueError("numeric value is out of range")
    if kind == "money":
        return int((amount * 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
    if kind == "decimal":
        if amount < 0:
            raise ValueError("expected a nonnegative quantity")
        return float(amount)
    if amount != amount.to_integral_value() or amount < 0:
        raise ValueError("expected a nonnegative integer")
    return int(amount)


def _record(values: list[str], position: int) -> dict[str, SourceValue]:
    """Convert one billing row into named fields and identify the column if validation fails."""
    if len(values) != len(WORKBOOK_COLUMNS):
        raise BillingImportError(f"Row {position} does not have all billing columns.")
    record = {}
    for raw, (label, field, kind) in zip(values, WORKBOOK_COLUMNS):
        try:
            record[field] = _value(raw, kind)
        except (ValueError, DecimalException) as error:
            raise BillingImportError(f"Invalid billing row {position}, column {label}.") from error
    return record


def read_workbook(path: Path) -> Workbook:
    """Find the billing ledger in an ODS workbook and return its validated rows and source hash."""
    source = path.read_bytes()
    try:
        with ZipFile(BytesIO(source)) as archive:
            member = archive.getinfo("content.xml")
            if member.file_size > MAX_CONTENT_BYTES:
                raise BillingImportError("Workbook exceeds the supported size.")
            root = ET.fromstring(archive.read(member))
    except (BadZipFile, KeyError, ET.ParseError) as error:
        raise BillingImportError("Could not read an ODS workbook.") from error

    headings = [label for label, _, _ in WORKBOOK_COLUMNS]
    for sheet in root.findall("./office:body/office:spreadsheet/table:table", NS):
        found_header = False
        records = []
        for position, row in enumerate(sheet.iter(TABLE + "table-row"), start=1):
            cells = _cells(row)
            if not found_header:
                found_header = [_displayed(cell) for cell in cells] == headings
                continue
            if any(_displayed(cell).upper() == "TOTAL" for cell in cells[:3]):
                break
            if not any(_displayed(cell) or cell.get(OFFICE + "value") is not None for cell in cells):
                continue
            if row.get(TABLE + "number-rows-repeated", "1") != "1":
                raise BillingImportError(f"Unexpected repeated billing row {position}.")
            records.append(_record(
                [_cell_value(cell, kind) for cell, (_, _, kind) in zip(cells, WORKBOOK_COLUMNS)],
                position,
            ))
        if found_header:
            if not records:
                raise BillingImportError("The billing sheet has no data rows.")
            return Workbook(sha256(source).hexdigest(), sheet.get(TABLE + "name", ""), tuple(records))
    raise BillingImportError("No sheet has the expected billing ledger headers.")


def _read_csv(path: Path) -> Workbook:
    """Read the UTF-8 CSV into the same row format as read_workbook."""
    source = path.read_bytes()
    if len(source) > MAX_CONTENT_BYTES:
        raise BillingImportError("Billing CSV exceeds the supported size.")
    try:
        rows = csv.reader(StringIO(source.decode("utf-8-sig"), newline=""), strict=True)
        if next(rows, None) != [label for label, _, _ in WORKBOOK_COLUMNS]:
            raise BillingImportError("CSV does not have the expected billing ledger headers.")
        records = tuple(_record(row, position) for position, row in enumerate(rows, start=2) if row)
    except (UnicodeDecodeError, csv.Error) as error:
        raise BillingImportError("Could not read a UTF-8 billing CSV.") from error
    if not records:
        raise BillingImportError("The billing CSV has no data rows.")
    return Workbook(sha256(source).hexdigest(), "CSV", records)


def _status(value: SourceValue) -> BillStatus:
    """Restrict imported payment statuses to the values used by the billing ledger."""
    status = BillStatus(str(value).upper())
    if status not in {BillStatus.PAID, BillStatus.PENDING, BillStatus.OVERDUE}:
        raise BillingImportError("Unexpected payment status in workbook.")
    return status


def _ensure_matching(
    conn: sqlite3.Connection, insert: str, fields: tuple, query: str, key: tuple, expected: tuple,
    kind: str,
) -> None:
    """Insert a record and reject any existing row whose values conflict with the import."""
    conn.execute(insert, fields)
    found = conn.execute(query, key).fetchone()
    if found is None or tuple(found) != expected:
        raise BillingImportError(f"An existing {kind} conflicts with the workbook.")


def _insert_reading(conn: sqlite3.Connection, meter: str, day: date, value: SourceValue) -> None:
    """Save a validated meter reading, allowing a repeat import when the value matches."""
    if type(value) is not int or not 0 <= value <= 999999:
        raise BillingImportError("Meter readings must be whole kWh from 0 to 999999.")
    iso = day.isoformat()
    _ensure_matching(
        conn, """INSERT INTO readings (reading_id, meter_id, reading_date, value_kwh)
                 VALUES (?, ?, ?, ?) ON CONFLICT(meter_id, reading_date) DO NOTHING""",
        (f"{meter}_{day:%Y%m%d}", meter, iso, value),
        "SELECT value_kwh FROM readings WHERE meter_id = ? AND reading_date = ?",
        (meter, iso), (value,), "reading",
    )


def _insert_service_data(conn: sqlite3.Connection, path: Path) -> None:
    """Load service areas and outages from the companion fixture."""
    data = load_seed(path, fields_by_table=SERVICE_FIELDS)
    conn.executemany(
        "INSERT INTO areas (area_id) VALUES (?) ON CONFLICT DO NOTHING", data["areas"],
    )
    for outage_id, *details in data["outages"]:
        _ensure_matching(
            conn, """INSERT INTO outages (outage_id, area_id, start_date, end_date, summary_code)
                     VALUES (?, ?, ?, ?, ?) ON CONFLICT(outage_id) DO NOTHING""",
            (outage_id, *details),
            "SELECT area_id, start_date, end_date, summary_code FROM outages WHERE outage_id = ?",
            (outage_id,), tuple(details), "outage",
        )


def _import_row(
    conn: sqlite3.Connection, record: dict[str, SourceValue], import_id: int,
    period: str, due: date, previous: date, present: date,
) -> None:
    """Map one source row to the account, meter, readings, bill, and ledger records."""
    customer = normalize_code(str(record["account_id"]))
    if not customer.isascii() or not customer.isdecimal():
        raise BillingImportError("Expected a numeric account ID in the billing workbook.")
    meter = normalize_code(str(record["rr_no"]))
    area = normalize_code(str(record["meter_reader_code"]))
    bill_id = f"B{period.replace('-', '')}{customer}"
    conn.execute("INSERT INTO areas (area_id) VALUES (?) ON CONFLICT DO NOTHING", (area,))
    _ensure_matching(
        conn, """INSERT INTO customers (customer_id, area_id) VALUES (?, ?)
                 ON CONFLICT(customer_id) DO NOTHING""",
        (customer, area), "SELECT area_id FROM customers WHERE customer_id = ?",
        (customer,), (area,), "customer area",
    )
    _ensure_matching(
        conn, """INSERT INTO meters (meter_id, customer_id) VALUES (?, ?)
                 ON CONFLICT(meter_id) DO NOTHING""",
        (meter, customer), "SELECT customer_id FROM meters WHERE meter_id = ?",
        (meter,), (customer,), "meter owner",
    )
    _insert_reading(conn, meter, previous, record["previous_reading_kwh"])
    _insert_reading(conn, meter, present, record["present_reading_kwh"])
    conn.execute(
        """INSERT INTO bills (bill_id, customer_id, period, amount_paise, status, due_date)
           VALUES (?, ?, ?, ?, ?, ?)""",
        (bill_id, customer, period, record["net_payable_paise"],
         _status(record["payment_status"]).value, due.isoformat()),
    )
    columns = ", ".join(("bill_id", "import_id", *LEDGER_FIELDS))
    placeholders = ", ".join("?" for _ in range(2 + len(LEDGER_FIELDS)))
    conn.execute(
        f"INSERT INTO billing_ledger ({columns}) VALUES ({placeholders})",
        (bill_id, import_id, *(record[field] for field in LEDGER_FIELDS)),
    )


def import_billing(
    database: Path, path: Path, *, period: str, due: date, previous: date, present: date,
    csv_input: bool = False, service_data: Path | None = None, reset: bool = False,
) -> ImportResult:
    """Import a dated billing snapshot as one database transaction."""
    period = parse_period(period)
    if previous >= present or present.strftime("%Y-%m") != period or due < present:
        raise BillingImportError(
            "Use a previous reading date before the present reading date, "
            "a present reading date inside the billing period, and a due date on or after it."
        )
    workbook = _read_csv(path) if csv_input else read_workbook(path)
    dates = (due.isoformat(), previous.isoformat(), present.isoformat())
    with write_database(database, reset=reset) as (conn, _):
        if service_data is not None:
            _insert_service_data(conn, service_data)
        prior = conn.execute(
            """SELECT due_date, previous_reading_date, present_reading_date, row_count
               FROM billing_imports WHERE source_sha256 = ? AND period = ?""",
            (workbook.digest, period),
        ).fetchone()
        if prior:
            if tuple(prior)[:3] != dates:
                raise BillingImportError("This workbook and period were already loaded with different dates.")
            return ImportResult(prior["row_count"], already_loaded=True)
        cursor = conn.execute(
            """INSERT INTO billing_imports (
                   source_filename, source_sha256, source_sheet, period,
                   due_date, previous_reading_date, present_reading_date, row_count
               ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (path.name, workbook.digest, workbook.sheet, period, *dates, len(workbook.rows)),
        )
        for record in workbook.rows:
            try:
                _import_row(conn, record, cursor.lastrowid, period, due, previous, present)
            except sqlite3.IntegrityError as error:
                raise BillingImportError(
                    f"Workbook record {record['source_serial']} conflicts with a database constraint. "
                    "No workbook records were committed."
                ) from error
    return ImportResult(len(workbook.rows))
