from concurrent.futures import ThreadPoolExecutor
from datetime import date
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Barrier
import unittest

from service_mate.agent import Agent
from service_mate.audit import AuditLog
from service_mate.db import initialize_db, open_db, write_database
from service_mate.llm import ModelResult
from ui.backend import CustomerSession


DAY = date(2026, 11, 20)
RUNTIME = Path(__file__).resolve().parent.parent / "runtime"


class BillInterpreter:
    def complete(self, text, *, repair_code, timeout):
        return ModelResult('{"intents":[{"kind":"bill_lookup","args":{"bill_id":"B101"}}]}')


class Task3ReadingTests(unittest.TestCase):
    def setUp(self):
        RUNTIME.mkdir(exist_ok=True)
        folder = TemporaryDirectory(dir=RUNTIME)
        self.addCleanup(folder.cleanup)
        self.database = Path(folder.name) / "task3.sqlite"
        initialize_db(self.database)

    def agent(self, connection, day=DAY, stream=None):
        return Agent(connection, "C001", day, BillInterpreter(), AuditLog(stream or StringIO(), "task3"))

    def test_cancel_then_prepare_corrected_reading(self):
        with write_database(self.database) as (connection, _):
            agent = self.agent(connection)
            self.assertEqual(agent.turn("Submit reading 1235.").outcomes, ("READING_CONFIRMATION_REQUIRED",))
            original = agent.pending_reading_operation
            self.assertEqual(agent.turn("no").outcomes, ("READING_CANCELED",))
            self.assertEqual(agent.turn("Submit reading 1240.").outcomes, ("READING_CONFIRMATION_REQUIRED",))
            self.assertNotEqual(agent.pending_reading_operation, original)
            self.assertEqual(agent.turn("yes").outcomes, ("READING_SUBMITTED",))
            self.assertEqual(connection.execute("SELECT value_kwh FROM readings WHERE operation_id IS NOT NULL").fetchone()[0], 1240)

    def test_new_session_expires_old_approval_and_runs_the_lookup(self):
        stream = StringIO()
        with write_database(self.database) as (connection, _):
            agent = self.agent(connection)
            self.assertEqual(agent.turn("Submit reading 1235.").outcomes, ("READING_CONFIRMATION_REQUIRED",))
        with write_database(self.database) as (connection, _):
            agent = self.agent(connection, date(2026, 11, 29), stream)
            reply = agent.turn("Show bill B101.")
            self.assertEqual(reply.outcomes, ("READING_EXPIRED", "BILL_FOUND"))
            self.assertIn("earlier unconfirmed reading expired", reply.text)
            self.assertIn("nothing was saved", reply.text)
            self.assertNotIn("READING_SUBMITTED", agent.turn("yes").outcomes)
            self.assertEqual(connection.execute("SELECT state FROM reading_operations").fetchone()[0], "CANCELED")
            self.assertEqual(connection.execute("SELECT COUNT(*) FROM service_episodes").fetchone()[0], 0)
        events = [json.loads(line) for line in stream.getvalue().splitlines()]
        self.assertTrue(any(row["event"] == "decision" and row["code"] == "READING_EXPIRED" for row in events))

    def test_ui_reports_expiry_when_an_old_approval_is_used(self):
        logs = self.database.parent / "audit"
        old_session = CustomerSession(self.database, logs, "C001", DAY, failure_rate=0.0)
        old_session.turn("Submit reading 1235.")
        approval = old_session.account_view().approval_target
        self.assertIsNotNone(approval)
        new_session = CustomerSession(self.database, logs, "C001", date(2026, 11, 29), failure_rate=0.0)
        self.assertIsNone(new_session.account_view().approval_target)
        reply = new_session.turn("yes", approval=approval)
        self.assertEqual(reply.outcomes[0], "READING_EXPIRED")
        self.assertIn("nothing was saved", reply.text)

    def test_pending_reply_restates_the_exact_values(self):
        with write_database(self.database) as (connection, _):
            agent = self.agent(connection)
            agent.turn("Submit reading 1235.")
            reply = agent.turn("yes, but use 1240")
            self.assertEqual(reply.outcomes, ("READING_CONFIRMATION_REQUIRED",))
            for detail in ("1235", "M001", "2026-11-20", "Reply yes to submit or no to discard."):
                self.assertIn(detail, reply.text)
            self.assertEqual(agent.turn("no").outcomes, ("READING_CANCELED",))

    def test_two_agents_confirm_one_operation(self):
        with write_database(self.database) as (connection, _):
            self.agent(connection).turn("Submit reading 1235.")
        barrier = Barrier(2)

        def confirm():
            with write_database(self.database) as (connection, _):
                connection.commit()
                agent = self.agent(connection)
                barrier.wait(timeout=5)
                return agent.turn("yes").outcomes

        with ThreadPoolExecutor(max_workers=2) as pool:
            first, second = pool.submit(confirm), pool.submit(confirm)
            for result in (first.result(), second.result()):
                self.assertIn(result, (("READING_SUBMITTED",), ("READING_RECEIPT_FOUND",)))
        with open_db(self.database) as connection:
            self.assertEqual(connection.execute("SELECT COUNT(*) FROM readings WHERE operation_id IS NOT NULL").fetchone()[0], 1)
            self.assertEqual(connection.execute("SELECT COUNT(*) FROM service_episodes").fetchone()[0], 1)


if __name__ == "__main__":
    unittest.main()
