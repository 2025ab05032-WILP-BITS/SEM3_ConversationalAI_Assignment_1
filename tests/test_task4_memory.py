"""Task 4 durable memory, consent, privacy and short-history tests."""

from contextlib import contextmanager
from datetime import date
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

from service_mate.agent import Agent
from service_mate.audit import AuditLog
from service_mate.db import initialize_db, open_db, write_database
from service_mate.intents import Intent, IntentKind
from service_mate.llm import ModelError, ModelResult, ModelSettings, OllamaInterpreter, trim_prompt_parts
from service_mate.memory import FIRST_SERVICE_QUESTION, FIRST_SERVICE_WINDOW, MemoryStore
from ui.backend import CustomerSession, compare_history, measure_history


DAY = date(2026, 11, 20)


class ScriptedInterpreter:
    prompt_hash = "memory-test"

    def __init__(self, *outputs):
        # Queue the model responses needed by the memory scenarios.
        self.outputs = iter(outputs)

    def complete(self, text, *, repair_code, timeout):
        # Return the next scripted plan along with fixed token usage.
        return ModelResult(next(self.outputs), input_tokens=20, output_tokens=10)


class MemoryStoreTests(unittest.TestCase):
    def setUp(self):
        # Seed a temporary database for the memory store tests.
        root = Path(__file__).resolve().parents[1] / "runtime"
        root.mkdir(exist_ok=True)
        temporary = tempfile.TemporaryDirectory(prefix="task4-test-", dir=root)
        self.folder = Path(temporary.name)
        self.addCleanup(temporary.cleanup)
        self.db = self.folder / "memory.sqlite"
        initialize_db(self.db)
        context = write_database(self.db)
        self.connection, _ = context.__enter__()
        self.addCleanup(context.__exit__, None, None, None)

    def memory(self, customer="C001", session="session-a"):
        # Open memory for the requested customer and session against the fixture database.
        return MemoryStore(self.connection, customer, session)

    def test_preference_requires_consent_and_can_be_replaced(self):
        # Check that a proposed preference needs consent and can later be replaced with a new approved value.
        memory = self.memory()
        memory.propose_preference("preferred_area", "NORTH", DAY)
        self.assertIsNone(memory.get_preference("preferred_area"))
        self.assertEqual(self.connection.execute("SELECT count(*) FROM pending_preferences").fetchone()[0], 0)
        self.assertEqual(self.connection.execute("SELECT count(*) FROM customer_preferences").fetchone()[0], 0)

        self.assertEqual(memory.approve_pending(), "NORTH")
        self.assertEqual(memory.get_preference("preferred_area"), "NORTH")

        memory.propose_preference("preferred_area", "EAST", date(2026, 11, 21))
        self.assertEqual(memory.approve_pending(), "EAST")
        self.assertEqual(memory.get_preference("preferred_area"), "EAST")

    def test_declined_preference_is_not_saved(self):
        # Verify that declining the proposal leaves no saved preference.
        memory = self.memory()
        memory.propose_preference("reply_style", "BRIEF", DAY)
        memory.decline_pending()
        self.assertIsNone(memory.get_preference("reply_style"))

    def test_forget_removes_preference_everywhere_for_customer(self):
        # Verify that forgetting clears the stored preference and related context for the customer.
        memory = self.memory()
        memory.propose_preference("preferred_area", "NORTH", DAY)
        memory.approve_pending()
        memory.forget_preference("preferred_area")
        self.assertIsNone(memory.get_preference("preferred_area"))

    def test_preferences_are_separated_by_customer(self):
        # Check that a preference saved for one account is absent from the other account.
        c001 = self.memory("C001", "session-a")
        c002 = self.memory("C002", "session-b")
        c001.propose_preference("preferred_area", "NORTH", DAY)
        c001.approve_pending()

        self.assertEqual(c001.get_preference("preferred_area"), "NORTH")
        self.assertIsNone(c002.get_preference("preferred_area"))

    def test_short_history_supports_recency_and_relevance_policies(self):
        # Check that the same conversation yields different retained turns under recency and relevance.
        memory = self.memory()
        memory.record_turn(1, DAY, "bill_lookup", ("BILL_FOUND",))
        memory.record_turn(2, DAY, "outage", ("OUTAGE_ACTIVE",))
        memory.record_turn(3, DAY, "meter_reading", ("READING_SUBMITTED",))
        self.memory(session="other-session").record_turn(
            10, DAY, "outage", ("OUTAGE_ACTIVE",),
        )
        self.memory("C002", "other-customer").record_turn(
            11, DAY, "outage", ("OUTAGE_ACTIVE",),
        )

        recency = memory.short_history(limit=2, policy="recency")
        relevance = memory.short_history(limit=2, policy="relevance")

        self.assertEqual([row["summary_code"] for row in recency], ["outage", "meter_reading"])
        self.assertEqual([row["turn_index"] for row in relevance], [2, 3])

    def test_comparison_rejects_later_duplicate_and_measures_each_window(self):
        # Check that a later duplicate cannot substitute for the first service and that each window is measured separately.
        session = CustomerSession(self.db, self.folder, "C001", DAY, failure_rate=0.0)
        memory = self.memory(session=session.session_id)
        sequence = ("bill_lookup", "outage", "outage", "outage", "bill_lookup", "outage")
        for turn_index, service in enumerate(sequence, 1):
            memory.record_turn(turn_index, DAY, service)

        for limit in (4, 5):
            for window in compare_history(session, limit).values():
                if limit == 5:
                    self.assertIn(5, [row["turn_index"] for row in window.entries])
                self.assertIsNone(window.first_service)

        windows = compare_history(session, FIRST_SERVICE_WINDOW)
        with patch("service_mate.llm._request", side_effect=[
            {"prompt_eval_count": 145}, {"prompt_eval_count": 147},
        ]) as request:
            for window, expected in zip(windows.values(), (145, 147)):
                self.assertEqual(window.first_service, "bill_lookup")
                self.assertEqual(window.input_tokens(session.settings), expected)
            for call, window in zip(request.call_args_list, windows.values()):
                _, endpoint, _, payload = call.args
                self.assertEqual(endpoint, "/api/generate")
                self.assertEqual(payload["model"], session.settings.model)
                self.assertTrue(payload["raw"])
                self.assertEqual(json.loads(payload["prompt"]), window.entries)

    def test_relevance_can_retain_an_early_outage_that_recency_evicts(self):
        # Check that relevance retains an early outage that falls out of the recency window.
        session = CustomerSession(self.db, self.folder, "C001", DAY, failure_rate=0.0)
        memory = self.memory(session=session.session_id)
        memory.record_turn(1, DAY, "outage")
        memory.record_turn(2, DAY, "bill_lookup")
        memory.record_turn(3, DAY, "bill_lookup")

        windows = compare_history(session, 2)
        self.assertIsNone(windows["recency"].first_service)
        self.assertEqual(windows["relevance"].first_service, "outage")
        self.assertEqual([row["turn_index"] for row in windows["recency"].omitted], [1])
        self.assertEqual([row["turn_index"] for row in windows["relevance"].omitted], [2])

    def test_comparison_and_account_history_are_session_and_customer_scoped(self):
        # Verify that the history comparison and account view isolate turns by customer and session.
        session = CustomerSession(self.db, self.folder, "C001", DAY, failure_rate=0.0)
        self.memory(session=session.session_id).record_turn(1, DAY, "bill_lookup", ("BILL_FOUND",))
        self.memory(session="same-customer").record_turn(2, DAY, "outage", ("OUTAGE_ACTIVE",))
        self.memory("C002", session.session_id).record_turn(3, DAY, "outage", ("OUTAGE_ACTIVE",))

        for window in compare_history(session, 0).values():
            self.assertEqual(window.entries, [])
            self.assertEqual([row["turn_index"] for row in window.omitted], [1])
            self.assertIsNone(window.first_service)
        self.assertEqual([row["summary_code"] for row in session.account_view().history], ["bill_lookup"])

    def test_recall_evaluation_works_with_sqlite_closed(self):
        # Verify that recall evaluation uses retained data after the database connection closes.
        session = CustomerSession(self.db, self.folder, "C001", DAY, failure_rate=0.0)
        memory = self.memory(session=session.session_id)
        memory.record_turn(1, DAY, "outage", ("OUTAGE_ACTIVE",))
        memory.record_turn(2, DAY, "bill_lookup", ("BILL_FOUND",))
        connections = []

        @contextmanager
        def track_connection(path):
            # Capture the database connection so the test can check that recall evaluation closes it.
            with open_db(path) as connection:
                connections.append(connection)
                yield connection

        with patch("ui.backend.open_db", track_connection):
            windows = compare_history(session, 1)
        self.assertEqual(len(connections), 1)
        with self.assertRaises(sqlite3.ProgrammingError):
            connections[0].execute("SELECT 1")

        with (patch("ui.backend.open_db", side_effect=AssertionError("Recall reopened SQLite")),
              patch.object(MemoryStore, "short_history", side_effect=AssertionError("Recall reread history")),
              patch("service_mate.llm._request", side_effect=[
                  ModelError("UNREACHABLE", "Offline"), {"prompt_eval_count": 37},
              ])):
            records = measure_history(session, 1, windows)

        recency, relevance = records
        self.assertIsNone(recency["first_service"])
        self.assertIsNone(recency["history_input_tokens"])
        self.assertEqual(recency["token_count_error"], "UNREACHABLE")
        self.assertEqual(relevance["first_service"], "outage")
        self.assertEqual(relevance["history_input_tokens"], 37)
        self.assertIsNone(relevance["token_count_error"])

    def test_recall_requires_all_turns_before_the_first_retained_service(self):
        # Check that first-service recall only succeeds when the earlier turns establish that it came first.
        session = CustomerSession(self.db, self.folder, "C001", DAY, failure_rate=0.0)
        memory = self.memory(session=session.session_id)
        memory.record_turn(1, DAY, "conversation")
        memory.record_turn(3, DAY, "bill_lookup")

        for window in compare_history(session, 3).values():
            self.assertIsNone(window.first_service)

        memory.record_turn(2, DAY, "conversation")
        for window in compare_history(session, 3).values():
            self.assertEqual(window.first_service, "bill_lookup")


