from datetime import date
from io import StringIO
import json
from pathlib import Path
import re
from tempfile import TemporaryDirectory
import unittest

from experiments.run_test_plan import main as run_test_plan
from experiments.task4_evidence import scan_customer_values
from service_mate.agent import Agent
from service_mate.audit import AuditLog
from service_mate.db import SCHEMA_VERSION, initialize_db, write_database
from service_mate.intents import Intent, IntentKind, PlanError, parse_plan
from service_mate.llm import ModelResult
from service_mate.memory import MemoryStore, retained_slot_sources
from ui.backend import CustomerSession, UserConversation


DAY = date(2026, 11, 20)
AREAS = frozenset({"NORTH", "EAST", "SOUTH", "WEST"})
RUNTIME = Path(__file__).resolve().parent.parent / "runtime"


class Scripted:
    def __init__(self, kind, args):
        # Store a fixed model result for the privacy scenario.
        self.output = ModelResult(json.dumps({"intents": [{"kind": kind, "args": args}]}))

    def complete(self, text, *, repair_code, timeout):
        # Serve the fixture result for a plain model request.
        return self.output

    def complete_with_context(self, text, *, repair_code, timeout, context):
        # Save the supplied context for inspection and serve the fixture model result.
        self.context = context
        return self.output


class Task4StatePrivacyTests(unittest.TestCase):
    def setUp(self):
        # Prepare a temporary database for the account and session privacy tests.
        RUNTIME.mkdir(exist_ok=True)
        folder = TemporaryDirectory(dir=RUNTIME)
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        self.database = self.folder / "memory.sqlite"
        initialize_db(self.database)

    def agent(self, conn, model=None, customer="C001", session="first"):
        # Build an agent for a specified account and session and return its audit stream for checks.
        stream = StringIO()
        agent = Agent(conn, customer, DAY, model or Scripted("unsupported", {}), AuditLog(stream, session),
                      session_id=session)
        return agent, stream

    def test_grounded_followup_stays_in_customer_and_session_scope(self):
        # Verify that a follow-up can resolve an earlier area only in the original customer session.
        with write_database(self.database) as (conn, _):
            model = Scripted("outage_lookup", {"area": "NORTH"})
            agent, log = self.agent(conn, model)
            self.assertEqual(agent.turn("Check North for an outage.").outcomes, ("OUTAGE_ACTIVE",))
            self.assertEqual(agent.turn("Check that area again.").outcomes, ("OUTAGE_ACTIVE",))
            records = [json.loads(line) for line in log.getvalue().splitlines()]
            accepted = [row for row in records if row.get("code") == "PLAN_ACCEPTED"]
            self.assertEqual([row["grounding"] for row in accepted], [[{"area": "text"}], [{"area": "history"}]])
            self.assertNotIn("NORTH", log.getvalue())
            for customer, session in [("C001", "second"), ("C002", "first")]:
                other, other_log = self.agent(conn, model, customer, session)
                self.assertEqual(other.turn("Check that area again.").outcomes, ("CLARIFICATION_REQUIRED",))
                self.assertIn("UNGROUNDED_ARGUMENT", other_log.getvalue())

    def test_bill_history_is_grounded_and_reading_arguments_stay_text_only(self):
        # Check that bill details may come from retained history while meter-reading arguments must come from the current text.
        sources = retained_slot_sources([{"slots": {"bill_id": "B101", "period": "2026-11"}}], AREAS, None)
        plan = '{"intents":[{"kind":"bill_lookup","args":{"bill_id":"B101"}}]}'
        self.assertEqual(parse_plan(plan, "Show that bill again.", AREAS, memory_sources=sources)[0].grounding,
                         (("bill_id", "history"),))
        with self.assertRaisesRegex(PlanError, "UNGROUNDED_ARGUMENT"):
            parse_plan(plan, "Show that bill again.", AREAS)
        with self.assertRaisesRegex(PlanError, "UNGROUNDED_ARGUMENT"):
            parse_plan('{"intents":[{"kind":"reading_submit","args":{"reading_kwh":1235}}]}',
                       "Submit that reading.", AREAS, memory_sources={"reading_kwh": {"1235": "history"}})

    def test_changed_and_forgotten_values_are_scrubbed_from_every_owned_column(self):
        # Scan the customer's stored records for stale values after replacement and forgetting.
        with write_database(self.database) as (conn, _):
            agent, stream = self.agent(conn)
            agent.turn("Remember West as my preferred area.")
            agent.turn("yes")
            agent.turn("Check outage in West.", plan=(Intent(IntentKind.OUTAGE, area="WEST"),))
            # Identical area on another customer must be left alone.
            MemoryStore(conn, "C002", "other").record_turn(1, DAY, "outage", slots={"area": "WEST"})
            agent.turn("Remember East as my preferred area.")
            self.assertEqual(agent.turn("yes").outcomes, ("MEMORY_SAVED",))
            self.assertEqual(scan_customer_values(conn, "C001", ("WEST",))[0], set())
            self.assertNotIn("WEST", json.dumps(agent._memory_context("Any outage?")))
            self.assertNotIn("WEST", agent.memory.summary())
            self.assertTrue(scan_customer_values(conn, "C002", ("WEST",))[0])
            agent.turn("Any outage?")
            self.assertEqual(agent.turn("forget preferred area").outcomes, ("MEMORY_CONSENT_REQUIRED",))
            self.assertEqual(agent.memory.get_preference("preferred_area"), "EAST")
            self.assertEqual(agent.turn("yes").outcomes, ("MEMORY_DELETED",))
            self.assertIsNone(agent.memory.get_preference("preferred_area"))
            self.assertEqual(scan_customer_values(conn, "C001", ("EAST",))[0], set())
            self.assertEqual(agent.tool_outputs, [])
            self.assertNotIn("EAST", json.dumps(agent._memory_context("Any outage?")))
            scrub = [row for row in map(json.loads, stream.getvalue().splitlines()) if row.get("code") == "MEMORY_SCRUBBED"]
            self.assertEqual(len(scrub), 2)
            self.assertNotIn("WEST", stream.getvalue())
            self.assertNotIn("EAST", stream.getvalue())

    def test_structured_memory_paraphrases_use_consent(self):
        # Verify that structured paraphrases around saving or removing preferences still go through consent.
        paraphrases = [
            ("Please forget my area", {"action": "forget", "key": "preferred_area"}),
            ("Don't remember my outage area any more", {"action": "forget", "key": "preferred_area"}),
            ("Remove all my preferences please", {"action": "forget"}),
            ("What do you know about me?", {"action": "recall"}),
            ("List my saved preferences", {"action": "recall"}),
            ("Which service request was my most recent?", {"action": "last_service"}),
            ("Remember I like short answers", {"action": "save", "key": "reply_style", "value": "BRIEF"}),
            ("Please save West as the area I prefer", {"action": "save", "key": "preferred_area", "value": "WEST"}),
        ]
        expected = {"forget": "MEMORY_CONSENT_REQUIRED", "recall": "MEMORY_RECALL",
                    "last_service": "MEMORY_UNKNOWN", "save": "MEMORY_CONSENT_REQUIRED"}
        with write_database(self.database) as (conn, _):
            for text, args in paraphrases:
                with self.subTest(text=text):
                    agent, _ = self.agent(conn, Scripted("memory", args))
                    self.assertEqual(agent.turn(text).outcomes, (expected[args["action"]],))
                    self.assertEqual(agent.memory.preferences(), {})
                    if args["action"] in {"save", "forget"}:
                        self.assertEqual(agent.turn("no").outcomes, ("MEMORY_DECLINED",))

    def test_other_customer_context_summary_and_service_history_are_empty(self):
        # Inspect the other account's model context and verify that it contains none of the original account's history or preferences.
        with write_database(self.database) as (conn, _):
            owner, _ = self.agent(conn)
            owner.turn("Remember West as my preferred area.")
            owner.turn("yes")
            owner.turn("Submit reading 1235.")
            owner.turn("yes")
            model = Scripted("outage_lookup", {})
            guest, log = self.agent(conn, model, "C002")
            guest.turn("Any outage?")
            self.assertEqual(model.context["saved_preferences"], {})
            self.assertEqual(model.context["long_term"], [])
            self.assertEqual(model.context["history"], [])
            summary = guest.turn("What do you remember about me?").text
            self.assertIn("0 reading receipts", summary)
            self.assertNotIn("WEST", summary)
            self.assertEqual(guest.turn("What was my last service request?").outcomes, ("MEMORY_UNKNOWN",))
            self.assertNotIn("WEST", log.getvalue())

    def test_ui_drops_forgotten_preference_from_transcript_and_context(self):
        # Check that forgetting a preference clears stale values from the active UI transcript and context.
        session = CustomerSession(self.database, self.folder / "audit", "C001", DAY, failure_rate=0.0)
        session.turn("Remember West as my preferred area.")
        session.turn("yes", approval=session.account_view().approval_target)
        session.turn("Check West for an outage.", plan=(Intent(IntentKind.OUTAGE, area="WEST"),))
        session.turn("forget preferred area")
        reply = session.turn("yes", approval=session.account_view().approval_target)
        self.assertEqual(reply.outcomes, ("MEMORY_DELETED",))
        self.assertNotIn("WEST", repr(session.transcript))
        self.assertEqual(session._tool_outputs, [])
        self.assertIsNone(session.account_view().preference_proposal)

    def test_other_ui_session_invalidates_cached_preference_after_forget(self):
        # Check that a separate UI session clears cached context when it observes the shared privacy revision.
        logs = self.folder / "audit"
        first = CustomerSession(self.database, logs, "C001", DAY, failure_rate=0.0)
        first.turn("Remember West as my preferred area.")
        first.turn("yes", approval=first.account_view().approval_target)
        other = UserConversation(CustomerSession(self.database, logs, "C001", DAY, failure_rate=0.0))
        other.turn("What do you remember about me?")
        self.assertIn("WEST", repr(other.messages))
        first.turn("forget preferred area")
        first.turn("yes", approval=first.account_view().approval_target)
        other.service.account_view()
        other.synchronize_transcript()
        self.assertEqual(other.messages, [])
        self.assertEqual(other.service.transcript, [])
        self.assertIsNone(other.service.account_view().preference_proposal)

    def test_migration_preserves_existing_v4_turns(self):
        # Check that upgrading a version 4 database preserves its existing conversation turns.
        with write_database(self.database) as (conn, _):
            conn.execute("ALTER TABLE conversation_turns DROP COLUMN slots_json")
            conn.execute("ALTER TABLE customers DROP COLUMN memory_revision")
            conn.execute("PRAGMA user_version = 4")
            conn.execute("""INSERT INTO conversation_turns
                         (customer_id, session_id, turn_index, session_date, summary_code, outcomes)
                         VALUES ('C001', 'old', 1, '2026-11-20', 'outage', 'OUTAGE_ACTIVE')""")
        with write_database(self.database) as (conn, _):
            row, = MemoryStore(conn, "C001", "old").short_history()
            self.assertEqual((row["summary_code"], row["slots"]), ("outage", {}))
            self.assertEqual(conn.execute("PRAGMA user_version").fetchone()[0], SCHEMA_VERSION)

    def test_dated_p01_audit_omits_preference_data_and_customer_ids(self):
        # Check that the dated preference scenario records neither raw preference values nor customer IDs in its audit trail.
        out = self.folder / "plan"
        self.assertEqual(run_test_plan(["--interpreter", "scripted", "--ids", "P01", "--out-dir", str(out)]), 0)
        data = (out / "audit" / "P01.jsonl").read_text(encoding="utf-8")
        self.assertIsNone(re.search(r"(?<![A-Z0-9])(?:NORTH|EAST|C001)(?![A-Z0-9])", data, re.I))
        events = [json.loads(line) for line in data.splitlines()]
        starts = [row for row in events if row["event"] == "session_started"]
        self.assertEqual(len({row["session_date"] for row in starts}), 3)
        snapshots = [row for row in events if row["event"] == "state_snapshot"]
        self.assertEqual(len(snapshots), sum(row["event"] == "reply" for row in events))
        self.assertTrue(any(row["preference_key"] == "preferred_area" for row in snapshots))
        self.assertTrue(all("preference_value" not in row for row in snapshots))


if __name__ == "__main__":
    unittest.main()
