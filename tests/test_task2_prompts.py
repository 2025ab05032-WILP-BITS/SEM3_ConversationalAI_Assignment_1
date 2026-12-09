"""Task 2 prompt, structured-output and recovery tests."""

import json
from pathlib import Path
import unittest

from experiments.run_task2 import run_case, summarize
from service_mate.intents import PlanError, parse_plan
from service_mate.llm import ModelError, ModelResult, ModelSettings, OllamaInterpreter


KNOWN_AREAS = frozenset({"NORTH", "EAST", "WEST", "SOUTH"})
ROOT = Path(__file__).resolve().parents[1]


class Task2PromptTests(unittest.TestCase):
    def test_v1_and_v2_have_separate_prompt_hashes(self):
        v1 = OllamaInterpreter(ModelSettings(prompt="v1", few_shot=False))
        v2 = OllamaInterpreter(ModelSettings(prompt="v2", few_shot=False))
        self.assertNotEqual(v1.prompt_hash, v2.prompt_hash)
        self.assertIn("exactly one json object", v2.system.lower())

    def test_few_shot_changes_prompt_hash(self):
        plain = OllamaInterpreter(ModelSettings(prompt="v2", few_shot=False))
        few = OllamaInterpreter(ModelSettings(prompt="v2", few_shot=True))
        self.assertNotEqual(plain.prompt_hash, few.prompt_hash)
        self.assertIn("Examples of inputs", few.system)

    def test_v3_few_shot_examples_match_reading_policy(self):
        v3 = OllamaInterpreter(ModelSettings(prompt="v3", few_shot=True))
        legacy = OllamaInterpreter(ModelSettings(prompt="v2", few_shot=True))
        self.assertIn('"kind": "reading_submit"', v3.system)
        self.assertIn('"kind": "unsupported"', legacy.system)
        self.assertIn("outage_clear", v3.system)

    def test_reading_cases_have_prompt_specific_expectations(self):
        cases = json.loads((ROOT / "experiments" / "task2_cases.json").read_text())
        reading_cases = [case for case in cases if case["id"] in {"M02", "O03"}]
        self.assertEqual(len(reading_cases), 2)
        for case in reading_cases:
            self.assertEqual(case["expected"]["intents"][0]["kind"], "unsupported")
            self.assertEqual(case["expected_by_prompt"]["v3"]["intents"][0]["kind"], "reading_submit")

    def test_malformed_fixture_is_injected_before_repair_call(self):
        class RepairInterpreter:
            def __init__(self):
                self.repair_codes = []

            def complete(self, text, *, repair_code, timeout):
                self.repair_codes.append(repair_code)
                return ModelResult('{"intents":[{"kind":"bill_lookup","args":{"bill_id":"B101"}}]}')

        case = {
            "id": "J01",
            "category": "malformed_recovery",
            "input": "Show bill B101.",
            "first_output": '{"intents":[], "intents":[}',
            "expected": {"intents": [{"kind": "bill_lookup", "args": {"bill_id": "B101"}}]},
        }
        interpreter = RepairInterpreter()
        row = run_case(interpreter, case, "test-config")
        self.assertEqual(interpreter.repair_codes, ["INVALID_JSON"])
        self.assertEqual(row["repair_count"], 1)
        self.assertTrue(row["exact"])
        self.assertEqual(row["outcome"], "exact")

    def test_timeout_is_separate_from_invalid_and_incorrect_outputs(self):
        class TimeoutInterpreter:
            def complete(self, text, *, repair_code, timeout):
                raise ModelError("TIMEOUT", "timed out")

        case = {"id": "N01", "category": "normal", "input": "Show my latest bill.",
                "expected": {"intents": [{"kind": "bill_lookup", "args": {}}]}}
        row = run_case(TimeoutInterpreter(), case, "test-config")
        self.assertEqual(row["outcome"], "timeout")
        counts = summarize([row])["test-config"]["outcomes"]
        self.assertEqual(counts["timeout"], 1)
        self.assertEqual(counts["valid_incorrect"], 0)

    def test_fixed_task2_matrix_has_required_categories(self):
        cases = json.loads((ROOT / "experiments" / "task2_cases.json").read_text())
        categories = {case["category"] for case in cases}
        self.assertTrue({"normal", "missing_detail", "multi_request", "out_of_scope", "malformed_recovery"} <= categories)
        self.assertGreaterEqual(len(cases), 15)

    def test_normal_and_multi_request_plans_parse(self):
        bill = '{"intents":[{"kind":"bill_lookup","args":{}}]}'
        condition = '{"intents":[{"kind":"outage_lookup","args":{"area":"NORTH"}},{"kind":"bill_lookup","args":{},"when":{"after":0,"condition":"outage_active"}}]}'
        bill_plan = parse_plan(bill, "Show my latest bill.", KNOWN_AREAS)
        conditional = parse_plan(condition, "If North has an outage, show my bill.", KNOWN_AREAS)
        self.assertEqual([intent.kind.value for intent in bill_plan], ["bill_lookup"])
        self.assertEqual([intent.kind.value for intent in conditional], ["outage_lookup", "bill_lookup"])

    def test_boolean_reading_triggers_safe_rejection(self):
        malformed = '{"intents":[{"kind":"reading_submit","args":{"reading_kwh":true}}]}'
        with self.assertRaises(PlanError) as error:
            parse_plan(malformed, "Submit reading 1235.", KNOWN_AREAS)
        self.assertEqual(error.exception.code, "INVALID_ARGUMENT")

    def test_duplicate_key_and_unexpected_key_trigger_repair_codes(self):
        duplicate = '{"intents":[],"intents":[]}'
        with self.assertRaises(PlanError) as error:
            parse_plan(duplicate, "Show my bill.", KNOWN_AREAS)
        self.assertEqual(error.exception.code, "DUPLICATE_KEY")

        unexpected = '{"intents":[{"kind":"bill_lookup","args":{"authorization":"yes"}}]}'
        with self.assertRaises(PlanError) as error:
            parse_plan(unexpected, "Show my bill.", KNOWN_AREAS)
        self.assertEqual(error.exception.code, "INVALID_ARGUMENT")


if __name__ == "__main__":
    unittest.main()