class MemoryAgentTests(unittest.TestCase):
    def setUp(self):
        # Seed the database used by the agent memory tests.
        root = Path(__file__).resolve().parents[1] / "runtime"
        root.mkdir(exist_ok=True)
        temporary = tempfile.TemporaryDirectory(prefix="task4-agent-", dir=root)
        self.folder = Path(temporary.name)
        self.addCleanup(temporary.cleanup)
        self.db = self.folder / "memory-agent.sqlite"
        initialize_db(self.db)
        context = write_database(self.db)
        self.connection, _ = context.__enter__()
        self.addCleanup(context.__exit__, None, None, None)

    def agent(self):
        # Build an agent for the selected session and audit stream using a fixed unsupported plan.
        import io
        return Agent(
            self.connection, "C001", DAY,
            ScriptedInterpreter('{"intents":[{"kind":"unsupported","args":{}}]}'),
            AuditLog(io.StringIO(), "memory-agent-test"),
            session_id="memory-agent-session",
        )

    def test_live_first_service_uses_the_retained_recency_window(self):
        # Verify that first-service recall succeeds only while the relevant turn remains in the recency window.
        agent = self.agent()
        bill = Intent(IntentKind.BILL)
        outage = Intent(IntentKind.OUTAGE, area="NORTH")
        agent.turn("Show my bill.", plan=(bill,))
        for _ in range(FIRST_SERVICE_WINDOW - 2):
            agent.turn("Check North for an outage.", plan=(outage,))
        agent.turn("Show my bill again.", plan=(bill,))

        recalled = agent.turn(FIRST_SERVICE_QUESTION)
        self.assertEqual(recalled.outcomes, ("MEMORY_RECALL",))
        self.assertIn("bill lookup", recalled.text)
        self.assertEqual(agent.turn(FIRST_SERVICE_QUESTION).outcomes, ("MEMORY_UNKNOWN",))

    def test_live_short_term_recall_ignores_other_sessions(self):
        # Check that another session's turns are unavailable to short-term recall while account-level recall can use them.
        agent = self.agent()
        prior = MemoryStore(self.connection, "C001", "prior-session")
        prior.record_turn(1, DAY, "bill_lookup", ("BILL_FOUND",))
        self.assertEqual(agent.turn(FIRST_SERVICE_QUESTION).outcomes, ("MEMORY_UNKNOWN",))
        self.assertEqual(agent.turn("What was my last service request this session?").outcomes, ("MEMORY_UNKNOWN",))
        self.assertIn("bill lookup", agent.turn("What was my last service request?").text)

    def test_agent_memory_recall_and_delete(self):
        # Walk through saving, recalling, and forgetting a preference while keeping the operational summary.
        agent = self.agent()
        proposed = agent.turn("Remember North as preferred area")
        self.assertEqual(proposed.outcomes, ("MEMORY_CONSENT_REQUIRED",))

        saved = agent.turn("yes")
        self.assertEqual(saved.outcomes, ("MEMORY_SAVED",))

        recall = agent.turn("What do you remember about me?")
        self.assertIn("NORTH", recall.text)

        self.assertEqual(agent.turn("forget preferred area").outcomes, ("MEMORY_CONSENT_REQUIRED",))
        deleted = agent.turn("yes")
        self.assertEqual(deleted.outcomes, ("MEMORY_DELETED",))

        recall = agent.turn("What do you remember about me?")
        self.assertIn("do not remember", recall.text)
        self.assertIn("Operational history contains", recall.text)

    def test_preference_proposal_and_value_never_enter_audit_log(self):
        # Check that the audit omits the preference proposal and its value even while consent is pending.
        import io
        output = io.StringIO()
        agent = Agent(self.connection, "C001", DAY,
                      ScriptedInterpreter('{"intents":[{"kind":"unsupported","args":{}}]}'),
                      AuditLog(output, "privacy-test"), session_id="privacy-test")
        agent.turn("Remember North as my preferred outage area")
        self.assertNotIn("NORTH", output.getvalue().upper())
        self.assertNotIn("C001", output.getvalue())
        self.assertEqual(self.connection.execute("SELECT count(*) FROM pending_preferences").fetchone()[0], 0)


