"""Regression checks for bill review consent, durability, and customer scope."""

from contextlib import closing, redirect_stdout
from datetime import timedelta
from io import BytesIO, StringIO
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from service_mate.__main__ import main
from service_mate.bill_review import BillReviewConversation
from service_mate.llm import ModelSettings
from service_mate.db import open_db
from ui.backend import CustomerSession, DEMO_ACCOUNT, DEMO_DATE, UserConversation, demo_accounts, import_snapshot


ISSUE = "My November bill looks wrong. You missed 42 units."


class BillReviewTests(unittest.TestCase):
    def setUp(self):
        # Import a fresh billing snapshot and open a review conversation for each test.
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.database = self.root / "billing.sqlite"
        import_snapshot(self.database)
        self.conversation = self.new_conversation()

    def new_conversation(self, customer=DEMO_ACCOUNT, day=DEMO_DATE):
        # Open a review session against the same snapshot for the specified customer.
        return BillReviewConversation(self.database, customer, day, self.root / "audit")

    def file_review(self):
        # Complete the missing-usage flow and return the filing reply.
        self.conversation.turn(ISSUE)
        self.conversation.turn("It’s the amount missing.")
        return self.conversation.turn("Yes, please.")

    def test_missing_usage_needs_clarification_and_affirmative_confirmation(self):
        # Require the customer to distinguish missing usage from a meter reading and approve the completed draft.
        self.assertIn("reading shown on your meter", self.conversation.turn(ISSUE))
        self.assertIn("amount missing", self.conversation.turn("Yes, please."))
        self.assertIn("Should I submit it?", self.conversation.turn("It's the amount missing."))
        self.assertEqual(self.conversation.store.recent(), [])
        self.assertIn("Should I submit it?", self.conversation.turn("Yes, but please wait."))
        self.assertEqual(self.conversation.store.recent(), [])
        self.assertIn("Submitted as **BR-1042**", self.conversation.turn("Yes, please."))
        review, = self.conversation.store.recent()
        self.assertEqual((review.bill_period, review.missing_kwh, review.status), ("2026-11", 42, "OPEN"))
        log = self.conversation.log.read_text()
        self.assertIn("REVIEW_FILED", log)
        self.assertNotIn(ISSUE, log)
        self.assertNotIn(DEMO_ACCOUNT, log)

    def test_lookup_after_new_session_and_idempotent_resubmission(self):
        # Check that a saved review can be found in a fresh session and submitting it again reuses the reference.
        self.assertIn("BR-1042", self.file_review())
        self.conversation = self.new_conversation(day=DEMO_DATE + timedelta(days=1))
        self.assertEqual(self.conversation.turn("Any update on that request?"),
                         "**BR-1042** is still open for review.")
        self.assertIn("already filed", self.file_review())
        self.assertEqual(len(self.conversation.store.recent()), 1)
        self.assertIn("still open for review", self.conversation.turn("Check BR-1042."))

    def test_canceled_meter_reading_and_other_accounts_do_not_file(self):
        # Check that canceled drafts, meter readings, and requests from another account produce no review.
        self.conversation.turn(ISSUE)
        self.assertIn("How many kWh are missing?",
                      self.conversation.turn("It's the reading shown on my meter."))
        self.assertIn("How many kWh are missing?", self.conversation.turn("-42 kWh"))
        self.conversation.turn("42 kWh")
        self.conversation.turn("The amount missing")
        self.assertIn("Canceled", self.conversation.turn("No, thanks."))
        self.assertEqual(self.conversation.store.recent(), [])
        self.file_review()
        other = next(account for account in demo_accounts(self.database) if account != DEMO_ACCOUNT)
        separate = self.new_conversation(other)
        self.assertIn("couldn’t find", separate.turn("What is the status of BR-1042?"))
        self.assertEqual(separate.store.recent(), [])

    def test_missing_bill_does_not_create_a_review(self):
        # Check that an unknown bill leaves no draft to confirm or request to open.
        reply = self.conversation.turn("My bill for 2026-10 is missing 42 units.")
        self.assertIn("couldn’t find that bill", reply)
        self.assertIn("no review waiting", self.conversation.turn("Yes, please."))
        self.assertEqual(self.conversation.store.recent(), [])

    def test_user_chat_uses_one_transcript_for_reviews_and_meter_readings(self):
        # Exercise reviews and meter-reading commands through the same customer transcript and approval flow.
        service = CustomerSession(self.database, self.root / "audit", DEMO_ACCOUNT, failure_rate=0.0)
        chat = UserConversation(service)
        self.assertIn("Reply exactly yes or no", chat.turn("Submit reading 5500"))
        self.assertIsNone(chat.review.draft)
        self.assertIsNotNone(service.account_view().reading)
        approval = service.account_view().approval_target
        self.assertIn("pending request", chat.turn(ISSUE, approval=approval))
        self.assertIn("Reading submitted", chat.turn("Yes, please.", approval=approval))
        self.assertIn("reading shown on your meter", chat.turn(ISSUE))
        chat.turn("It’s the amount missing.")
        self.assertIn("BR-1042", chat.turn("yes"))
        self.assertIn("still open", chat.turn("Any update on that request?"))
        self.assertEqual(len(chat.messages), 7)

    def test_typed_review_and_preference_question_use_ollama_with_the_switch_on(self):
        # Check that typed follow-ups reach Ollama with the active review context when model handling is enabled.
        service = CustomerSession(self.database, self.root / "audit", DEMO_ACCOUNT, settings=ModelSettings(prompt="v4"), failure_rate=0.0)
        routes = ("bill_review", "preference_recall", "bill_review")
        responses = [
            BytesIO(json.dumps({"message": {"content": json.dumps({"route": route})},
                                "prompt_eval_count": 85, "eval_count": 8}).encode())
            for route in routes
        ]
        with patch("service_mate.llm.urlopen", side_effect=responses) as provider:
            complaint = "My November bill looks wrong. You missed units."
            reply = service.turn(complaint, force_model=True)
            self.assertEqual(reply.outcomes, ("REVIEW_AMOUNT_REQUIRED",))
            draft = service.reviews.draft
            self.assertEqual(service.transcript[-1].model_tokens, ((85, 8),))

            reply = service.turn("Which reply style have I saved?", force_model=True)
            self.assertEqual(reply.outcomes, ("MEMORY_RECALL",))
            self.assertIn("any approved preferences", reply.text)
            self.assertIs(service.reviews.draft, draft)
            self.assertIsNone(draft.amount)
            self.assertEqual(service.transcript[-1].model_tokens, ((85, 8),))

            service.turn("42", force_model=True)
            reply = service.turn("It's the amount missing.", force_model=True)
            self.assertEqual(reply.outcomes, ("REVIEW_CONFIRMATION_REQUIRED",))
            self.assertEqual(service.account_view().requests, [])
            reply = service.turn("yes", force_model=True)
            self.assertEqual(reply.outcomes, ("REVIEW_FILED",))
            self.assertEqual(service.transcript[-1].model_tokens, ())
            self.assertEqual(provider.call_count, 3)
        messages = [json.loads(call.args[0].data)["messages"] for call in provider.call_args_list]
        self.assertEqual(messages[0][-1]["content"], complaint)
        self.assertIn("waiting for the missing kWh", messages[1][0]["content"])

    def test_typed_preference_recall_survives_model_failure_and_keeps_the_review(self):
        # Check that preference recall can recover from a model error while a review draft stays open.
        service = CustomerSession(self.database, self.root / "audit", DEMO_ACCOUNT, failure_rate=0.0)
        with patch("service_mate.llm.urlopen", side_effect=TimeoutError) as provider:
            service.turn(ISSUE)
            provider.assert_not_called()
            draft = service.reviews.draft
            reply = service.turn("what do you remember about my preference", force_model=True)
            self.assertEqual(reply.outcomes, ("MEMORY_RECALL",))
            self.assertIs(service.reviews.draft, draft)
            self.assertEqual(service.transcript[-1].model_tokens, ((None, None),))
            reply = service.turn("cancel", force_model=True)
            self.assertEqual(reply.outcomes, ("REVIEW_CANCELED",))
            self.assertEqual(service.transcript[-1].model_tokens, ())
            provider.assert_called_once()

    def test_general_correction_edit_status_and_cancellation(self):
        # Walk through editing, canceling, filing, and checking the status of a general bill correction.
        service = CustomerSession(self.database, self.root / "audit", DEMO_ACCOUNT, failure_rate=0.0)
        chat = UserConversation(service)
        self.assertIn("2026-11", chat.turn("Show my November bill."))
        self.assertIn("What looks wrong", chat.turn("That looks wrong."))
        self.assertIn("Should I submit", chat.turn("The fixed charge appears twice."))
        self.assertIn("What looks wrong", chat.turn("Edit"))
        self.assertIn("subsidy is incorrect", chat.turn("The subsidy is incorrect."))
        self.assertIn("Canceled", chat.turn("/cancel"))
        self.assertEqual(service.account_view().requests, [])

        self.assertIn("Should I submit", chat.turn("Please fix my November bill because the tax is incorrect."))
        self.assertIn("BR-1042", chat.turn("yes"))
        self.assertIn("already submitted as **BR-1042**", chat.turn("yes"))
        request, = service.account_view().requests
        self.assertEqual((request.kind, request.details, request.missing_kwh),
                         ("BILL_CORRECTION", "the tax is incorrect.", None))
        with closing(sqlite3.connect(self.database)) as connection, connection:
            connection.execute("UPDATE service_requests SET status = 'IN_REVIEW'")
        self.assertIn("being reviewed", chat.turn("Any update on that request?"))

    def test_offline_cli_uses_bill_context_and_persists_the_edited_usage(self):
        # Check that the offline terminal remembers the bill and files the corrected usage in the ledger.
        def run(messages):
            # Run one offline CLI session with scripted input and collect its reply events.
            output = StringIO()
            inputs = StringIO("\n".join(json.dumps({"text": text}) for text in messages) + "\n")
            args = ["chat", "--offline", "--io", "jsonl", "--db", str(self.database),
                    "--customer", DEMO_ACCOUNT, "--date", DEMO_DATE.isoformat(), "--failure-rate", "0",
                    "--log", str(self.root / "cli.jsonl")]
            with patch("sys.stdin", inputs), redirect_stdout(output):
                self.assertEqual(main(args), 0)
            return [json.loads(line) for line in output.getvalue().splitlines()][1:]

        replies = run(["Show my November bill.", "You missed 42 units.", "The amount missing.",
                       "Actually, make it 45 units.", "yes", "yes"])
        self.assertEqual([reply["outcomes"][0] for reply in replies], [
            "BILL_FOUND", "REVIEW_MEANING_REQUIRED", "REVIEW_CONFIRMATION_REQUIRED",
            "REVIEW_CONFIRMATION_REQUIRED", "REVIEW_FILED", "REVIEW_ALREADY_FILED",
        ])
        self.assertIn("45 kWh", replies[3]["text"])
        self.assertEqual(run(["Check BR-1042."])[0]["outcomes"], ["REVIEW_OPEN"])
        review, = self.conversation.store.recent()
        self.assertEqual(review.missing_kwh, 45)

    def test_review_migration_preserves_reference_and_status(self):
        # Check that a migrated legacy review is still visible under its original reference and status.
        legacy = self.database.with_name("billing-bill-reviews.sqlite")
        with open_db(self.database) as connection:
            bill_id = connection.execute("SELECT bill_id FROM bills WHERE customer_id = ?",
                                         (DEMO_ACCOUNT,)).fetchone()["bill_id"]
        with closing(sqlite3.connect(legacy)) as connection, connection:
            connection.execute("CREATE TABLE bill_reviews (id, customer_id, bill_id, bill_period, "
                               "missing_kwh, filed_on, status)")
            connection.execute("INSERT INTO bill_reviews VALUES (7, ?, ?, '2026-11', 42, '2026-11-21', 'CLOSED')",
                               (DEMO_ACCOUNT, bill_id))
        with closing(sqlite3.connect(self.database)) as connection, connection:
            connection.execute("DROP TABLE service_requests")
            connection.execute("PRAGMA user_version = 3")
        import_snapshot(self.database)
        self.assertIn("**BR-1048** is closed", self.conversation.turn("Check BR-1048."))
        review, = self.conversation.store.recent()
        self.assertEqual((review.reference, review.missing_kwh), ("BR-1048", 42))


if __name__ == "__main__":
    unittest.main()
