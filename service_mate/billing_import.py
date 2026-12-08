"""Read the billing workbook and atomically import a dated snapshot."""

from dataclasses import dataclass
from datetime import date, datetime
from decimal import ROUND_HALF_UP, Decimal, DecimalException
from hashlib import sha256
from io import BytesIO
from pathlib import Path
import sqlite3
from xml.etree import ElementTree as ET
from zipfile import BadZipFile, ZipFile

from .billing_schema import LEDGER_FIELDS, WORKBOOK_COLUMNS
from .contracts import BillStatus, normalize_code, parse_date, parse_period
from .db import write_database


NS = {
    "office": "urn:oasis:names:tc:opendocument:xmlns:office:1.0",
    "table": "urn:oasis:names:tc:opendocument:xmlns:table:1.0",
    "text": "urn:oasis:names:tc:opendocument:xmlns:text:1.0",
}
OFFICE = "{" + NS["office"] + "}"
TABLE = "{" + NS["table"] + "}"
MAX_CONTENT_BYTES = 16 * 1024 * 1024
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
    return "\n".join("".join(paragraph.itertext()) for paragraph in cell.findall("text:p", NS)).strip()


def _cells(row: ET.Element) -> list[ET.Element]:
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


def _value(cell: ET.Element, kind: str) -> SourceValue:
    if kind == "text":
        result = _displayed(cell)
        if not result:
            raise ValueError("text is missing")
        return result
    if kind == "date":
        iso = cell.get(OFFICE + "date-value")
        if iso:
            return parse_date(iso).isoformat()
        return datetime.strptime(_displayed(cell), "%d-%m-%Y").date().isoformat()

    raw = cell.get(OFFICE + "value")
    if raw is None:
        raise ValueError("numeric cell has no saved value")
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


def _record(cells: list[ET.Element], position: int) -> dict[str, SourceValue]:
    if len(cells) != len(WORKBOOK_COLUMNS):
        raise BillingImportError(f"Row {position} does not have all billing columns.")
    record = {}
    for cell, (label, field, kind) in zip(cells, WORKBOOK_COLUMNS):
        try:
            record[field] = _value(cell, kind)
        except (ValueError, DecimalException) as error:
            raise BillingImportError(f"Invalid workbook row {position}, column {label}.") from error
    return record


def read_workbook(path: Path) -> Workbook:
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
            records.append(_record(cells, position))
        if found_header:
            if not records:
                raise BillingImportError("The billing sheet has no data rows.")
            return Workbook(sha256(source).hexdigest(), sheet.get(TABLE + "name", ""), tuple(records))
    raise BillingImportError("No sheet has the expected billing ledger headers.")


def _status(value: SourceValue) -> BillStatus:
    status = BillStatus(str(value).upper())
    if status not in {BillStatus.PAID, BillStatus.PENDING, BillStatus.OVERDUE}:
        raise BillingImportError("Unexpected payment status in workbook.")
    return status


def _ensure_matching(
    conn: sqlite3.Connection, insert: str, fields: tuple, query: str, key: tuple, expected: tuple,
    kind: str,
) -> None:
    conn.execute(insert, fields)
    found = conn.execute(query, key).fetchone()
    if found is None or tuple(found) != expected:
        raise BillingImportError(f"An existing {kind} conflicts with the workbook.")


def _insert_reading(conn: sqlite3.Connection, meter: str, day: date, value: SourceValue) -> None:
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


def _import_row(
    conn: sqlite3.Connection, record: dict[str, SourceValue], import_id: int,
    period: str, due: date, previous: date, present: date,
) -> None:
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
) -> ImportResult:
    period = parse_period(period)
    if previous >= present or present.strftime("%Y-%m") != period or due < present:
        raise BillingImportError(
            "Use a previous reading date before the present reading date, "
            "a present reading date inside the billing period, and a due date on or after it."
        )
    workbook = read_workbook(path)
    dates = (due.isoformat(), previous.isoformat(), present.isoformat())
    with write_database(database) as (conn, _):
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
