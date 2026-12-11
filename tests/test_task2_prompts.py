"""Task 2 prompt, structured-output and recovery tests."""

from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from experiments.run_task2 import CASES, expected_plan, run_case
from experiments.task2_metrics import summarize_file
from service_mate.intents import PlanError, parse_plan, unpack_checks
from service_mate.llm import GenerationSettings, ModelError, ModelSettings, OllamaInterpreter


KNOWN_AREAS = frozenset({"NORTH", "EAST", "WEST", "SOUTH"})


class Task2PromptTests(unittest.TestCase):
    def test_v1_and_v2_have_separate_prompt_hashes(self):
        # Check that prompt revisions produce distinct hashes and include their intended output instructions.
        v1 = OllamaInterpreter(ModelSettings(prompt="v1", few_shot=False))
        v2 = OllamaInterpreter(ModelSettings(prompt="v2", few_shot=False))
        self.assertNotEqual(v1.prompt_hash, v2.prompt_hash)
        self.assertIn("exactly one json object", v2.system.lower())

    def test_few_shot_changes_prompt_hash(self):
        # Verify that including examples changes the prompt content and its audit hash.
        plain = OllamaInterpreter(ModelSettings(prompt="v2", few_shot=False))
        few = OllamaInterpreter(ModelSettings(prompt="v2", few_shot=True))
        self.assertNotEqual(plain.prompt_hash, few.prompt_hash)
        self.assertIn("Examples of inputs", few.system)

    def test_v3_few_shot_examples_match_reading_policy(self):
        # Check that the current examples cover meter reading submission and the intended outage condition.
        v3 = OllamaInterpreter(ModelSettings(prompt="v3", few_shot=True))
        legacy = OllamaInterpreter(ModelSettings(prompt="v2", few_shot=True))
        self.assertIn('"kind": "reading_submit"', v3.system)
        self.assertIn('"kind": "unsupported"', legacy.system)
        self.assertIn("outage_clear", v3.system)


    def test_versioned_expectations_and_category_minimums(self):
        # Validate case IDs, category coverage, and expected plans for each prompt version.
        cases = json.loads(CASES.read_text(encoding="utf-8"))
        minimums = {"normal": 8, "missing_detail": 8, "multi_request": 8, "out_of_scope": 6,
                    "reading": 4, "memory": 4, "bill_review": 4, "malformed_recovery": 4}
        self.assertTrue(Counter(case["category"] for case in cases) >= Counter(minimums))
        self.assertEqual([case["id"] for case in cases], [f"T2-{i:02d}" for i in range(1, len(cases) + 1)])
        for category, old, new, kind in (("reading", "v2", "v3", "reading_submit"),
                                         ("memory", "v3", "v4", "memory"),
                                         ("bill_review", "v4", "v5", "bill_review")):
            case = next(case for case in cases if case["category"] == category)
            self.assertEqual(expected_plan(case, old)["intents"][0]["kind"], "unsupported")
            self.assertEqual(expected_plan(case, new)["intents"][0]["kind"], kind)
        for case in cases:
            with self.subTest(case=case["id"]):
                expected = json.dumps(case["expected"])
                if "expected_rejection" in case:
                    with self.assertRaises(PlanError) as raised:
                        parse_plan(expected, case["input"], KNOWN_AREAS)
                    self.assertEqual(raised.exception.code, case["expected_rejection"])
                else:
                    parse_plan(expected, case["input"], KNOWN_AREAS)

    def test_repair_uses_production_context_path_and_reproducible_summary(self):
        # Verify that repairs use the production context path and that summaries can be reproduced from saved rows.
        cases = [case for case in json.loads(CASES.read_text(encoding="utf-8"))
                 if case["category"] == "malformed_recovery"]
        config = {"prompt": "v5", "purpose": "interpret", "approach": "zero_shot", "timeout": 30,
                  "recovery": "repair_with_code", "temperature": 0, "num_predict": 512, "format_json": "off", "seed": 34}
        rows = []
        expected_errors = {
            "T2-43": "INVALID_JSON",
            "T2-44": "DUPLICATE_KEY",
            "T2-45": "INVALID_ARGUMENT",
            "T2-46": "UNGROUNDED_ARGUMENT",
        }

        for case in cases:
            with self.subTest(case=case["id"]):
                calls = []

                def fake_http(base_url, endpoint, timeout, payload):
                    # Return separate responses for token measurements and the scripted plan attempts.
                    calls.append((endpoint, payload))
                    if endpoint == "/api/generate":
                        return {"prompt_eval_count": 9, "eval_count": 1}
                    return {"message": {"content": json.dumps(case["expected"])},
                            "prompt_eval_count": 45, "eval_count": 17, "done_reason": "stop"}

                model = OllamaInterpreter(ModelSettings(prompt="v5", purpose_settings={
                    "repair": GenerationSettings(0, 34, 128, False),
                }))
                with patch("service_mate.llm._request", side_effect=fake_http):
                    first, final = list(run_case(model, case, config))

                self.assertEqual(first["error_code"], expected_errors[case["id"]])
                self.assertFalse(first["terminal"])
                self.assertEqual(final["outcome"], "exact")
                self.assertTrue(final["terminal"])
                self.assertEqual(final["input_tokens"], 45)
                self.assertEqual(final["done_reason"], "stop")
                self.assertEqual(calls[0][0], "/api/generate")
                chat = calls[-1][1]
                self.assertEqual(chat["options"]["num_predict"], 128)
                self.assertNotIn("format", chat)
                self.assertTrue(any("Relevant saved context" in message["content"] for message in chat["messages"]))
                self.assertTrue(any(expected_errors[case["id"]] in message["content"]
                                    for message in chat["messages"]))
                self.assertEqual(final["llm_calls"][-1]["purpose"], "repair")
                rows.extend((first, final))

        with TemporaryDirectory() as folder:
            raw = Path(folder) / "raw.jsonl"
            raw.write_text("\n".join(json.dumps(row) for row in rows) + "\n", encoding="utf-8")
            summary = summarize_file(raw)
            self.assertEqual(summary["raw_sha256"], sha256(raw.read_bytes()).hexdigest())
            metrics = summary["configurations"][0]["by_category"]["malformed_recovery"]
            self.assertEqual(metrics["trials"], len(cases))
            self.assertEqual(metrics["repair_attempts"], len(cases))
            self.assertEqual(metrics["repair_success_rate"], 1)
            self.assertEqual(metrics["exact_rate"], 1)
            self.assertEqual(metrics["first_json_valid_rate"], 0.75)
            self.assertEqual(summary, json.loads(raw.with_name("summary.json").read_text(encoding="utf-8")))
            self.assertIn("malformed_recovery", raw.with_name("summary.md").read_text(encoding="utf-8"))

    def test_plain_retry_omits_the_error_code_and_none_uses_no_http(self):
        # Compare the repair strategies to check that plain retry omits the rejection code and disabled repair skips the extra call.
        case = next(case for case in json.loads(CASES.read_text(encoding="utf-8"))
                    if case["category"] == "malformed_recovery")
        settings = ModelSettings(prompt="v5")
        config = {"prompt": "v5", "purpose": "interpret", "approach": "zero_shot", "timeout": 30}

        def fake_http(base_url, endpoint, timeout, payload):
            # Stub provider replies and inspect whether the chat payload includes repair guidance.
            if endpoint == "/api/generate":
                return {"prompt_eval_count": 9}
            self.assertFalse(any("rejected" in message["content"] for message in payload["messages"]))
            return {"message": {"content": json.dumps(case["expected"])}}

        with patch("service_mate.llm._request", side_effect=fake_http) as request:
            first, final = run_case(OllamaInterpreter(settings), case, {**config, "recovery": "plain_retry"})
            self.assertEqual(first["outcome"], "invalid_output")
            self.assertEqual(final["outcome"], "exact")
            self.assertEqual(final["llm_calls"][-1]["purpose"], "repair")
            request.reset_mock()
            final, = run_case(OllamaInterpreter(settings), case, {**config, "recovery": "none"})
            self.assertTrue(final["clarification"])
            request.assert_not_called()

    def test_timeout_does_not_trigger_plan_repair(self):
        # Check that a provider timeout is terminal for the trial and does not start a repair.
        case = json.loads(CASES.read_text(encoding="utf-8"))[0]
        config = {"prompt": "v5", "purpose": "interpret", "approach": "zero_shot",
                  "timeout": 30, "recovery": "repair_with_code"}
        with patch("service_mate.llm._request", side_effect=ModelError("TIMEOUT", "timed out")):
            row, = run_case(OllamaInterpreter(ModelSettings(prompt="v5")), case, config)
        self.assertEqual(row["outcome"], "timeout")
        self.assertTrue(row["terminal"])
        self.assertFalse(row["repair_used"])
        self.assertEqual(row["llm_calls"][0]["status"], "TIMEOUT")

    def test_checks_are_validated_and_stripped_before_business_checks(self):
        # Verify that self-check fields are validated and removed before the plan reaches business validation.
        checks = {"asks_count": 2, "conditions": [], "missing_details": ["area"]}
        plan = {"intents": [{"kind": "outage_lookup", "args": {}}]}
        content, matched = unpack_checks(json.dumps({"checks": checks, **plan}))
        self.assertFalse(matched)
        self.assertEqual(json.loads(content), plan)
        self.assertEqual(parse_plan(content, "Any outage?", KNOWN_AREAS)[0].kind.value, "outage_lookup")
        with self.assertRaises(PlanError) as raised:
            unpack_checks(json.dumps({"checks": {**checks, "asks_count": True}, **plan}))
        self.assertEqual(raised.exception.code, "INVALID_CHECKS")

    def test_normal_and_multi_request_plans_parse(self):
        # Parse both a standalone bill lookup and a plan with a bill lookup dependent on an outage.
        bill = '{"intents":[{"kind":"bill_lookup","args":{}}]}'
        condition = '{"intents":[{"kind":"outage_lookup","args":{"area":"NORTH"}},{"kind":"bill_lookup","args":{},"when":{"after":0,"condition":"outage_active"}}]}'
        bill_plan = parse_plan(bill, "Show my latest bill.", KNOWN_AREAS)
        conditional = parse_plan(condition, "If North has an outage, show my bill.", KNOWN_AREAS)
        self.assertEqual([intent.kind.value for intent in bill_plan], ["bill_lookup"])
        self.assertEqual([intent.kind.value for intent in conditional], ["outage_lookup", "bill_lookup"])

    def test_boolean_reading_triggers_safe_rejection(self):
        # Check that a JSON boolean cannot pass for a numeric meter reading.
        malformed = '{"intents":[{"kind":"reading_submit","args":{"reading_kwh":true}}]}'
        with self.assertRaises(PlanError) as error:
            parse_plan(malformed, "Submit reading 1235.", KNOWN_AREAS)
        self.assertEqual(error.exception.code, "INVALID_ARGUMENT")

    def test_duplicate_key_and_unexpected_key_trigger_repair_codes(self):
        # Check that duplicate keys and unexpected fields produce the specific validation codes used for repair.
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
