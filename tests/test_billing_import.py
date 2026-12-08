"""Regression checks for ODS ingestion and the SQLite schema upgrade."""

from datetime import date
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest
from xml.etree import ElementTree as ET
from zipfile import ZipFile

from service_mate.billing_import import BillingImportError, import_billing, NS
from service_mate.billing_schema import BILLS_SQL, LEDGER_FIELDS, WORKBOOK_COLUMNS
from service_mate.contracts import BillStatus
from service_mate.db import initialize_db, open_db, SCHEMA
from service_mate.tools import get_bill


PERIOD = "2026-11"
PREVIOUS = date(2026, 10, 20)
PRESENT = date(2026, 11, 20)
DUE = date(2026, 11, 25)

SOURCE_VALUES = {
    "source_serial": 1, "rr_no": "AEH10001", "account_id": "0012345678",
    "subdivision_code": "240019", "meter_reader_code": "24001981",
    "consumer_name_and_address": "Fictional Test Account", "tariff_code": "2LT1",
    "gjs_registration_date": "01-06-2023", "previous_reading_kwh": 100,
    "present_reading_kwh": 180, "consumption_kwh": 80, "arrears_paise": "100",
    "current_bill_paise": "477.1599999999999", "net_payable_paise": "577",
    "payment_status": "Overdue",
}


def _element(parent, ns, tag):
    return ET.SubElement(parent, f"{{{NS[ns]}}}{tag}")


def _set(cell, ns, key, value):
    cell.set(f"{{{NS[ns]}}}{key}", str(value))


def _workbook(path, *records):
    root = ET.Element(f"{{{NS['office']}}}document-content")
    body = _element(root, "office", "body")
    spreadsheet = _element(body, "office", "spreadsheet")
    sheet = _element(spreadsheet, "table", "table")
    _set(sheet, "table", "name", "Sheet1")
    headers = _element(sheet, "table", "table-row")
    for label, _, _ in WORKBOOK_COLUMNS:
        cell = _element(headers, "table", "table-cell")
        _element(cell, "text", "p").text = label
    for record in records:
        row = _element(sheet, "table", "table-row")
        for _, field, kind in WORKBOOK_COLUMNS:
            cell = _element(row, "table", "table-cell")
            value = record.get(field, 10)
            if kind in {"money", "integer", "decimal"}:
                _set(cell, "office", "value", value)
                if field == "net_payable_paise":
                    _set(cell, "table", "formula", "of:=1+1")  # Import the saved value.
            else:
                _element(cell, "text", "p").text = str(value)
    total = _element(sheet, "table", "table-row")
    _element(_element(total, "table", "table-cell"), "text", "p").text = "TOTAL"
    with ZipFile(path, "w") as archive:
        archive.writestr("content.xml", ET.tostring(root, encoding="utf-8"))


class BillingImportTests(unittest.TestCase):
    def setUp(self):
        runtime = Path(__file__).resolve().parents[1] / "runtime"
        runtime.mkdir(exist_ok=True)
        temporary = TemporaryDirectory(prefix="billing-test-", dir=runtime)
        self.directory = Path(temporary.name).resolve()
        self.assertEqual(self.directory.parent, runtime.resolve())
        self.addCleanup(temporary.cleanup)
        self.database = self.directory / "billing.sqlite"
        self.ods = self.directory / "billing.ods"

    def load(self, **changes):
        options = {"period": PERIOD, "due": DUE, "previous": PREVIOUS, "present": PRESENT}
        return import_billing(self.database, self.ods, **(options | changes))

    def test_import_preserves_the_ledger_and_supports_existing_tools(self):
        _workbook(self.ods, SOURCE_VALUES)
        self.assertEqual(self.load().rows, 1)
        self.assertTrue(self.load().already_loaded)
        with open_db(self.database) as connection:
            ledger = connection.execute("SELECT * FROM billing_ledger").fetchone()
            self.assertEqual(set(ledger.keys()), {"bill_id", "import_id", *LEDGER_FIELDS})
            self.assertEqual(ledger["account_id"], "0012345678")
            self.assertEqual(ledger["payment_status"], "Overdue")
            self.assertEqual(ledger["gjs_registration_date"], "2023-06-01")
            self.assertEqual(ledger["consumer_name_and_address"], "Fictional Test Account")
            self.assertEqual(ledger["current_bill_paise"], 47716)
            self.assertEqual(ledger["net_payable_paise"], 57700)
            readings = connection.execute(
                "SELECT meter_id, reading_date, value_kwh FROM readings ORDER BY reading_date"
            ).fetchall()
            self.assertEqual([tuple(row) for row in readings], [
                ("AEH10001", PREVIOUS.isoformat(), 100), ("AEH10001", PRESENT.isoformat(), 180),
            ])
            bill = get_bill(connection, "0012345678", PRESENT).data
            self.assertEqual(bill.status, BillStatus.OVERDUE)
            self.assertEqual(bill.amount_paise, 57700)
            self.assertEqual(bill.breakdown.arrears_paise, 10000)
            self.assertIsNone(get_bill(connection, "C002", PRESENT, bill_id=bill.bill_id).data)
            self.assertFalse(connection.execute("PRAGMA foreign_key_check").fetchall())

    def test_import_conflict_rolls_back_all_records(self):
        initialize_db(self.database)
        _workbook(self.ods, SOURCE_VALUES, SOURCE_VALUES | {"source_serial": 2})
        with self.assertRaisesRegex(BillingImportError, "constraint"):
            self.load()
        with open_db(self.database) as connection:
            self.assertEqual(connection.execute("SELECT count(*) FROM bills").fetchone()[0], 3)
            self.assertEqual(connection.execute("SELECT count(*) FROM billing_imports").fetchone()[0], 0)
            self.assertEqual(connection.execute("SELECT count(*) FROM billing_ledger").fetchone()[0], 0)

    def test_import_does_not_change_dates_for_an_existing_snapshot(self):
        _workbook(self.ods, SOURCE_VALUES)
        self.load()
        with self.assertRaisesRegex(BillingImportError, "already loaded with different dates"):
            self.load(due=date(2026, 11, 28))

    def test_legacy_database_migrates_without_losing_bills(self):
        connection = sqlite3.connect(self.database)
        with connection:
            for statement in SCHEMA:
                old = statement.replace(", 'PENDING', 'OVERDUE'", "") if statement == BILLS_SQL else statement
                connection.execute(old)
            connection.execute("INSERT INTO areas VALUES ('NORTH')")
            connection.execute("INSERT INTO customers VALUES ('C001', 'NORTH')")
            connection.execute("INSERT INTO bills VALUES ('B101','C001','2026-11',84250,'DUE','2026-11-25')")
            connection.execute("PRAGMA user_version = 1")
        connection.close()
        self.assertFalse(initialize_db(self.database))
        with open_db(self.database) as upgraded:
            self.assertEqual(upgraded.execute("PRAGMA user_version").fetchone()[0], 2)
            self.assertEqual(get_bill(upgraded, "C001", PRESENT).data.amount_paise, 84250)
            self.assertFalse(upgraded.execute("PRAGMA foreign_key_check").fetchall())


if __name__ == "__main__":
    unittest.main()
