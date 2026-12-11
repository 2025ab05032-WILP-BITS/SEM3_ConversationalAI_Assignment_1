"""Verify the token-count optimisation with an audited fake provider."""

from dataclasses import replace
import unittest
from unittest.mock import patch

from service_mate.llm import ModelError, ModelSettings, OllamaInterpreter


class TokenCountCacheTests(unittest.TestCase):
    def test_cache_reuses_measurements_without_changing_trim_or_chat_payload(self):
        # Verify that caching reduces token measurement calls while preserving the trimmed prompt and chat payload.
        events = []
        chats = []

        def fake_http(base_url, endpoint, timeout, payload):
            # Provide deterministic token counts and a valid bill lookup plan to both model clients.
            if endpoint == "/api/generate":
                return {"prompt_eval_count": len(payload["prompt"]) // 9}
            chats.append(payload)
            return {"message": {"content": '{"intents":[{"kind":"bill_lookup","args":{}}]}'},
                    "prompt_eval_count": 100, "eval_count": 12}

        settings = ModelSettings(prompt="v5", context_tokens=768, reply_tokens=128)
        context = {"history": [{"turn_index": index, "summary": "Synthetic history " * 55} for index in range(7)]}
        text = "Show my latest bill."
        baseline_model = OllamaInterpreter(settings, events.append)
        cached_model = OllamaInterpreter(replace(settings, token_count_cache=True), events.append)
        with patch("service_mate.llm._request", side_effect=fake_http):
            baseline = baseline_model.complete_with_context(text, repair_code=None, timeout=5, context=context)
            baseline_count = sum(event["purpose"] == "token_count" for event in events)
            events.clear()
            cold = cached_model.complete_with_context(text, repair_code=None, timeout=5, context=context)
            cold_count = sum(event["purpose"] == "token_count" for event in events)
            events.clear()
            warm = cached_model.complete_with_context(text, repair_code=None, timeout=5, context=context)
        self.assertGreater(baseline.trimmed_parts["history_count"], 0)
        self.assertEqual(baseline, cold)
        self.assertEqual(cold, warm)
        self.assertEqual(chats, [chats[0]] * 3)
        self.assertLess(cold_count, baseline_count)
        self.assertEqual([event["purpose"] for event in events], ["interpret"])
        self.assertLessEqual(warm.input_tokens, settings.context_tokens - settings.reply_tokens)

    def test_budget_excess_fails_before_plan_can_be_consumed(self):
        # Verify that an over-budget model reply is rejected before a caller can consume its plan.
        settings = ModelSettings(prompt="v5", context_tokens=768, reply_tokens=128, token_count_cache=True)
        interpreter = OllamaInterpreter(settings)

        def fake_http(base_url, endpoint, timeout, payload):
            # Return small estimates and then report actual prompt usage beyond the available budget.
            if endpoint == "/api/generate":
                return {"prompt_eval_count": 1}
            return {"message": {"content": "{}"}, "prompt_eval_count": 641}

        with patch("service_mate.llm._request", side_effect=fake_http):
            with self.assertRaisesRegex(ModelError, "available input token budget"):
                interpreter.complete_with_context("Show my bill.", repair_code=None, timeout=5, context={})
