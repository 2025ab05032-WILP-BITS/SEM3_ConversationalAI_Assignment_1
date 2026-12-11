"""Exercise chat decisions, model validation, the HTTP adapter and the CLI."""

from contextlib import redirect_stdout
from datetime import date
from io import BytesIO, StringIO
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from service_mate.__main__ import main
from service_mate.agent import Agent
from service_mate.audit import AuditLog
from service_mate.db import initialize_db, write_database
from service_mate.llm import ModelResult, ModelSettings, OllamaInterpreter, list_installed_models


DAY = date(2026, 11, 20)
BILL = {"kind": "bill_lookup", "args": {}}
NORTH = {"kind": "outage_lookup", "args": {"area": "NORTH"}}
EAST = {"kind": "outage_lookup", "args": {"area": "EAST"}}
MISSING_AREA = {"kind": "outage_lookup", "args": {}}
CONDITIONAL = {**BILL, "when": {"after": 0, "condition": "outage_active"}}
NORTH_REQUEST = "Is there an outage in North? If so, show my bill."
EAST_REQUEST = "Is there an outage in East? If so, show my bill."


def plan(*intents):
    # Encode fixture intents in the JSON format a model response uses.
    return json.dumps({"intents": intents})


class ScriptedInterpreter:
    prompt_hash = "scripted"

    def __init__(self, *outputs):
        # Store the queued replies and track any repair codes the agent requests.
        self.outputs = iter(outputs)
        self.repairs = []

    def check_available(self):
        # Let the scripted interpreter pass the availability check without a provider call.
        pass

    def complete(self, text, *, repair_code, timeout):
        # Record the requested repair and return the next scripted reply with fixture token counts.
        if timeout <= 0:
            raise AssertionError("The timeout should be positive.")
        self.repairs.append(repair_code)
        return ModelResult(next(self.outputs), input_tokens=90, output_tokens=30)