class PromptTrimmingTests(unittest.TestCase):
    def test_model_prompt_contains_and_accounts_for_all_context_parts(self):
        # Check that the prompt sent to the model includes each context part and reports its token use.
        interpreter = OllamaInterpreter(ModelSettings())
        context = {
            "history": [{"turn_index": 2, "summary_code": "outage", "outcomes": ["OUTAGE_ACTIVE"]}],
            "saved_preferences": {"preferred_area": "NORTH"},
            "tool_outputs": [{"index": 0, "tool": "get_outage", "result": "Active outage"}],
        }
        with (patch("service_mate.llm.measure_prompt_tokens",
                    side_effect=lambda settings, prompt, timeout=120: (len(prompt.encode()) + 3) // 4),
              patch("service_mate.llm._request", return_value={
                  "message": {"content": '{"intents":[{"kind":"outage_lookup","args":{}}]}'},
                  "prompt_eval_count": 300, "eval_count": 20,
              }) as request):
            result = interpreter.complete_with_context("Any outage?", repair_code=None,
                                                       timeout=10, context=context)
        payload = request.call_args.args[3]
        self.assertEqual(payload["options"]["num_ctx"], 8192)
        self.assertEqual(payload["options"]["num_predict"], 512)
        self.assertEqual(payload["messages"][-1], {"role": "user", "content": "Any outage?"})
        context_prompt = payload["messages"][1]["content"]
        for value in ("history", "saved_preferences", "tool_outputs", "NORTH", "Active outage"):
            self.assertIn(value, context_prompt)
        self.assertIn("history", result.prompt_parts)
        self.assertEqual(result.input_tokens, 300)

    def test_overflow_trims_old_history_before_tools_and_protects_current_turn_and_preferences(self):
        # Verify that trimming evicts old history before tools and keeps the current turn and saved preferences.
        token_counter = lambda text: (len(text.encode("utf-8")) + 3) // 4
        parts = {
            "system_rules": "protect account scope and confirmation rules" * 3,
            "history": [{"turn_index": index, "text": "ordinary detail " * 25} for index in range(1, 5)],
            "saved_preferences": {"preferred_area": "NORTH"},
            "tool_outputs": [{"tool": "get_outage", "result": "service result " * 20} for _ in range(2)],
            "current_turn": "Check North outage now",
        }
        retained, dropped = trim_prompt_parts(parts, token_counter, 300, policy="oldest")
        baseline, baseline_dropped = trim_prompt_parts(parts, token_counter, 300, baseline=True)
        self.assertLess(token_counter(json.dumps(retained, separators=(",", ":"))), 300)
        self.assertTrue(retained["system_rules"])
        self.assertEqual(retained["saved_preferences"], parts["saved_preferences"])
        self.assertEqual(retained["current_turn"], parts["current_turn"])
        self.assertTrue(dropped["history"])
        self.assertGreater(baseline_dropped["blind_truncated_chars"], 0)
        self.assertNotIn("saved_preferences", baseline["blind_truncated"])


if __name__ == "__main__":
    unittest.main()
