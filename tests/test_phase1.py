"""Deterministic tests for the Phase 1 seed, tools, and CLI."""

from contextlib import redirect_stderr, redirect_stdout
from datetime import date
from io import StringIO
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest

from service_mate.__main__ import main
from service_mate.contracts import BillStatus, Outcome
from service_mate.db import DEFAULT_SEED, DatabaseError, SeedError, initialize_db, open_db
from service_mate.tools import get_bill, get_outage


TEST_ROOT = Path(__file__).resolve().parents[1] / "runtime"
DEMO_DATE = date(2026, 11, 20)


class DatabaseCase(unittest.TestCase):
    def setUp(self):
        # Allocate an isolated database path under the test runtime directory.
        TEST_ROOT.mkdir(exist_ok=True)
        temporary = TemporaryDirectory(prefix="phase1-test-", dir=TEST_ROOT)
        self.folder = Path(temporary.name).resolve()
        self.assertEqual(self.folder.parent, TEST_ROOT.resolve())
        self.addCleanup(temporary.cleanup)
        self.db = self.folder / "test.sqlite"

    def modified_seed(self, change):
        # Write a modified seed fixture so validation can be exercised on specific bad input.
        records = json.loads(DEFAULT_SEED.read_text(encoding="utf-8"))
        change(records)
        path = self.folder / "alternate.json"
        path.write_text(json.dumps(records), encoding="utf-8")
        return path


class SeedTests(DatabaseCase):
    def test_seed_has_expected_records_and_foreign_keys(self):
        # Check that seeding creates the expected rows and preserves their foreign-key relationships.
        self.assertTrue(initialize_db(self.db))
        with open_db(self.db) as conn:
            for table, count in [
                ("areas", 4), ("customers", 3), ("meters", 3), ("bills", 3),
                ("outages", 2), ("readings", 3),
            ]:
                with self.subTest(table=table):
                    self.assertEqual(conn.execute(f"SELECT count(*) FROM {table}").fetchone()[0], count)
            self.assertEqual(conn.execute("PRAGMA foreign_key_check").fetchall(), [])
            reading = conn.execute(
                "SELECT reading_date, value_kwh, operation_id FROM readings WHERE meter_id = ?",
                ("M001",),
            ).fetchone()
            self.assertEqual(tuple(reading), ("2026-11-15", 1200, None))

    def test_repeated_init_preserves_changes(self):
        # Check that reinitializing an existing database preserves a subsequent bill change.
        self.assertTrue(initialize_db(self.db))
        with sqlite3.connect(self.db) as write_conn:
            write_conn.execute("UPDATE bills SET status = 'PAID' WHERE bill_id = 'B101'")
        write_conn.close()
        self.assertFalse(initialize_db(self.db))
        with open_db(self.db) as conn:
            self.assertEqual(get_bill(conn, "C001", DEMO_DATE).data.status, BillStatus.PAID)

    def test_failed_foreign_key_in_seed_rolls_back_schema_and_rows(self):
        # Check that a failed foreign-key insert leaves neither partial rows nor a partial schema.
        seed = self.modified_seed(lambda data: data["meters"][0].update(customer_id="UNKNOWN"))
        with self.assertRaisesRegex(SeedError, "meters"):
            initialize_db(self.db, seed)
        with sqlite3.connect(self.db) as conn:
            self.assertEqual(conn.execute("PRAGMA user_version").fetchone()[0], 0)
            self.assertEqual(conn.execute("SELECT name FROM sqlite_master").fetchall(), [])
        conn.close()
        self.assertTrue(initialize_db(self.db))

    def test_seed_rejects_bad_dates_amount_types_and_extra_columns(self):
        # Exercise seed validation with invalid dates, incorrectly typed amounts, and unexpected fields.
        changes = [
            lambda data: data["bills"][0].update(due_date="2026-02-30"),
            lambda data: data["bills"][0].update(amount_paise=True),
            lambda data: data["customers"][0].update(address="ignored"),
        ]
        for change in changes:
            with self.subTest(change=change):
                with self.assertRaises(SeedError):
                    initialize_db(self.db, self.modified_seed(change))

    def test_lookup_connection_cannot_write(self):
        # Verify that a connection opened for lookups rejects write statements.
        initialize_db(self.db)
        with open_db(self.db) as conn:
            with self.assertRaises(sqlite3.OperationalError):
                conn.execute("DELETE FROM bills")