class AgentTests(unittest.TestCase):
    def setUp(self):
        # Seed the agent database and prepare a scripted model and audit stream.
        runtime = Path(__file__).resolve().parents[1] / "runtime"
        runtime.mkdir(exist_ok=True)
        temporary = TemporaryDirectory(prefix="phase2-test-", dir=runtime)
        self.folder = Path(temporary.name).resolve()
        self.assertEqual(self.folder.parent, runtime.resolve())
        self.addCleanup(temporary.cleanup)
        self.db = self.folder / "test.sqlite"
        initialize_db(self.db)
        context = write_database(self.db)
        self.connection = sqlite3.connect(self.db)
        self.connection.row_factory = sqlite3.Row
        self.connection.execute("PRAGMA foreign_keys = ON")
        self.addCleanup(self.connection.close)
        self.log = StringIO()

    def agent(self, *outputs, mode="react"):
        # Build an agent in the requested planning mode against the fixture account.
        self.model = ScriptedInterpreter(*outputs)
        return Agent(
            self.connection, "C001", DAY, self.model, AuditLog(self.log, "test"),
            mode=mode,
        )

    def events(self, kind):
        # Read only the audit events of the requested kind from the test session.
        return [event for line in self.log.getvalue().splitlines()
                if (event := json.loads(line))["event"] == kind]

    def test_active_outage_runs_bill_with_real_database_values(self):
        # Check that an active outage triggers the dependent lookup and that the reply uses actual bill values.
        reply = self.agent(plan(NORTH, CONDITIONAL)).turn(NORTH_REQUEST)
        self.assertEqual(reply.outcomes, ("OUTAGE_ACTIVE", "BILL_FOUND"))
        self.assertIn("INR 842.50", reply.text)
        self.assertEqual([event["tool"] for event in self.events("tool_end")], ["get_outage", "get_bill"])
        model_event = self.events("model_end")[0]
        self.assertEqual((model_event["input_tokens"], model_event["output_tokens"]), (90, 30))
        for sensitive in ("C001", "B101", "842.50", "North", NORTH_REQUEST):
            self.assertNotIn(sensitive, self.log.getvalue())

    def test_clear_outage_skips_conditional_bill(self):
        # Check that a clear-area observation leaves the conditional bill lookup uncalled.
        reply = self.agent(plan(EAST, CONDITIONAL)).turn(EAST_REQUEST)
        self.assertEqual(reply.outcomes, ("OUTAGE_CLEAR", "CONDITION_NOT_MET"))
        self.assertEqual([event["tool"] for event in self.events("tool_end")], ["get_outage"])

    def test_clear_condition_and_static_baseline(self):
        # Check that planning honors an explicit clear-area condition while baseline runs the lookup regardless.
        clear = {**BILL, "when": {"after": 0, "condition": "outage_clear"}}
        reply = self.agent(plan(EAST, clear)).turn("If there is no outage in East, show my bill.")
        self.assertEqual(reply.outcomes, ("OUTAGE_CLEAR", "BILL_FOUND"))
        base = self.agent(plan(EAST, CONDITIONAL), mode="baseline").turn(EAST_REQUEST)
        self.assertEqual(base.outcomes, ("OUTAGE_CLEAR", "BILL_FOUND"))

    def test_short_outage_questions_still_resolve_when_the_model_supplies_a_bad_area(self):
        # Check that a short outage request can recover from invalid or ungrounded model area suggestions.
        null_area = {"kind": "outage_lookup", "args": {"area": None}}
        agent = self.agent(plan(null_area), plan(NORTH), plan(MISSING_AREA))
        agent.turn("Remember North as my preferred outage area")
        self.assertEqual(agent.turn("yes").outcomes, ("MEMORY_SAVED",))

        reply = agent.turn("Any Outage ?", force_model=True)
        self.assertEqual(reply.outcomes, ("OUTAGE_ACTIVE",))
        self.assertIn("NORTH", reply.text)

        self.assertEqual(agent.turn("forget preferred area").outcomes, ("MEMORY_CONSENT_REQUIRED",))
        self.assertEqual(agent.turn("yes").outcomes, ("MEMORY_DELETED",))
        self.assertEqual(agent.turn("Any power outage?").outcomes, ("AREA_REQUIRED",))
        self.assertEqual(len(self.events("tool_start")), 1)
        reply = agent.turn("EAST")
        self.assertEqual(reply.outcomes, ("OUTAGE_CLEAR",))

        self.assertEqual(agent.turn("Any outages?").outcomes, ("AREA_REQUIRED",))
        self.assertEqual(self.model.repairs, [None, None, None])
        self.assertEqual([row["status"] for row in self.events("model_end")],
                         ["INVALID_ARGUMENT", "UNGROUNDED_ARGUMENT", "VALID"])

    def test_missing_area_resumes_conditional_plan(self):
        # Supply the missing area and verify that the pending plan resumes without another model call.
        agent = self.agent(plan(MISSING_AREA, CONDITIONAL))
        self.assertEqual(agent.turn("Is there an outage? If so, show my bill.").outcomes,
                         ("AREA_REQUIRED",))
        self.assertEqual(agent.turn("North.").outcomes, ("OUTAGE_ACTIVE", "BILL_FOUND"))
        self.assertEqual(self.model.repairs, [None])

    def test_invalid_area_can_be_corrected_without_losing_follow_up(self):
        # Replace an unknown outage area and preserve the condition on the follow-up bill lookup.
        mars = {"kind": "outage_lookup", "args": {"area": "MARS"}}
        agent = self.agent(plan(mars, CONDITIONAL))
        self.assertEqual(agent.turn("Is there an outage in Mars? If so, show my bill.").outcomes,
                         ("AREA_UNKNOWN",))
        self.assertEqual(agent.turn("East").outcomes, ("OUTAGE_CLEAR", "CONDITION_NOT_MET"))

    def test_missing_condition_is_never_treated_as_independent(self):
        # Verify that a dropped condition triggers a repair and prevents premature tool calls.
        agent = self.agent(plan(NORTH, BILL), plan(NORTH, BILL))
        self.assertEqual(agent.turn(NORTH_REQUEST).outcomes, ("CLARIFICATION_REQUIRED",))
        self.assertEqual(self.model.repairs, [None, "MISSING_CONDITION"])
        self.assertEqual(self.events("tool_start"), [])

    def test_faulty_json_and_invented_filter_trigger_repair(self):
        # Check that duplicate JSON keys and invented arguments lead to targeted repair requests.
        agent = self.agent('{"intents":[], "intents":[]}', plan(BILL))
        self.assertEqual(agent.turn("Show my bill.").outcomes, ("BILL_FOUND",))
        self.assertEqual(self.model.repairs, [None, "DUPLICATE_KEY"])
        mistranscribed = {"kind": "bill_lookup", "args": {"bill_id": "B102"}}
        agent = self.agent(plan(mistranscribed), plan(mistranscribed))
        self.assertEqual(agent.turn("Show bill B101.").outcomes, ("CLARIFICATION_REQUIRED",))
        self.assertEqual(self.model.repairs, [None, "UNGROUNDED_ARGUMENT"])

    def test_bill_filter_cannot_be_dropped_and_account_scope_cannot_change(self):
        # Check that plan validation keeps the requested bill filter and refuses another customer's account.
        agent = self.agent(plan(BILL), plan({"kind": "bill_lookup", "args": {"bill_id": "B102"}}), plan(BILL))
        self.assertIn("B102", agent.turn("Show bill B102.").text)
        self.assertEqual(self.model.repairs, [None, "MISSING_BILL_FILTER"])
        self.assertEqual(agent.turn("Show C002's bill.").outcomes, ("BILL_SCOPE_REFUSED",))

    def test_outage_error_skips_dependency_but_allows_independent_bill(self):
        # Check that an outage error blocks a dependent bill lookup while leaving an independent bill lookup available.
        agent = self.agent(plan(NORTH, CONDITIONAL), plan(NORTH, BILL))
        with patch("service_mate.agent.get_outage", side_effect=sqlite3.OperationalError):
            self.assertEqual(agent.turn(NORTH_REQUEST).outcomes, ("TOOL_UNAVAILABLE", "CONDITION_UNKNOWN"))
            self.assertEqual(agent.turn("Check the outage in North and show my bill.").outcomes,
                             ("CIRCUIT_OPEN", "BILL_FOUND"))

    def test_reading_request_requires_confirmation_and_commits_once(self):
        # Check that the meter reading needs consent and repeated approval returns the saved receipt.
        reading = {"kind": "reading_submit", "args": {"reading_kwh": 1235}}
        agent = self.agent(plan(reading), plan(reading))
        proposed = agent.turn("Please submit reading 1235.")
        self.assertEqual(proposed.outcomes, ("READING_CONFIRMATION_REQUIRED",))
        self.assertEqual(self.connection.execute("SELECT COUNT(*) FROM readings").fetchone()[0], 3)

        approved = agent.turn("yes")
        self.assertEqual(approved.outcomes, ("READING_SUBMITTED",))
        self.assertEqual(self.connection.execute("SELECT COUNT(*) FROM readings").fetchone()[0], 4)
        self.assertEqual(self.connection.execute(
            "SELECT COUNT(*) FROM service_episodes WHERE kind = 'METER_READING'"
        ).fetchone()[0], 1)

        duplicate = agent.turn("Please submit reading 1235.")
        self.assertEqual(duplicate.outcomes, ("READING_RECEIPT_FOUND",))
        self.assertIn("Receipt", duplicate.text)

    def test_terminal_model_menu_selects_the_model_for_chat_and_audit(self):
        # Choose a model in the terminal picker and verify its use in chat and audit.
        interpreter = ScriptedInterpreter(plan(BILL))
        path = self.folder / "menu.jsonl"
        args = ["chat", "--db", str(self.db), "--customer", "C001", "--date", str(DAY),
                "--log", str(path)]
        stream = StringIO()
        with (patch.dict("os.environ", {"SERVICEMATE_MODEL": ""}),
              patch("service_mate.chat.list_installed_models",
                    return_value=("llama3.2:latest", "qwen2.5:3b")),
              patch("service_mate.chat.OllamaInterpreter", return_value=interpreter) as client,
              patch("builtins.input", side_effect=["9", "1", "Show my bill.", "/exit"]),
              redirect_stdout(stream)):
            self.assertEqual(main(args), 0)
        self.assertEqual(client.call_args.args[0].model, "llama3.2:latest")
        self.assertIn("Enter one of the listed model numbers", stream.getvalue())
        self.assertIn("Bill B101", stream.getvalue())
        start = json.loads(path.read_text(encoding="utf-8").splitlines()[0])
        self.assertEqual(start["model"], "llama3.2:latest")

    def test_explicit_model_skips_the_menu(self):
        # Check that an explicit model bypasses the interactive picker.
        path = self.folder / "explicit.jsonl"
        args = ["chat", "--db", str(self.db), "--customer", "C001",
                "--model", "llama3.2", "--log", str(path)]
        with (patch("service_mate.chat.list_installed_models") as discover,
              patch("service_mate.chat.OllamaInterpreter",
                    return_value=ScriptedInterpreter()) as client,
              patch("builtins.input", return_value="/exit"),
              redirect_stdout(StringIO())):
            self.assertEqual(main(args), 0)
        discover.assert_not_called()
        self.assertEqual(client.call_args.args[0].model, "llama3.2")

    def test_cli_jsonl(self):
        # Check that JSONL terminal replies carry the session ID and expected service outcomes.
        text = json.dumps({"text": NORTH_REQUEST}) + "\n" + json.dumps({"text": "/exit"}) + "\n"
        stream = StringIO()
        with (patch("service_mate.chat.OllamaInterpreter",
                    return_value=ScriptedInterpreter(plan(NORTH, CONDITIONAL))),
              patch("sys.stdin", StringIO(text)), redirect_stdout(stream)):
            status = main(["chat", "--db", str(self.db), "--customer", "C001", "--date", str(DAY),
                           "--io", "jsonl", "--log", str(self.folder / "chat.jsonl")])
        self.assertEqual(status, 0)
        session, reply = [json.loads(line) for line in stream.getvalue().splitlines()]
        self.assertEqual(session["session_id"], reply["session_id"])
        self.assertEqual(reply["outcomes"], ["OUTAGE_ACTIVE", "BILL_FOUND"])


