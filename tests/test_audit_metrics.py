from datetime import date
from hashlib import sha256
from io import BytesIO, StringIO
import json
import re
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from experiments.log_metrics import summarize
from service_mate.agent import Agent
from service_mate.audit import AuditLog, customer_reference
from service_mate.db import initialize_db, write_database
from service_mate.llm import ModelResult, ModelSettings, OllamaInterpreter


DAY = date(2026, 11, 20)
RUNTIME = Path(__file__).resolve().parent.parent / "runtime"
BILL = {"intents": [{"kind": "bill_lookup", "args": {}}]}


class BillInterpreter:
    def complete(self, text, *, repair_code, timeout):
        # Return a fixed bill lookup plan for the audit fixtures.
        return ModelResult(json.dumps(BILL))


class AuditTests(unittest.TestCase):
    def setUp(self):
        # Create a seeded database in a temporary directory for each audit test.
        RUNTIME.mkdir(exist_ok=True)
        folder = tempfile.TemporaryDirectory(dir=RUNTIME)
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name)
        self.database = self.path / "seed.sqlite"
        initialize_db(self.database)

    def test_context_requests_and_repairs_match_fake_http_calls(self):
        # Check that the audit records each provider call used for context measurement, interpretation, and repair.
        interpreter = OllamaInterpreter(ModelSettings(context_tokens=1024, reply_tokens=128))
        stream = StringIO()
        endpoints = []

        def fake_http(request, timeout):
            # Stub token measurements and successive chat responses for the repair path.
            endpoints.append(request.full_url.rsplit("/", 1)[-1])
            if endpoints[-1] == "generate":
                payload = {"prompt_eval_count": 10, "eval_count": 1, "done_reason": "length"}
            else:
                payload = {"message": {"content": "private invalid model output" if endpoints.count("chat") == 1
                                       else json.dumps(BILL)},
                           "prompt_eval_count": 30, "eval_count": 5, "total_duration": 101, "done_reason": "stop"}
            return BytesIO(json.dumps(payload).encode("utf-8"))

        with write_database(self.database) as (connection, _), patch("service_mate.llm.urlopen", side_effect=fake_http) as http:
            agent = Agent(connection, "C001", DAY, interpreter, AuditLog(stream, "context-test"))
            self.assertEqual(agent.turn("Show my latest bill privately.").outcomes, ("BILL_FOUND",))
        events = [json.loads(line) for line in stream.getvalue().splitlines()]
        calls = [row for row in events if row["event"] == "llm_call"]
        model_starts = {row["call_id"] for row in events if row["event"] == "model_start"}
        self.assertEqual(len(calls), http.call_count)
        self.assertGreater(endpoints.count("generate"), 0)
        self.assertEqual([row["purpose"] for row in calls].count("token_count"), endpoints.count("generate"))
        self.assertEqual({row["parent_call_id"] for row in calls}, model_starts)
        self.assertEqual(len({row["call_id"] for row in calls}), len(calls))
        chat = [row for row in calls if row["purpose"] != "token_count"]
        self.assertEqual([row["purpose"] for row in chat], ["interpret", "repair"])
        self.assertTrue(all((row["num_ctx"], row["num_predict"], row["total_duration_ns"]) == (1024, 128, 101)
                            for row in chat))
        self.assertNotIn("private invalid model output", stream.getvalue())
        self.assertNotIn("Show my latest bill privately", stream.getvalue())

    def test_scripted_session_keeps_text_preferences_and_customer_out_of_audit(self):
        # Check that audit events use a derived customer reference and omit private request and preference values.
        path = self.path / "session.jsonl"
        interpreter = BillInterpreter()
        with path.open("w", encoding="utf-8") as stream, write_database(self.database) as (connection, _):
            audit = AuditLog(stream, "privacy-test")
            audit.emit("session_started", customer_ref=customer_reference("C001"), session_date=DAY.isoformat())
            agent = Agent(connection, "C001", DAY, interpreter, audit, revisit_existing_readings=True)
            for text, expected in [
                ("Please show my latest bill for the secret marker.", "BILL_FOUND"),
                ("Remember North as my preferred area.", "MEMORY_CONSENT_REQUIRED"),
                ("yes", "MEMORY_SAVED"),
                ("Submit reading 1235.", "READING_CONFIRMATION_REQUIRED"),
                ("yes", "READING_SUBMITTED"),
                ("Submit reading 1235.", "READING_RECEIPT_FOUND"),
            ]:
                self.assertEqual(agent.turn(text).outcomes, (expected,))
        data = path.read_text(encoding="utf-8")
        for private in ("secret marker", "preferred area", "NORTH"):
            self.assertNotIn(private.casefold(), data.casefold())
        self.assertIsNone(re.search(r"(?<![A-Z0-9])(?:C001|1235)(?![A-Z0-9])", data, re.IGNORECASE))
        rows = [json.loads(line) for line in data.splitlines()]
        self.assertEqual(rows[0]["customer_ref"], sha256(b"servicemate:C001").hexdigest()[:12])
        self.assertEqual(rows[0]["session_date"], DAY.isoformat())
        self.assertEqual([row["tool"] for row in rows if row["event"] == "tool_end"],
                         ["get_bill", "prepare_reading", "submit_reading", "get_reading_receipt", "prepare_reading"])

    def test_prepare_and_cancel_use_independent_closed_circuits(self):
        # Check that preparing and canceling a reading are recorded against separate tool circuits.
        interpreter = BillInterpreter()
        stream = StringIO()
        with write_database(self.database) as (connection, _):
            agent = Agent(connection, "C001", DAY, interpreter, AuditLog(stream, "cancel-test"))
            agent.turn("Submit reading 1235.")
            self.assertEqual(agent.turn("/cancel").outcomes, ("LOOKUP_CANCELED",))
            self.assertEqual(dict(connection.execute("SELECT tool_name, state FROM tool_circuits")),
                             {"prepare_reading": "CLOSED", "cancel_reading": "CLOSED"})
        rows = [json.loads(line) for line in stream.getvalue().splitlines()]
        for event in ("tool_start", "tool_end"):
            self.assertEqual([row["tool"] for row in rows if row["event"] == event],
                             ["prepare_reading", "cancel_reading"])

    def test_metrics_count_requests_attempts_openings_and_outcomes(self):
        # Check the summary totals against a fixture with retries, a circuit opening, and mixed outcomes.
        path = self.path / "handwritten.jsonl"
        events = [
            (1, "turn_start", {}),
            (1, "llm_call", dict(purpose="token_count", input_tokens=10, output_tokens=1, latency_ms=2)),
            (1, "llm_call", dict(purpose="interpret", input_tokens=45, output_tokens=5, latency_ms=12)),
            (1, "model_end", dict(input_tokens=45, output_tokens=5, latency_ms=20)),
            (1, "tool_attempt", dict(tool="get_bill", attempt=1, status="FAILED")),
            (1, "tool_attempt", dict(tool="get_bill", attempt=2, status="SUCCESS")),
            (1, "tool_end", dict(tool="get_bill", attempts=2, code="BILL_FOUND")),
            (1, "reply", dict(outcome_codes=["BILL_FOUND"], latency_ms=25)),
            (2, "turn_start", {}),
            (2, "llm_call", dict(purpose="repair", input_tokens=None, output_tokens=None, latency_ms=9)),
            (2, "tool_attempt", dict(tool="get_outage", attempt=1, status="FAILED")),
            (2, "circuit_opened", dict(tool="get_outage")),
            (2, "tool_end", dict(tool="get_outage", attempts=1, code="TOOL_UNAVAILABLE")),
            (2, "tool_end", dict(tool="get_outage", attempts=0, code="CIRCUIT_OPEN")),
            (2, "reply", dict(outcome_codes=["TOOL_UNAVAILABLE", "CIRCUIT_OPEN"], latency_ms=50)),
        ]
        path.write_text("".join(json.dumps(dict(session_id="demo", turn_index=turn, event=kind, **fields)) + "\n"
                                for turn, kind, fields in events), encoding="utf-8")
        result = summarize([path])
        self.assertEqual(result["llm_calls_by_purpose"], {"interpret": 1, "repair": 1, "token_count": 1})
        self.assertEqual((result["input_tokens"], result["output_tokens"]), (55, 6))
        self.assertEqual(result["llm_calls_without_input_tokens"], 1)
        self.assertEqual(result["turns"][0]["input_tokens"], 55)
        self.assertEqual(result["turn_latency_ms"], {"count": 2, "p50": 25, "p95": 50})
        self.assertEqual(result["llm_call_latency_ms"], {"count": 3, "p50": 9, "p95": 12})
        self.assertEqual(result["tools"]["get_bill"], dict(attempts=2, failures=1, retries=1, circuit_openings=0, blocked=0))
        self.assertEqual(result["tools"]["get_outage"], dict(attempts=1, failures=1, retries=0, circuit_openings=1, blocked=1))
        self.assertEqual(result["outcome_codes"], {"BILL_FOUND": 1, "TOOL_UNAVAILABLE": 1, "CIRCUIT_OPEN": 1})


if __name__ == "__main__":
    unittest.main()
