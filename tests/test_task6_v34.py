from datetime import date, datetime, timedelta, timezone
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from experiments.run_v34_reliability import seeded_draw_check
from service_mate.agent import Agent
from service_mate.audit import AuditLog
from service_mate.chat import OfflineInterpreter
from service_mate.db import initialize_db, write_database
from service_mate.intents import Intent, IntentKind
from service_mate.reliability import CircuitOpenError, FailureSimulator, ReliabilityController
from service_mate.tools import prepare_reading


DAY = date(2026, 11, 20)
RUNTIME = Path(__file__).resolve().parent.parent / "runtime"


class V34EdgeTests(unittest.TestCase):
    def setUp(self):
        # Seed the test database and create an audit stream for the reliability edge cases.
        RUNTIME.mkdir(exist_ok=True)
        scratch = TemporaryDirectory(dir=RUNTIME)
        self.addCleanup(scratch.cleanup)
        self.database = Path(scratch.name) / "backend.sqlite"
        initialize_db(self.database)
        self.sleep = patch("service_mate.reliability.time.sleep")
        self.sleep.start()
        self.addCleanup(self.sleep.stop)

    def agent(self, conn, scripts=(), rate=0, customer="C001"):
        # Build a test agent with the requested failure script and return its audit stream.
        stream = StringIO()
        model = Agent(conn, customer, DAY, OfflineInterpreter(), AuditLog(stream, "v34-test"),
                      direct_bills=True, failures=FailureSimulator(rate, scripts=scripts))
        return model, stream

    def test_open_circuit_reports_countdown_and_zero_physical_attempts(self):
        # Verify that an open circuit tells the customer when to retry and records zero backend attempts.
        with write_database(self.database) as (conn, _):
            agent, stream = self.agent(conn, ("get_bill=fail,fail,fail",))
            now = datetime(2026, 11, 20, tzinfo=timezone.utc)
            with patch.object(agent.reliability, "_utcnow", return_value=now) as clock:
                agent.turn("Show my bill.")
                clock.return_value = now + timedelta(seconds=20, milliseconds=5)
                reply = agent.turn("Show my bill.")
            self.assertEqual(reply.outcomes, ("CIRCUIT_OPEN",))
            self.assertIn("Nothing was changed. Please try again in about 11 seconds.", reply.text)
            ends = [row for row in map(json.loads, stream.getvalue().splitlines()) if row["event"] == "tool_end"]
            self.assertEqual(ends[-1]["attempts"], 0)

    def test_lookup_exhausted_does_not_guess(self):
        # Check that an exhausted outage lookup reports the attempts without inventing the result.
        with write_database(self.database) as (conn, _):
            agent, _ = self.agent(conn, ("get_outage=fail,fail,fail",))
            reply = agent.turn("Check North for an outage.", plan=(Intent(IntentKind.OUTAGE, area="NORTH"),))
            self.assertEqual(reply.text, "I couldn't reach the outage service after 3 attempts. I have not guessed the result.")

    def test_submit_exhausted_is_confirmed_absent_then_reconciles_or_resumes(self):
        # Check that a missing receipt confirms the failed write and a later continuation can save the reading.
        with write_database(self.database) as (conn, _):
            agent, stream = self.agent(conn, ("submit_reading=fail,fail,fail,ok",))
            agent.turn("Submit reading 1235.")
            operation_id = agent.pending_reading_operation
            now = datetime(2026, 11, 20, tzinfo=timezone.utc)
            with patch.object(agent.reliability, "_utcnow", return_value=now) as clock:
                reply = agent.turn("yes")
                self.assertIn("Your reading was not saved", reply.text)
                self.assertIn("reply 'continue'", reply.text)
                self.assertEqual(conn.execute("SELECT state FROM reading_operations WHERE operation_id = ?",
                                              (operation_id,)).fetchone()[0], "APPROVED")
                self.assertEqual(agent.turn("continue").outcomes, ("CIRCUIT_OPEN",))
                clock.return_value += timedelta(seconds=31)
                self.assertEqual(agent.turn("continue").outcomes, ("READING_SUBMITTED",))
            events = [row for row in map(json.loads, stream.getvalue().splitlines())
                      if row["event"] == "reading_reconciliation"]
            self.assertEqual([row["code"] for row in events], ["READING_RECEIPT_NOT_FOUND"])

    def test_only_failed_receipt_check_produces_uncertain_submit_message(self):
        # Verify that a failed receipt lookup leaves the submission status uncertain.
        with write_database(self.database) as (conn, _):
            agent, _ = self.agent(conn, ("submit_reading=fail,fail,fail",))
            agent.turn("Submit reading 1235.")
            with patch("service_mate.agent.get_reading_receipt", side_effect=OSError):
                reply = agent.turn("yes")
            self.assertIn("couldn't confirm", reply.text)
            self.assertIn("receipt check failed", reply.text)

    def test_failed_cancel_revokes_previous_approval(self):
        # Check that a failed cancellation still invalidates the previous approval.
        with write_database(self.database) as (conn, _):
            agent, _ = self.agent(conn, ("submit_reading=fail,fail,fail", "cancel_reading=fail,fail,fail"))
            agent.turn("Submit reading 1235.")
            agent.turn("yes")
            reply = agent.turn("no")
            self.assertEqual(reply.outcomes, ("READING_CANCEL_FAILED",))
            self.assertIn("needs a new yes", reply.text)
            self.assertEqual(agent.turn("continue").outcomes, ("READING_CONFIRMATION_REQUIRED",))
            self.assertEqual(conn.execute("SELECT state FROM reading_operations").fetchone()[0], "PENDING_APPROVAL")
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM service_episodes").fetchone()[0], 0)

    def test_failure_streak_spans_calls_and_success_resets_only_its_tool(self):
        # Check that failures accumulate across calls and a successful call only resets its own tool's circuit.
        with write_database(self.database) as (conn, _):
            controller = ReliabilityController(conn, FailureSimulator(
                scripts=("get_bill=fail,ok,fail,fail,fail", "get_outage=fail"),
            ), retry=False)
            with self.assertRaises(RuntimeError):
                controller.call("get_outage", lambda: "outage")
            with self.assertRaises(RuntimeError):
                controller.call("get_bill", lambda: "bill")
            self.assertEqual(controller.call("get_bill", lambda: "bill").value, "bill")
            self.assertEqual(controller._row("get_outage")["consecutive_failures"], 1)
            self.assertEqual(controller._row("get_bill")["consecutive_failures"], 0)
            for count in range(1, 4):
                with self.assertRaises(RuntimeError):
                    controller.call("get_bill", lambda: "bill")
                self.assertEqual(controller._row("get_bill")["consecutive_failures"], count)
            with self.assertRaises(CircuitOpenError):
                controller.call("get_bill", lambda: self.fail("open circuits cannot call the backend"))

    def test_all_reading_and_lookup_backends_fail_without_a_saved_write(self):
        # Check that persistent backend failures leave no committed reading or service episode.
        with write_database(self.database) as (conn, _):
            prepare_reading(conn, "C001", "M001", DAY, 1235)
            prepare_reading(conn, "C002", "M002", DAY, 500)
            cancel, _ = self.agent(conn, rate=1, customer="C001")
            submit, _ = self.agent(conn, rate=1, customer="C002")
            lookup, _ = self.agent(conn, rate=1, customer="C003")
            self.assertEqual(cancel.turn("no").outcomes, ("READING_CANCEL_FAILED",))
            self.assertEqual(submit.turn("yes").outcomes, ("READING_SUBMIT_FAILED",))
            self.assertEqual(lookup.turn("Show my bill.").outcomes, ("TOOL_UNAVAILABLE",))
            self.assertEqual(lookup.turn("Check North for an outage.",
                                        plan=(Intent(IntentKind.OUTAGE, area="NORTH"),)).outcomes, ("TOOL_UNAVAILABLE",))
            self.assertEqual(lookup.turn("Submit reading 925.").outcomes, ("TOOL_UNAVAILABLE",))
            self.assertEqual(lookup.turn("Find receipt " + "0" * 32).outcomes, ("TOOL_UNAVAILABLE",))
            self.assertEqual(dict(conn.execute("SELECT tool_name, state FROM tool_circuits")),
                             {tool: "OPEN" for tool in ("get_bill", "get_outage", "prepare_reading", "submit_reading",
                                                       "get_reading_receipt", "cancel_reading")})
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM service_episodes").fetchone()[0], 0)

    def test_seeded_thousand_calls_inside_exact_binomial_interval(self):
        # Verify that a thousand seeded fault draws fall within the expected binomial interval.
        report = seeded_draw_check()
        self.assertTrue(report["within_interval"], report)


if __name__ == "__main__":
    unittest.main()
