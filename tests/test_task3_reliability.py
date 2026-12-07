"""Task 3 reliability, receipt and restart tests."""

from datetime import date, timedelta
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

from service_mate.db import initialize_db, write_database
from service_mate.reliability import (
    CIRCUIT_RESET_SECONDS,
    CircuitOpenError,
    ReliabilityController,
)
from service_mate.tools import get_reading_receipt, prepare_reading, submit_reading


DAY = date(2026, 11, 20)


class Task3ReliabilityTests(unittest.TestCase):
    def setUp(self):
        root = Path(__file__).resolve().parents[1] / "runtime"
        root.mkdir(exist_ok=True)
        temporary = tempfile.TemporaryDirectory(prefix="task3-test-", dir=root)
        self.folder = Path(temporary.name)
        self.addCleanup(temporary.cleanup)
        self.db = self.folder / "test.sqlite"
        initialize_db(self.db)
        context = write_database(self.db)
        self.connection, _ = context.__enter__()
        self.addCleanup(context.__exit__, None, None, None)
        self.connection.row_factory = sqlite3.Row

    def test_reading_confirmation_can_resume_after_new_agent_instance(self):
        pending = prepare_reading(
            self.connection, "C001", "M001", DAY, 1235, DAY,
        )
        self.assertEqual(pending.code.value, "READING_CONFIRMATION_REQUIRED")

        with sqlite3.connect(self.db) as reopened:
            reopened.row_factory = sqlite3.Row
            row = reopened.execute(
                "SELECT operation_id, state FROM reading_operations"
            ).fetchone()
            self.assertEqual(row["state"], "PENDING_APPROVAL")
            operation_id = row["operation_id"]

        result = submit_reading(self.connection, "C001", operation_id)
        self.assertEqual(result.code.value, "READING_SUBMITTED")
        self.assertEqual(
            self.connection.execute("SELECT COUNT(*) FROM readings").fetchone()[0],
            4,
        )

    def test_receipt_is_visible_only_to_owner(self):
        pending = prepare_reading(
            self.connection, "C001", "M001", DAY, 1235, DAY,
        )
        submitted = submit_reading(
            self.connection, "C001", pending.data.operation_id,
        )
        receipt = submitted.data

        owned = get_reading_receipt(
            self.connection, "C001", receipt.operation_id,
        )
        foreign = get_reading_receipt(
            self.connection, "C002", receipt.operation_id,
        )

        self.assertEqual(owned.code.value, "READING_RECEIPT_FOUND")
        self.assertEqual(foreign.code.value, "READING_RECEIPT_NOT_FOUND")
        self.assertEqual(owned.data.value_kwh, 1235)

    def test_circuit_opens_after_three_failures_and_blocks_until_probe(self):
        controller = ReliabilityController(self.connection)

        def fail():
            raise sqlite3.OperationalError("planned failure")

        with patch("service_mate.reliability.time.sleep"):
            with self.assertRaises(RuntimeError):
                controller.call("get_outage", fail)

            with self.assertRaises(RuntimeError):
                controller.call("get_outage", fail)

            with self.assertRaises(RuntimeError):
                controller.call("get_outage", fail)

        row = self.connection.execute(
            "SELECT state, consecutive_failures FROM tool_circuits WHERE tool_name = 'get_outage'"
        ).fetchone()
        self.assertEqual(row["state"], "OPEN")
        self.assertEqual(row["consecutive_failures"], 3)

        with self.assertRaises(CircuitOpenError):
            controller.call("get_outage", lambda: "must not execute")

    def test_successful_retry_resets_circuit(self):
        controller = ReliabilityController(self.connection)
        attempts = {"count": 0}

        def succeeds_on_second_attempt():
            attempts["count"] += 1
            if attempts["count"] == 1:
                raise sqlite3.OperationalError("first failure")
            return "success"

        with patch("service_mate.reliability.time.sleep"):
            result = controller.call("get_bill", succeeds_on_second_attempt)

        self.assertEqual(result.value, "success")
        self.assertEqual(result.attempts, 2)
        row = self.connection.execute(
            "SELECT state, consecutive_failures FROM tool_circuits WHERE tool_name = 'get_bill'"
        ).fetchone()
        self.assertEqual(row["state"], "CLOSED")
        self.assertEqual(row["consecutive_failures"], 0)

    def test_probe_after_31_seconds_can_close_circuit(self):
        controller = ReliabilityController(self.connection)

        def fail():
            raise sqlite3.OperationalError("planned failure")

        with patch("service_mate.reliability.time.sleep"):
            for _ in range(3):
                with self.assertRaises(RuntimeError):
                    controller.call("get_outage", fail)

        opened = self.connection.execute(
            "SELECT opened_at FROM tool_circuits WHERE tool_name = 'get_outage'"
        ).fetchone()["opened_at"]
        old_opened = (controller._utcnow() - timedelta(seconds=CIRCUIT_RESET_SECONDS + 1)).isoformat()
        self.connection.execute(
            "UPDATE tool_circuits SET opened_at = ? WHERE tool_name = 'get_outage'",
            (old_opened,),
        )
        self.connection.commit()

        result = controller.call("get_outage", lambda: "probe succeeded")
        self.assertEqual(result.value, "probe succeeded")
        row = self.connection.execute(
            "SELECT state, consecutive_failures FROM tool_circuits WHERE tool_name = 'get_outage'"
        ).fetchone()
        self.assertEqual(row["state"], "CLOSED")
        self.assertEqual(row["consecutive_failures"], 0)


if __name__ == "__main__":
    unittest.main()