class ToolTests(DatabaseCase):
    def setUp(self):
        # Seed the database used by each service tool test.
        super().setUp()
        initialize_db(self.db)

    def test_latest_bill_and_exact_amount(self):
        # Check that the latest bill includes the correct amount and due date.
        with open_db(self.db) as conn:
            bill = get_bill(conn, " c001 ", DEMO_DATE)
        self.assertEqual(bill.code, Outcome.BILL_FOUND)
        self.assertEqual(bill.data.bill_id, "B101")
        self.assertEqual(bill.data.amount_paise, 84250)
        self.assertEqual(bill.data.due_date, date(2026, 11, 25))

    def test_specific_bill_period(self):
        # Check that a period filter selects the earlier paid bill.
        with open_db(self.db) as conn:
            bill = get_bill(conn, "C001", DEMO_DATE, period="2026-10")
        self.assertEqual(bill.data.bill_id, "B102")
        self.assertEqual(bill.data.status, BillStatus.PAID)

    def test_foreign_missing_and_future_bill_are_indistinguishable(self):
        # Verify that unavailable bills give the same result whether they belong to another account, are missing, or are dated later.
        with open_db(self.db) as conn:
            foreign = get_bill(conn, "C001", DEMO_DATE, bill_id="B201")
            missing = get_bill(conn, "C001", DEMO_DATE, bill_id="B999")
            empty_account = get_bill(conn, "C003", DEMO_DATE)
            future = get_bill(conn, "C001", date(2026, 10, 25), bill_id="B101")
            self.assertEqual(get_bill(conn, "C002", DEMO_DATE, bill_id="B201").data.bill_id, "B201")
        self.assertEqual(foreign.code, Outcome.BILL_NOT_FOUND)
        self.assertEqual(foreign, missing)
        self.assertEqual(foreign, empty_account)
        self.assertEqual(foreign, future)

    def test_invalid_bill_query(self):
        # Check that malformed or conflicting lookup arguments fail validation.
        with open_db(self.db) as conn:
            with self.assertRaises(ValueError):
                get_bill(conn, "C001", DEMO_DATE, period="2026-13")
            with self.assertRaises(ValueError):
                get_bill(conn, "C001", DEMO_DATE, bill_id="B101", period="2026-11")

    def test_outage_active_clear_and_unknown(self):
        # Check the three outage outcomes for affected, clear, and unrecognized areas.
        with open_db(self.db) as conn:
            active = get_outage(conn, " north  ", DEMO_DATE)
            self.assertEqual(active.code, Outcome.OUTAGE_ACTIVE)
            self.assertEqual(active.data.outage_id, "O101")
            for area in ("EAST", "WEST", "SOUTH"):
                with self.subTest(area=area):
                    self.assertEqual(get_outage(conn, area, DEMO_DATE).code, Outcome.OUTAGE_CLEAR)
            self.assertEqual(get_outage(conn, "Mars", DEMO_DATE).code, Outcome.AREA_UNKNOWN)

    def test_outage_includes_start_date_and_excludes_end_date(self):
        # Verify that the first day of an outage is active and the end date is excluded.
        with open_db(self.db) as conn:
            self.assertEqual(get_outage(conn, "NORTH", date(2026, 11, 17)).code, Outcome.OUTAGE_CLEAR)
            self.assertEqual(get_outage(conn, "NORTH", date(2026, 11, 18)).code, Outcome.OUTAGE_ACTIVE)
            self.assertEqual(get_outage(conn, "NORTH", date(2026, 11, 24)).code, Outcome.OUTAGE_CLEAR)

    def test_overlapping_outages_use_latest_start(self):
        # Verify that two active outages in the same area resolve to the one that started later.
        with sqlite3.connect(self.db) as conn:
            conn.execute(
                "INSERT INTO outages VALUES (?, ?, ?, ?, ?)",
                ("O102", "NORTH", "2026-11-19", "2026-11-23", "ADDITIONAL_INCIDENT"),
            )
        conn.close()
        with open_db(self.db) as conn:
            self.assertEqual(get_outage(conn, "NORTH", DEMO_DATE).data.outage_id, "O102")


class CliTests(DatabaseCase):
    def call(self, command, *options):
        # Invoke the CLI against the test database and capture its exit status and output streams.
        with redirect_stdout(StringIO()) as out, redirect_stderr(StringIO()) as err:
            status = main([command, "--db", str(self.db), *options])
        return status, out.getvalue(), err.getvalue()

    def test_setup_and_bill_cli(self):
        # Seed through the CLI and check the amount displayed by a bill lookup.
        self.assertEqual(self.call("init"), (0, "Database seeded.\n", ""))
        status, output, error = self.call("bill", "--customer", "C001", "--date", "2026-11-20")
        self.assertEqual((status, error), (0, ""))
        self.assertIn("B101", output)
        self.assertIn("INR 842.50", output)

    def test_outage_cli_exposes_structured_result(self):
        # Check that the terminal can return a machine-readable outage result.
        self.assertEqual(self.call("init")[0], 0)
        status, output, error = self.call(
            "outage", "--area", "East", "--date", "2026-11-20", "--json",
        )
        self.assertEqual((status, error), (0, ""))
        self.assertEqual(json.loads(output), {"code": "OUTAGE_CLEAR", "data": None, "retryable": False})

    def test_invalid_date_cli(self):
        # Check that an invalid calendar date produces a CLI error without a result.
        status, output, error = self.call("outage", "--area", "North", "--date", "2026-11-31")
        self.assertEqual((status, output), (1, ""))
        self.assertIn("valid calendar date", error)


if __name__ == "__main__":
    unittest.main()
