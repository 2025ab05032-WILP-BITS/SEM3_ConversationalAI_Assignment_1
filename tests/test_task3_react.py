from datetime import date, timedelta
from io import BytesIO, StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from service_mate.agent import Agent
from service_mate.audit import AuditLog
from service_mate.db import initialize_db, write_database
from service_mate.intents import Dependency, Condition, Intent, IntentKind, PlanError
from service_mate.llm import ModelResult, ModelSettings, OllamaInterpreter
from service_mate.react import MAX_REPLAN_CALLS, MAX_TOOL_ACTIONS, validate_adaptation
from service_mate.reliability import FailureSimulator
from service_mate.tools import prepare_reading, submit_reading


DAY = date(2026, 11, 20)
NORTH = Intent(IntentKind.OUTAGE, area="NORTH")
EAST = Intent(IntentKind.OUTAGE, area="EAST")
BILL = Intent(IntentKind.BILL)
IF_NORTH = Intent(IntentKind.BILL, when=Dependency(0, Condition.ACTIVE))
CONTINUE = {"decision": "continue", "reason_code": "TOOL_FAILED_TRY_INDEPENDENT",
            "new_steps": [], "question_code": None}
FAIL_OUTAGE = ("get_outage=fail,fail,fail",)


class ScriptedReplans:
    def __init__(self, *responses):
        # Queue the adaptation replies and keep the replanning requests for assertions.
        self.responses = iter(responses)
        self.requests = []

    def replan(self, request, *, repair_code, timeout):
        # Capture the replanning request and return the next scripted adaptation.
        self.requests.append((request, repair_code))
        response = next(self.responses)
        return ModelResult(response if isinstance(response, str) else json.dumps(response))


