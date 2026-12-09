"""Regression checks for bill review consent, durability, and customer scope."""

from datetime import timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from service_mate.bill_review import BillReviewConversation
from ui.backend import DEMO_ACCOUNT, DEMO_DATE, demo_accounts, import_snapshot


ISSUE = "My November bill looks wrong. You missed 42 units."


class BillReviewTests(unittest.TestCase):
    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.database = self.root / "billing.sqlite"
        import_snapshot(self.database)
        self.conversation = self.new_conversation()

    def new_conversation(self, customer=DEMO_ACCOUNT, day=DEMO_DATE):
        return BillReviewConversation(self.database, customer, day, self.root / "audit")

    def file_review(self):
        self.conversation.turn(ISSUE)
        self.conversation.turn("It’s the amount missing.")
        return self.conversation.turn("Yes, please.")

    def test_missing_usage_needs_clarification_and_affirmative_confirmation(self):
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
        self.assertIn("BR-1042", self.file_review())
        self.conversation = self.new_conversation(day=DEMO_DATE + timedelta(days=1))
        self.assertEqual(self.conversation.turn("Any update on that request?"),
                         "**BR-1042** is still open for review.")
        self.assertIn("already filed", self.file_review())
        self.assertEqual(len(self.conversation.store.recent()), 1)
        self.assertIn("still open for review", self.conversation.turn("Check BR-1042."))

    def test_canceled_meter_reading_and_other_accounts_do_not_file(self):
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
        reply = self.conversation.turn("My bill for 2026-10 is missing 42 units.")
        self.assertIn("couldn’t find that bill", reply)
        self.assertIn("no review waiting", self.conversation.turn("Yes, please."))
        self.assertEqual(self.conversation.store.recent(), [])


if __name__ == "__main__":
    unittest.main()
