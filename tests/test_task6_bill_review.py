from datetime import date
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from service_mate.agent import Agent
from service_mate.audit import AuditLog
from service_mate.chat import OfflineInterpreter
from service_mate.db import initialize_db, write_database
from service_mate.intents import IntentKind, PlanError, parse_plan
from service_mate.llm import ModelResult, ModelSettings
from service_mate.memory import MemoryStore


DAY = date(2026, 11, 20)
CLAIM = "My bill B101 is missing 42 kWh."
PLAN = '{"intents":[{"kind":"bill_review","args":{"bill_id":"B101","claimed_units":42}}]}'
RUNTIME = Path(__file__).resolve().parent.parent / "runtime"


class ScriptedReview:
    settings = ModelSettings(prompt="v5")

    def complete(self, text, *, repair_code, timeout):
        # Supply the structured bill review plan used in the agent test.
        return ModelResult(PLAN)


class BillReviewTask6Tests(unittest.TestCase):
    def setUp(self):
        # Seed a separate database for each bill review feature test.
        RUNTIME.mkdir(exist_ok=True)
        folder = TemporaryDirectory(dir=RUNTIME)
        self.addCleanup(folder.cleanup)
        self.database = Path(folder.name) / "reviews.sqlite"
        initialize_db(self.database)

    def test_grounded_claim_rejects_invented_usage(self):
        # Check that a review claim accepts usage stated by the customer and rejects an invented amount.
        plan, = parse_plan(PLAN, CLAIM, frozenset())
        self.assertEqual((plan.kind, plan.bill_id, plan.claimed_units), (IntentKind.BILL_REVIEW, "B101", 42))
        with self.assertRaisesRegex(PlanError, "UNGROUNDED_ARGUMENT"):
            parse_plan(PLAN, "My bill B101 is missing 23 kWh.", frozenset())

    def test_confirmed_review_is_idempotent_and_retrievable_only_by_owner(self):
        # Verify that explicit approval produces one review and only its owner can retrieve it.
        with write_database(self.database) as (conn, _):
            stream = StringIO()
            agent = Agent(conn, "C001", DAY, ScriptedReview(), AuditLog(stream, "reviews"))
            self.assertEqual(agent.turn(CLAIM, force_model=True).outcomes, ("REVIEW_CONFIRMATION_REQUIRED",))
            self.assertEqual(agent.turn("yes please").outcomes, ("REVIEW_CONFIRMATION_REQUIRED",))
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM service_requests").fetchone()[0], 0)
            result = agent.turn("yes")
            self.assertEqual(result.outcomes, ("REVIEW_FILED",))
            self.assertEqual(agent.turn("yes").outcomes, ("REVIEW_ALREADY_FILED",))
            number = result.steps[0].data.reference
            self.assertEqual(agent.turn("Check status of " + number).outcomes, ("REVIEW_OPEN",))
            other = Agent(conn, "C002", DAY, OfflineInterpreter(), AuditLog(StringIO(), "other-review"))
            self.assertEqual(other.turn("Check status of " + number).outcomes, ("REVIEW_NOT_FOUND",))
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM service_requests").fetchone()[0], 1)
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM service_episodes WHERE kind = 'BILL_REVIEW'").fetchone()[0], 1)
            own = MemoryStore(conn, "C001", "later").retrieve(["bill_review"], DAY, 4, 512)
            foreign = MemoryStore(conn, "C002", "later").retrieve(["bill_review"], DAY, 4, 512)
            self.assertTrue(any(row.get("review_available") for row in own))
            self.assertFalse(any(row.get("review_available") for row in foreign))
            self.assertNotIn(CLAIM, stream.getvalue())
            self.assertNotIn(number, stream.getvalue())
            attempt_tools = {row["tool"] for row in map(json.loads, stream.getvalue().splitlines())
                             if row["event"] == "tool_attempt"}
            self.assertEqual(attempt_tools, {"get_bill", "file_bill_review", "get_bill_review"})

    def test_feature_off_maps_structured_and_direct_requests_to_unsupported(self):
        # Check that disabling reviews makes both model and direct requests unsupported without saving a review.
        with write_database(self.database) as (conn, _):
            agent = Agent(conn, "C001", DAY, ScriptedReview(), AuditLog(StringIO(), "off"), bill_review_enabled=False)
            self.assertEqual(agent.turn(CLAIM, force_model=True).outcomes, ("UNSUPPORTED",))
            self.assertEqual(agent.turn(CLAIM).outcomes, ("UNSUPPORTED",))
            self.assertFalse(agent.reviews.pending)
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM service_requests").fetchone()[0], 0)


if __name__ == "__main__":
    unittest.main()