class Task3ReactTests(unittest.TestCase):
    def setUp(self):
        # Set up an isolated database and audit stream for ReAct tests.
        runtime = Path(__file__).resolve().parent.parent / "runtime"
        runtime.mkdir(exist_ok=True)
        folder = TemporaryDirectory(dir=runtime)
        self.addCleanup(folder.cleanup)
        self.database = Path(folder.name) / "react.sqlite"
        initialize_db(self.database)
        db = write_database(self.database)
        self.connection, _ = db.__enter__()
        self.addCleanup(db.__exit__, None, None, None)
        self.connection.commit()
        self.stream = StringIO()
        sleep = patch("service_mate.reliability.time.sleep")
        sleep.start()
        self.addCleanup(sleep.stop)

    def agent(self, model, *, faults=(), mode="react"):
        # Build an agent with the test interpreter, execution mode, and scripted faults.
        return Agent(self.connection, "C001", DAY, model, AuditLog(self.stream, "react-tests"),
                     mode=mode, failures=FailureSimulator(scripts=faults))

    def events(self, kind):
        # Filter the captured audit stream to the requested event kind.
        return [row for row in map(json.loads, self.stream.getvalue().splitlines()) if row["event"] == kind]

    def test_circuit_open_and_unknown_dependency_are_observed(self):
        # Check that ReAct sees both a circuit opening and an unresolved dependency within its replanning limit.
        model = ScriptedReplans(CONTINUE, CONTINUE, CONTINUE)
        agent = self.agent(model, faults=FAIL_OUTAGE)
        south = Intent(IntentKind.OUTAGE, area="SOUTH")
        reply = agent.turn("Check North for an outage. If it is active show my bill. Also check South.",
                           plan=(NORTH, IF_NORTH, south))
        self.assertEqual(reply.outcomes, ("TOOL_UNAVAILABLE", "CONDITION_UNKNOWN", "CIRCUIT_OPEN"))
        self.assertEqual(len(model.requests), MAX_REPLAN_CALLS)
        seen = model.requests[-1][0]["observations"][-1]
        self.assertEqual((seen["outcome_code"], seen["attempts"], seen["circuit_state"]), ("CIRCUIT_OPEN", 0, "OPEN"))
        self.assertEqual(len(self.events("tool_attempt")), 3)
        self.assertIn("think", [row["phase"] for row in self.events("react_step")])

    def test_invalid_replan_repairs_once_and_continues_independent_work(self):
        # Check that an invalid adaptation gets one repair attempt before independent work continues.
        model = ScriptedReplans("{broken", {**CONTINUE, "question_code": "NEED_AREA"})
        reply = self.agent(model, faults=FAIL_OUTAGE).turn("Check North for an outage and show my bill.",
                                                           plan=(NORTH, BILL))
        self.assertEqual(reply.outcomes, ("TOOL_UNAVAILABLE", "BILL_FOUND"))
        self.assertEqual([repair for _, repair in model.requests], [None, "INVALID_JSON"])
        self.assertEqual([row["decision"] for row in self.events("react_step") if row["phase"] == "think"],
                         ["repair", "fallback"])

    def test_identical_failed_action_does_not_dispatch_again(self):
        # Verify that ReAct blocks a repeat of the same failed action before dispatching it.
        model = ScriptedReplans(CONTINUE)
        reply = self.agent(model, faults=FAIL_OUTAGE).turn("Check the outage in North twice.",
                                                           plan=(NORTH, NORTH))
        self.assertEqual(reply.outcomes, ("TOOL_UNAVAILABLE", "REPEATED_ACTION_BLOCKED"))
        self.assertEqual([row["attempts"] for row in self.events("tool_end")], [3, 0])

    def test_tool_action_limit(self):
        # Check that the agent stops dispatching tools when it reaches the per-turn action limit.
        reply = self.agent(ScriptedReplans()).turn("Check the outage in East.",
                                                  plan=(EAST,) * (MAX_TOOL_ACTIONS + 1))
        self.assertEqual(reply.outcomes[-1], "TOOL_ACTION_LIMIT")
        self.assertEqual(len(self.events("tool_attempt")), MAX_TOOL_ACTIONS)

    def test_replacement_reuses_grounding_and_cannot_add_a_write(self):
        # Check that a replacement can use grounded values from the original plan and cannot introduce a new write.
        choice = {"decision": "replace_remaining", "reason_code": "INVALID_INPUT", "question_code": None,
                  "new_steps": [{"kind": "outage_lookup", "args": {"area": "EAST"}}]}
        self.assertEqual(validate_adaptation(json.dumps(choice), "Check outages in North and East.", {"NORTH", "EAST"},
                                             (NORTH,), 1).steps, (NORTH, EAST))
        with self.assertRaises(PlanError):
            validate_adaptation(json.dumps(choice), "Check the outage in North.", {"NORTH", "EAST"}, (NORTH,), 1)
        choice["new_steps"] = [{"kind": "reading_submit", "args": {"reading_kwh": 1235}}]
        with self.assertRaisesRegex(PlanError, "UNAUTHORIZED_READING_CHANGE"):
            validate_adaptation(json.dumps(choice), "Check the outage in North and submit reading 1235.",
                                {"NORTH"}, (NORTH,), 1)

    def test_replan_generation_is_correlated_without_logging_request_content(self):
        # Check that the audit links replanning calls to the turn and omits the customer request text.
        interpreter = OllamaInterpreter(ModelSettings())
        response = {"message": {"content": json.dumps(CONTINUE)}, "prompt_eval_count": 100, "eval_count": 11}
        with patch("service_mate.llm.urlopen", return_value=BytesIO(json.dumps(response).encode())) as http:
            reply = self.agent(interpreter, faults=FAIL_OUTAGE).turn(
                "Check North for an outage and show my bill privately.", plan=(NORTH, BILL),
            )
        self.assertEqual(reply.outcomes, ("TOOL_UNAVAILABLE", "BILL_FOUND"))
        http.assert_called_once()
        event, = self.events("llm_call")
        self.assertEqual((event["purpose"], event["prompt_version"]), ("react_replan", "react_observe_v1"))
        thought, = [row for row in self.events("react_step") if row["phase"] == "think"]
        self.assertEqual(thought["llm_call_ids"], [event["call_id"]])
        self.assertNotIn("show my bill privately", self.stream.getvalue())

    def test_baseline_does_one_http_call_and_runs_unmet_condition(self):
        # Show that baseline performs one provider call and runs the bill lookup even when the outage condition is unmet.
        plan = {"intents": [{"kind": "outage_lookup", "args": {"area": "East"}},
                            {"kind": "bill_lookup", "args": {}, "when": {"after": 0, "condition": "outage_active"}}]}
        model = OllamaInterpreter(ModelSettings())
        response = {"message": {"content": json.dumps(plan)}}
        with patch("service_mate.llm.urlopen", return_value=BytesIO(json.dumps(response).encode())) as http:
            reply = self.agent(model, mode="baseline").turn("Check East for an outage. If there is an outage, show my bill.")
        self.assertEqual(reply.outcomes, ("OUTAGE_CLEAR", "BILL_FOUND"))
        http.assert_called_once()

    def test_provider_timeout_never_dispatches_a_tool(self):
        # Verify that a model timeout is audited and prevents any tool from running.
        model = OllamaInterpreter(ModelSettings())
        with patch("service_mate.llm.urlopen", side_effect=TimeoutError):
            reply = self.agent(model).turn("Show my bill.")
        self.assertEqual(reply.outcomes, ("MODEL_UNAVAILABLE",))
        self.assertEqual(self.events("tool_start"), [])
        self.assertEqual(self.events("llm_call")[0]["status"], "TIMEOUT")

    def test_final_write_validates_approval_age_and_latest_reading(self):
        # Check that submission requires fresh approval and a reading that is still valid against the latest saved value.
        pending = prepare_reading(self.connection, "C001", "M001", DAY, 1235)
        op = pending.data.operation_id
        self.assertEqual(submit_reading(self.connection, "C001", op, DAY).code.value, "READING_CONFIRMATION_REQUIRED")
        self.connection.execute("UPDATE reading_operations SET state = 'APPROVED' WHERE operation_id = ?", (op,))
        self.assertEqual(submit_reading(self.connection, "C001", op, DAY + timedelta(days=9)).code.value, "READING_EXPIRED")
        self.assertEqual(self.connection.execute("SELECT state FROM reading_operations WHERE operation_id = ?", (op,)).fetchone()[0],
                         "CANCELED")
        updated = prepare_reading(self.connection, "C001", "M001", DAY, 1235).data.operation_id
        self.connection.execute("UPDATE reading_operations SET state = 'APPROVED' WHERE operation_id = ?", (updated,))
        self.connection.execute("UPDATE readings SET value_kwh = 1240 WHERE meter_id = 'M001'")
        self.assertEqual(submit_reading(self.connection, "C001", updated, DAY).code.value, "READING_INVALID")
        self.assertEqual(self.connection.execute("SELECT COUNT(*) FROM readings WHERE operation_id IS NOT NULL").fetchone()[0], 0)


if __name__ == "__main__":
    unittest.main()
