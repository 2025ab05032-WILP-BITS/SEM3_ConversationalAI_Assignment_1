from contextlib import redirect_stdout
from io import StringIO
import json
from pathlib import Path
import re
import tempfile
from time import monotonic
import unittest

from experiments.run_test_plan import PLAN, main


ROOT = PLAN.parent.parent
TAGS = {"lookup", "missing_detail", "multi_request", "out_of_scope", "multi_step",
        "business_rule_refusal", "returning_customer", "failure", "restart", "privacy", "recovery", "memory"}


class TestPlanTests(unittest.TestCase):
    def test_case_ids_schema_and_coverage(self):
        # Validate the shared test plan's case IDs, fixture schema, and scenario coverage.
        cases = json.loads(PLAN.read_text(encoding="utf-8"))
        markdown = (PLAN.parent / "test_plan.md").read_text(encoding="utf-8")
        expected_ids = re.findall(r"^\| \x60([A-Z]+\d{2})\x60 \|", markdown, re.MULTILINE)
        self.assertGreaterEqual(len(cases), 30)
        self.assertCountEqual([case["id"] for case in cases], expected_ids)
        self.assertEqual(len({case["id"] for case in cases}), len(cases))
        tags = {tag for case in cases for tag in case["categories"]}
        self.assertTrue({"missing_detail", "multi_request", "out_of_scope", "business_rule_refusal"} <= tags)
        self.assertLessEqual(tags, TAGS)

        for case in cases:
            with self.subTest(case=case["id"]):
                self.assertTrue({"id", "dataset", "customer", "requires_llm", "sessions", "end_state", "notes"} <= case.keys())
                self.assertIn(case["dataset"], {"seed", "billing45"})
                self.assertIs(type(case["requires_llm"]), bool)
                if "multi_step" in case["categories"]:
                    self.assertTrue(case["end_state"])
                if case["automation"] == "manual":
                    self.assertTrue(case["reason"])
                else:
                    self.assertTrue(case["sessions"])
                for session in case["sessions"]:
                    self.assertIn(session["process"], {"new", "same"})
                    for turn in session["turns"]:
                        if "text" in turn:
                            self.assertTrue({"scripted_plan", "expect_outcomes", "expect_reply_contains",
                                             "expect_reply_not_contains"} <= turn.keys())

        returning = next(case for case in cases if case["id"] == "P01")
        self.assertIn("returning_customer", returning["categories"])
        self.assertGreaterEqual(len({session["date"] for session in returning["sessions"]}), 3)
        turns = [turn["text"].casefold() for session in returning["sessions"] for turn in session["turns"]]
        self.assertTrue(any("remember north" in turn for turn in turns))
        self.assertTrue(any("remember east" in turn for turn in turns))
        self.assertTrue(any("forget" in turn for turn in turns))
        self.assertTrue(any("last service" in turn for turn in turns))

    def test_agent_business_rules_and_scope_cases(self):
        # Run the business-rule and account-scope case subset and check that every case passes.
        runtime = ROOT / "runtime"
        runtime.mkdir(exist_ok=True)
        ids = "R04,R05,R06,R07,R08,R10,R11,R12,X01,X02,X03"
        with tempfile.TemporaryDirectory(dir=runtime) as directory, redirect_stdout(StringIO()):
            status = main(["--interpreter", "scripted", "--ids", ids, "--out-dir", directory])
            report = json.loads((Path(directory) / "summary.json").read_text(encoding="utf-8"))
        self.assertEqual(status, 0, report)
        self.assertEqual(report["totals"], {"pass": len(ids.split(","))})

    def test_scripted_subset_and_real_restart(self):
        # Run a scripted subset and check that a case restarts in a new process while keeping unique audit event IDs.
        runtime = ROOT / "runtime"
        runtime.mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=runtime) as directory:
            folder = Path(directory)
            started = monotonic()
            with redirect_stdout(StringIO()):
                status = main(["--interpreter", "scripted", "--ids", "B01,R01,R04,X01,S01", "--out-dir", directory])
            elapsed = monotonic() - started
            summary = json.loads((folder / "summary.json").read_text(encoding="utf-8"))
            self.assertEqual(status, 0, summary)
            self.assertEqual(summary["totals"], {"pass": 5})
            self.assertLess(elapsed, 10)
            rows = [json.loads(line) for line in (folder / "results.jsonl").read_text(encoding="utf-8").splitlines()]
            self.assertTrue(all(row["interpreter"] == "scripted" for row in rows))
            restart = next(row for row in rows if row.get("kind") == "restart")
            self.assertTrue(restart["actual"]["restarted"])
            self.assertNotEqual(restart["actual"]["previous_pid"], restart["actual"]["next_pid"])
            log = Path(restart["audit_file"]).read_text(encoding="utf-8")
            events = [json.loads(line) for line in log.splitlines()]
            starts = [row for row in events if row["event"] == "session_started"]
            self.assertEqual(len(starts), 2)
            self.assertEqual(starts[0]["session_id"], starts[1]["session_id"])
            self.assertEqual(len({row["event_id"] for row in events}), len(events))


if __name__ == "__main__":
    unittest.main()
