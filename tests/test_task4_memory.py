"""Task 4 durable memory, consent, privacy and short-history tests."""

from datetime import date
from pathlib import Path
import sqlite3
import tempfile
import unittest

from service_mate.agent import Agent
from service_mate.audit import AuditLog
from service_mate.db import initialize_db, write_database
from service_mate.llm import ModelResult
from service_mate.memory import MemoryStore


DAY = date(2026, 11, 20)


class ScriptedInterpreter:
    prompt_hash = "memory-test"

    def __init__(self, *outputs):
        self.outputs = iter(outputs)

    def complete(self, text, *, repair_code, timeout):
        return ModelResult(next(self.outputs), input_tokens=20, output_tokens=10)


class MemoryStoreTests(unittest.TestCase):
    def setUp(self):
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
        return MemoryStore(self.connection, customer, session)

    def test_preference_requires_consent_and_can_be_replaced(self):
        memory = self.memory()
        memory.propose_preference("preferred_area", "NORTH", DAY)
        self.assertIsNone(memory.get_preference("preferred_area"))

        self.assertEqual(memory.approve_pending(), "NORTH")
        self.assertEqual(memory.get_preference("preferred_area"), "NORTH")

        memory.propose_preference("preferred_area", "EAST", date(2026, 11, 21))
        self.assertEqual(memory.approve_pending(), "EAST")
        self.assertEqual(memory.get_preference("preferred_area"), "EAST")

    def test_declined_preference_is_not_saved(self):
        memory = self.memory()
        memory.propose_preference("reply_style", "BRIEF", DAY)
        memory.decline_pending()
        self.assertIsNone(memory.get_preference("reply_style"))

    def test_forget_removes_preference_everywhere_for_customer(self):
        memory = self.memory()
        memory.propose_preference("preferred_area", "NORTH", DAY)
        memory.approve_pending()
        memory.forget_preference("preferred_area")
        self.assertIsNone(memory.get_preference("preferred_area"))

    def test_preferences_are_separated_by_customer(self):
        c001 = self.memory("C001", "session-a")
        c002 = self.memory("C002", "session-b")
        c001.propose_preference("preferred_area", "NORTH", DAY)
        c001.approve_pending()

        self.assertEqual(c001.get_preference("preferred_area"), "NORTH")
        self.assertIsNone(c002.get_preference("preferred_area"))

    def test_short_history_supports_recency_and_relevance_policies(self):
        memory = self.memory()
        memory.record_turn(1, DAY, "bill_lookup", ("BILL_FOUND",))
        memory.record_turn(2, DAY, "outage", ("OUTAGE_ACTIVE",))
        memory.record_turn(3, DAY, "meter_reading", ("READING_SUBMITTED",))

        recency = memory.short_history(limit=2, policy="recency")
        relevance = memory.short_history(limit=2, policy="relevance")

        self.assertEqual([row["summary_code"] for row in recency], ["outage", "meter_reading"])
        self.assertEqual(relevance[0]["summary_code"], "outage")


class MemoryAgentTests(unittest.TestCase):
    def setUp(self):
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
        import io
        return Agent(
            self.connection, "C001", DAY,
            ScriptedInterpreter('{"intents":[{"kind":"unsupported","args":{}}]}'),
            AuditLog(io.StringIO(), "memory-agent-test"),
            session_id="memory-agent-session",
        )

    def test_agent_memory_recall_and_delete(self):
        agent = self.agent()
        proposed = agent.turn("Remember North as preferred area")
        self.assertEqual(proposed.outcomes, ("MEMORY_CONSENT_REQUIRED",))

        saved = agent.turn("yes")
        self.assertEqual(saved.outcomes, ("MEMORY_SAVED",))

        recall = agent.turn("What do you remember about me?")
        self.assertIn("NORTH", recall.text)

        deleted = agent.turn("forget preferred area")
        self.assertEqual(deleted.outcomes, ("MEMORY_DELETED",))

        recall = agent.turn("What do you remember about me?")
        self.assertIn("do not remember", recall.text)


if __name__ == "__main__":
    unittest.main()
