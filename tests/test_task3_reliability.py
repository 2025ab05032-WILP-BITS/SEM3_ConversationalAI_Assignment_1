"""Task 3 reliability, receipt and restart tests."""

from contextlib import closing, redirect_stdout
from datetime import date, datetime, timedelta, timezone
from io import StringIO
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import Mock, call, patch

from service_mate.__main__ import main
from service_mate.agent import Agent
from service_mate.audit import AuditLog
from service_mate.db import initialize_db, write_database
from service_mate.llm import ModelResult
from service_mate.reliability import (
    CIRCUIT_RESET_SECONDS,
    RETRY_DELAY_SECONDS,
    CircuitOpenError,
    FailureSimulator,
    ReliabilityController,
)
from service_mate.tools import cancel_reading, get_reading_receipt, prepare_reading, submit_reading


DAY = date(2026, 11, 20)
BILL_PLAN = ModelResult('{"intents":[{"kind":"bill_lookup","args":{}}]}')
OUTAGE_PLAN = ModelResult('{"intents":[{"kind":"outage_lookup","args":{"area":"NORTH"}}]}')


class Task3ReliabilityTests(unittest.TestCase):
    def setUp(self):
        # Seed the test database and open a connection for the reliability scenarios.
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
        # Check that another agent instance can find and complete a pending reading.
        pending = prepare_reading(
            self.connection, "C001", "M001", DAY, 1235, DAY,
        )
        self.assertEqual(pending.code.value, "READING_CONFIRMATION_REQUIRED")

        with closing(sqlite3.connect(self.db)) as reopened:
            reopened.row_factory = sqlite3.Row
            row = reopened.execute(
                "SELECT operation_id, state FROM reading_operations"
            ).fetchone()
            self.assertEqual(row["state"], "PENDING_APPROVAL")
            operation_id = row["operation_id"]

        self.connection.execute("UPDATE reading_operations SET state = 'APPROVED' WHERE operation_id = ?", (operation_id,))
        result = submit_reading(self.connection, "C001", operation_id, DAY)
        self.assertEqual(result.code.value, "READING_SUBMITTED")
        self.assertEqual(
            self.connection.execute("SELECT COUNT(*) FROM readings").fetchone()[0],
            4,
        )

    def test_receipt_is_visible_only_to_owner(self):
        # Verify that only the account that submitted a reading can retrieve its receipt.
        pending = prepare_reading(
            self.connection, "C001", "M001", DAY, 1235, DAY,
        )
        self.connection.execute("UPDATE reading_operations SET state = 'APPROVED' WHERE operation_id = ?",
                                (pending.data.operation_id,))
        submitted = submit_reading(self.connection, "C001", pending.data.operation_id, DAY)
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
        self.assertFalse(cancel_reading(self.connection, receipt.operation_id, customer_id="C001"))
        self.assertEqual(get_reading_receipt(self.connection, "C001", receipt.operation_id), owned)

    def test_canceled_reading_cannot_be_resubmitted(self):
        # Verify that cancellation prevents a previously prepared reading from being committed.
        pending = prepare_reading(self.connection, "C001", "M001", DAY, 1235, DAY)
        operation_id = pending.data.operation_id
        self.assertTrue(cancel_reading(self.connection, operation_id, customer_id="C001"))
        self.assertEqual(submit_reading(self.connection, "C001", operation_id, DAY).code.value, "READING_CONFLICT")
        self.assertIsNone(self.connection.execute(
            "SELECT reading_id FROM readings WHERE operation_id = ?", (operation_id,),
        ).fetchone())

    def test_circuit_opens_after_three_failures_and_blocks_until_probe(self):
        # Check that three failed attempts open the circuit and block later attempts during cooldown.
        controller = ReliabilityController(self.connection)

        def fail():
            # Simulate a backend that fails every attempt.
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
        # Check that a successful retry clears earlier failures for the tool.
        controller = ReliabilityController(self.connection)
        attempts = {"count": 0}

        def succeeds_on_second_attempt():
            # Fail once before returning the successful backend response.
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
        # Check that a successful probe after the cooldown closes the circuit.
        controller = ReliabilityController(self.connection)

        def fail():
            # Force the failures that establish the open circuit before the recovery probe.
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

    def run_chat(self, inputs, *options, plan=None):
        # Run terminal chat with a scripted fault sequence and return its replies and audit events.
        self.connection.commit()
        audit_path = self.folder / "faults.jsonl"
        interpreter = Mock(prompt_hash="test-prompt")
        interpreter.complete.return_value = plan
        request = StringIO("\n".join(json.dumps({"text": text}) for text in (*inputs, "/exit")))
        output = StringIO()
        args = [
            "chat", "--db", str(self.db), "--customer", "C001", "--date", DAY.isoformat(),
            "--model", "test-model", "--io", "jsonl", "--log", str(audit_path), "--failure-rate", "0",
            *options,
        ]
        with (patch("service_mate.chat.OllamaInterpreter", return_value=interpreter),
              patch("sys.stdin", request), redirect_stdout(output)):
            self.assertEqual(main(args), 0)
        replies = [json.loads(line) for line in output.getvalue().splitlines()][1:]
        audit = [json.loads(line) for line in audit_path.read_text(encoding="utf-8").splitlines()]
        return replies, audit

    def test_seeded_failures_repeat_and_sample_about_twenty_percent(self):
        # Compare equal seeds for repeatability and check that the sampled failure rate is close to 20 percent.
        first = FailureSimulator(rate=0.20, seed=34)
        second = FailureSimulator(rate=0.20, seed=34)
        attempts = [first.next_fault("get_bill") for _ in range(10_000)]
        self.assertEqual(attempts, [second.next_fault("get_bill") for _ in range(len(attempts))])
        self.assertAlmostEqual(attempts.count("fail") / len(attempts), 0.20, delta=0.02)
        self.assertIsNone(FailureSimulator().next_fault("get_bill"))
        with self.assertRaises(ValueError):
            FailureSimulator(scripts=("get_bill=commit-timeout",))

    def test_cli_seeded_twenty_percent_mode_retries_a_bill(self):
        # Check that the seeded CLI scenario retries a failed bill lookup and audits both attempts.
        with patch("service_mate.reliability.time.sleep") as delay:
            replies, audit = self.run_chat(
                ("Show my bill.",), "--failure-rate", "--failure-seed", "1", plan=BILL_PLAN,
            )
        self.assertEqual(replies[0]["outcomes"], ["BILL_FOUND"])
        delay.assert_called_once_with(RETRY_DELAY_SECONDS)
        self.assertEqual((audit[0]["failure_rate"], audit[0]["failure_seed"]), (0.20, 1))
        attempts = [event for event in audit if event["event"] == "tool_attempt"]
        self.assertEqual(
            [(event["status"], event["fault"]) for event in attempts],
            [("FAILED", "fail"), ("SUCCESS", None)],
        )

    def test_failed_recovery_probe_reopens_the_circuit_and_blocks_immediately(self):
        # Check that a failed probe reopens the circuit and that the next call is blocked without a backend attempt.
        audit = StringIO()
        agent = Agent(
            self.connection, "C001", DAY, Mock(complete=Mock(return_value=OUTAGE_PLAN)),
            AuditLog(audit, "probe-test"),
            failures=FailureSimulator(scripts=("get_outage=fail,fail,fail,fail,ok",)),
        )
        start = datetime(2026, 11, 20, tzinfo=timezone.utc)
        cooldown = timedelta(seconds=CIRCUIT_RESET_SECONDS)
        with (patch.object(agent.reliability, "_utcnow", return_value=start) as clock,
              patch("service_mate.reliability.time.sleep") as delay):
            self.assertEqual(agent.turn("Outage in North.").outcomes, ("TOOL_UNAVAILABLE",))
            self.assertEqual(agent.turn("Outage in North.").outcomes, ("CIRCUIT_OPEN",))
            clock.return_value += cooldown
            self.assertEqual(agent.turn("Outage in North.").outcomes, ("TOOL_UNAVAILABLE",))
            row = self.connection.execute(
                "SELECT state, opened_at FROM tool_circuits WHERE tool_name = 'get_outage'"
            ).fetchone()
            self.assertEqual((row["state"], row["opened_at"]), ("OPEN", (start + cooldown).isoformat()))
            self.assertEqual(agent.turn("Outage in North.").outcomes, ("CIRCUIT_OPEN",))
            clock.return_value += cooldown
            self.assertEqual(agent.turn("Outage in North.").outcomes, ("OUTAGE_ACTIVE",))
        self.assertEqual(delay.call_args_list, [call(RETRY_DELAY_SECONDS), call(RETRY_DELAY_SECONDS)])
        events = [json.loads(line) for line in audit.getvalue().splitlines()]
        attempts = [event for event in events if event["event"] == "tool_attempt"]
        outcomes = [event for event in events if event["event"] == "tool_end"]
        self.assertEqual([event["attempts"] for event in outcomes], [3, 0, 1, 0, 1])
        self.assertEqual(
            [(event["turn_index"], event["status"]) for event in attempts if event["probe"]],
            [(3, "FAILED"), (5, "SUCCESS")],
        )

    def test_cli_reconciles_commit_then_timeout_without_resubmitting(self):
        # Verify that a post-commit timeout is resolved using the existing receipt, with one database write.
        with (patch("service_mate.agent.submit_reading", wraps=submit_reading) as write,
              patch("service_mate.reliability.time.sleep") as delay):
            replies, audit = self.run_chat(
                ("Submit reading 1235.", "yes"), "--failure-script", "submit_reading=commit-timeout",
            )
        write.assert_called_once()
        delay.assert_not_called()
        operation_id = write.call_args.args[2]
        self.assertEqual([reply["outcomes"] for reply in replies],
                         [["READING_CONFIRMATION_REQUIRED"], ["READING_SUBMITTED"]])
        self.assertIn(operation_id, replies[1]["text"])
        self.assertEqual(get_reading_receipt(self.connection, "C001", operation_id).data.value_kwh, 1235)
        for table in ("readings", "service_episodes"):
            self.assertEqual(self.connection.execute(
                f"SELECT COUNT(*) FROM {table} WHERE operation_id = ?", (operation_id,),
            ).fetchone()[0], 1)
        attempts = [event for event in audit if event["event"] == "tool_attempt" and event["tool"] == "submit_reading"]
        self.assertEqual(
            [(event["attempt"], event["status"], event["fault"]) for event in attempts],
            [(1, "RECOVERED", "commit-timeout")],
        )
        self.assertIn("READING_RECEIPT_FOUND", [event.get("code") for event in audit])
        self.assertNotIn(operation_id, json.dumps(audit))

    def test_timeout_before_commit_retries_the_same_operation(self):
        # Check that a timeout before commit retries the same operation after the receipt lookup finds nothing.
        def submit_after_timeout(*args):
            # Raise a timeout on the first submission attempt and use the real write on the next.
            if write.call_count == 1:
                raise TimeoutError("Timed out before commit.")
            return submit_reading(*args)

        with (patch("service_mate.agent.submit_reading", side_effect=submit_after_timeout) as write,
              patch("service_mate.reliability.time.sleep") as delay):
            replies, audit = self.run_chat(("Submit reading 1235.", "yes"))
        self.assertEqual(replies[1]["outcomes"], ["READING_SUBMITTED"])
        self.assertEqual(write.call_count, 2)
        self.assertEqual(write.call_args_list[0], write.call_args_list[1])
        delay.assert_called_once_with(RETRY_DELAY_SECONDS)
        attempts = [event for event in audit if event["event"] == "tool_attempt" and event["tool"] == "submit_reading"]
        self.assertEqual([event["status"] for event in attempts], ["FAILED", "SUCCESS"])
        self.assertIn("READING_RECEIPT_NOT_FOUND", [event.get("code") for event in audit])


if __name__ == "__main__":
    unittest.main()