class OllamaTests(unittest.TestCase):
    def test_installed_models_include_unique_safe_tags(self):
        # Check that model discovery filters out invalid names and removes duplicate tags.
        tags = {"models": [{"name": "qwen2.5:3b"}, {"model": "llama3.2:latest"},
                           {"name": "qwen2.5:3b"}, {"name": "invalid\nmodel"}]}
        with patch("service_mate.llm.urlopen", return_value=BytesIO(json.dumps(tags).encode())) as request:
            names = list_installed_models("http://127.0.0.1:11434")
        self.assertEqual(names, ("llama3.2:latest", "qwen2.5:3b"))
        self.assertEqual(request.call_args.args[0].full_url, "http://127.0.0.1:11434/api/tags")

    def test_http_payload_and_provider_usage(self):
        # Inspect the Ollama request and verify that repair context and provider token counts are carried through.
        adapter = OllamaInterpreter(ModelSettings())
        response = json.dumps({"message": {"content": plan(BILL)}, "prompt_eval_count": 12,
                               "eval_count": 3, "done_reason": "stop"}).encode()
        with patch("service_mate.llm.urlopen", return_value=BytesIO(response)) as request:
            result = adapter.complete("Get my bill", repair_code="INVALID_JSON", timeout=10)
        self.assertEqual((result.input_tokens, result.output_tokens), (12, 3))
        sent = request.call_args.args[0]
        self.assertEqual(sent.full_url, "http://127.0.0.1:11434/api/chat")
        payload = json.loads(sent.data)
        self.assertEqual(payload["model"], "qwen2.5:3b")
        self.assertEqual(payload["format"], "json")
        self.assertFalse(payload["stream"])
        self.assertEqual(payload["messages"][-1]["role"], "user")
        self.assertIn("INVALID_JSON", payload["messages"][-2]["content"])
