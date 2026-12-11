"""Regression checks for billing ingestion and the SQLite schema upgrade."""

from contextlib import closing, redirect_stdout
from datetime import date
from io import StringIO
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from xml.etree import ElementTree as ET
from zipfile import ZipFile

from service_mate.__main__ import main
from service_mate.billing_import import BillingImportError, import_billing, NS
from service_mate.billing_schema import BILLS_SQL, LEDGER_FIELDS, WORKBOOK_COLUMNS
from service_mate.contracts import BillStatus
from service_mate.db import initialize_db, open_db, SCHEMA, SCHEMA_VERSION
from service_mate.llm import ModelResult, OllamaInterpreter
from service_mate.tools import get_bill, get_outage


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

MEMORY_TABLES = ("conversation_turns", "customer_preferences", "pending_preferences")


def _element(parent, ns, tag):
    # Add a namespaced child to the ODS fixture XML.
    return ET.SubElement(parent, f"{{{NS[ns]}}}{tag}")


def _set(cell, ns, key, value):
    # Write a namespaced attribute on a fixture cell or element.
    cell.set(f"{{{NS[ns]}}}{key}", str(value))


def _workbook(path, *records):
    # Package the fixture rows into a minimal ODS billing workbook.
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
        # Make a temporary database path and workbook for the import tests.
        runtime = Path(__file__).resolve().parents[1] / "runtime"
        runtime.mkdir(exist_ok=True)
        temporary = TemporaryDirectory(prefix="billing-test-", dir=runtime)
        self.directory = Path(temporary.name).resolve()
        self.assertEqual(self.directory.parent, runtime.resolve())
        self.addCleanup(temporary.cleanup)
        self.database = self.directory / "billing.sqlite"
        self.ods = self.directory / "billing.ods"

    def load(self, **changes):
        # Import the fixture with its default dates and any per-test overrides.
        options = {"period": PERIOD, "due": DUE, "previous": PREVIOUS, "present": PRESENT}
        return import_billing(self.database, self.ods, **(options | changes))

    def test_csv_and_service_data_build_a_repeatable_working_database(self):
        # Import the CSV and service data twice and check that the database is ready for use without duplicate rows.
        data = Path(__file__).resolve().parents[1] / "data"
        arguments = [
            "import-billing", "--db", str(self.database),
            "--csv", str(data / "Sample_billing_data_45.csv"),
            "--service-data", str(data / "service_areas_outages.json"),
            "--period", PERIOD, "--due-date", DUE.isoformat(),
            "--previous-reading-date", PREVIOUS.isoformat(),
            "--present-reading-date", PRESENT.isoformat(),
        ]
        with redirect_stdout(StringIO()):
            self.assertEqual(main(arguments), 0)
            self.assertEqual(main(arguments), 0)
        with open_db(self.database) as connection:
            for table, count in (
                ("customers", 45), ("meters", 45), ("bills", 45),
                ("readings", 90), ("billing_ledger", 45), ("outages", 2),
            ):
                with self.subTest(table=table):
                    self.assertEqual(connection.execute(f"SELECT count(*) FROM {table}").fetchone()[0], count)
            self.assertIsNone(get_bill(connection, "C001", PRESENT).data)
            self.assertEqual(get_bill(connection, "2453076000", PRESENT).data.amount_paise, 57700)
            self.assertEqual(get_outage(connection, "North", PRESENT).data.outage_id, "O101")
            self.assertFalse(connection.execute("PRAGMA foreign_key_check").fetchall())

    def test_chat_upgrades_an_imported_v2_database_and_accepts_its_area_codes(self):
        # Check that opening chat upgrades an imported version 2 database and recognizes its fixture area codes.
        csv_path = Path(__file__).resolve().parents[1] / "data" / "Sample_billing_data_45.csv"
        import_billing(
            self.database, csv_path, csv_input=True,
            period=PERIOD, due=DUE, previous=PREVIOUS, present=PRESENT,
        )
        customer = "2453076000"
        with closing(sqlite3.connect(self.database)) as connection, connection:
            for table in MEMORY_TABLES:
                connection.execute(f"DROP TABLE {table}")
            connection.execute("PRAGMA user_version = 2")
            area = connection.execute(
                "SELECT area_id FROM customers WHERE customer_id = ?", (customer,),
            ).fetchone()[0]
        with open_db(self.database) as connection:
            self.assertEqual(get_bill(connection, customer, PRESENT).data.amount_paise, 57700)

        inputs = StringIO(
            '{"text":"Is there an outage?"}\n'
            f'{{"text":"Area {area}."}}\n'
            f'{{"text":"Set my preferred area to {area}"}}\n'
            '{"text":"yes"}\n'
            '{"text":"Submit reading 5500."}\n'
            '{"text":"yes"}\n'
            '{"text":"/exit"}\n'
        )
        output = StringIO()
        chat = [
            "chat", "--db", str(self.database), "--customer", customer,
            "--date", "2026-11-21", "--failure-rate", "0", "--io", "jsonl", "--log", str(self.directory / "chat.jsonl"),
        ]
        with (patch("service_mate.chat.OllamaInterpreter") as interpreter,
              patch("sys.stdin", inputs), redirect_stdout(output)):
            interpreter.return_value.prompt_hash = "billing-chat-test"
            interpreter.return_value.complete.return_value = ModelResult(
                '{"intents":[{"kind":"outage_lookup","args":{}}]}',
            )
            self.assertEqual(main(chat), 0)
        settings = interpreter.call_args.args[0]
        self.assertEqual(settings.prompt, "v5")
        self.assertIn('"reading_submit"', OllamaInterpreter(settings).system)
        self.assertEqual(interpreter.return_value.complete.call_count, 1)
        self.assertIn("OUTAGE_CLEAR", output.getvalue())
        self.assertIn("MEMORY_SAVED", output.getvalue())
        self.assertIn("READING_CONFIRMATION_REQUIRED", output.getvalue())
        self.assertIn("READING_SUBMITTED", output.getvalue())
        with open_db(self.database) as connection:
            self.assertEqual(connection.execute("PRAGMA user_version").fetchone()[0], SCHEMA_VERSION)
            self.assertEqual(connection.execute("SELECT COUNT(*) FROM billing_ledger").fetchone()[0], 45)
            self.assertEqual(connection.execute("SELECT COUNT(*) FROM readings").fetchone()[0], 91)
            self.assertEqual(connection.execute("SELECT COUNT(*) FROM conversation_turns").fetchone()[0], 6)
            self.assertEqual(connection.execute(
                "SELECT value FROM customer_preferences WHERE customer_id = ? AND key = 'preferred_area'",
                (customer,),
            ).fetchone()[0], area)
            self.assertFalse(connection.execute("PRAGMA foreign_key_check").fetchall())

    def test_import_preserves_the_ledger_and_supports_existing_tools(self):
        # Check that the imported source values remain available alongside the existing bill and outage tools.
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
        # Check that an import constraint failure rolls back the whole snapshot.
        initialize_db(self.database)
        _workbook(self.ods, SOURCE_VALUES, SOURCE_VALUES | {"source_serial": 2})
        for reset in (False, True):
            with self.subTest(reset=reset):
                with self.assertRaisesRegex(BillingImportError, "constraint"):
                    self.load(reset=reset)
                with open_db(self.database) as connection:
                    self.assertEqual(connection.execute("SELECT count(*) FROM bills").fetchone()[0], 3)
                    self.assertEqual(connection.execute("SELECT count(*) FROM billing_imports").fetchone()[0], 0)
                    self.assertEqual(connection.execute("SELECT count(*) FROM billing_ledger").fetchone()[0], 0)

    def test_reset_clears_runtime_data_and_reloads_the_snapshot(self):
        # Verify that a reset clears runtime records and restores the original imported billing data.
        _workbook(self.ods, SOURCE_VALUES)
        self.load()
        with closing(sqlite3.connect(self.database)) as connection, connection:
            connection.execute(
                "INSERT INTO readings VALUES ('TEST', 'AEH10001', '2026-11-21', 181, NULL)"
            )
            connection.execute(
                "INSERT INTO tool_circuits VALUES ('get_bill', 'CLOSED', 0, NULL, '2026-11-21')"
            )
            connection.execute(
                "INSERT INTO customer_preferences VALUES ('0012345678', 'reply_style', 'BRIEF', 1, '2026-11-21')"
            )
        self.assertFalse(self.load(reset=True).already_loaded)
        with open_db(self.database) as connection:
            self.assertEqual(connection.execute("SELECT count(*) FROM readings").fetchone()[0], 2)
            self.assertEqual(connection.execute("SELECT count(*) FROM tool_circuits").fetchone()[0], 0)
            self.assertEqual(connection.execute("SELECT count(*) FROM customer_preferences").fetchone()[0], 0)
            self.assertEqual(connection.execute("SELECT count(*) FROM billing_imports").fetchone()[0], 1)
            self.assertEqual(get_bill(connection, "0012345678", PRESENT).data.amount_paise, 57700)

    def test_import_does_not_change_dates_for_an_existing_snapshot(self):
        # Reject an attempt to load the same snapshot using different dates.
        _workbook(self.ods, SOURCE_VALUES)
        self.load()
        with self.assertRaisesRegex(BillingImportError, "already loaded with different dates"):
            self.load(due=date(2026, 11, 28))

    def test_legacy_database_migrates_without_losing_bills(self):
        # Upgrade a legacy database and check that its original bills and foreign keys survive.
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
            self.assertEqual(upgraded.execute("PRAGMA user_version").fetchone()[0], SCHEMA_VERSION)
            self.assertEqual(get_bill(upgraded, "C001", PRESENT).data.amount_paise, 84250)
            self.assertFalse(upgraded.execute("PRAGMA foreign_key_check").fetchall())


if __name__ == "__main__":
    unittest.main()
