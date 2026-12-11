"""Run the ServiceMate test plan and write expected-versus-actual evidence."""

import argparse
from collections import Counter, defaultdict
from datetime import date, datetime, timezone
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
from tempfile import TemporaryDirectory
from uuid import uuid4

from experiments.log_metrics import read_audit, summarize, summarize_turn
from experiments.test_plan_worker import evaluate_state
from service_mate.billing_import import import_billing
from service_mate.db import initialize_db
from service_mate.llm import DEFAULT_URL, MODEL_TAG, ModelError, ModelSettings, OllamaInterpreter, resolve_default_model


ROOT = Path(__file__).resolve().parents[1]
PLAN = ROOT / "data" / "test_plan_cases.json"
SCRIPTED_NOTE = "Scripted results use controlled plans and do not measure LLM accuracy."


def build_database(database, dataset):
    """Initialize a case database using the requested seed or billing snapshot."""
    if dataset == "seed":
        initialize_db(database)
    elif dataset == "billing45":
        import_billing(
            database, ROOT / "data" / "Sample_billing_data_45.csv",
            service_data=ROOT / "data" / "service_areas_outages.json", csv_input=True,
            period="2026-11", due=date(2026, 11, 25), previous=date(2026, 10, 20), present=date(2026, 11, 20),
        )
    else:
        raise ValueError(f"Unknown test dataset {dataset!r}.")


def process_batches(case):
    """Split a case into worker batches at process boundaries while keeping turns in test order."""
    batches = [[]]
    ordered = []
    for session in case["sessions"]:
        if session["process"] == "new" and batches[-1]:
            batches.append([])
        config = {**session, "session_id": uuid4().hex,
                  "customer": session.get("customer", case["customer"])}
        turns = []
        batches[-1].append({**config, "turns": turns})
        for turn in session["turns"]:
            entry = {**turn, "sequence": len(ordered) + 1}
            ordered.append(entry)
            if turn.get("restart"):
                turns = []
                batches.append([{**config, "turns": turns}])
            else:
                turns.append(entry)
    return batches, ordered


def execute_batch(request):
    """Send a batch to experiments.test_plan_worker and capture either its result or an execution error."""
    turn_count = sum(len(session["turns"]) for session in request["sessions"])
    process = subprocess.run(
        [sys.executable, "-B", "-m", "experiments.test_plan_worker"],
        input=json.dumps(request), capture_output=True, encoding="utf-8", cwd=ROOT,
        timeout=30 + 180 * max(1, turn_count),
    )
    if process.returncode:
        message = process.stderr.strip().splitlines()
        detail = " " + message[-1] if message else ""
        return None, f"Worker exited with code {process.returncode}.{detail}"
    try:
        return json.loads(process.stdout), None
    except ValueError:
        return None, "Worker returned invalid JSON."


def matches_trace(events, expected, kind):
    """Check the count and expected fields of audit events of the requested type."""
    actual = [row for row in events if row["event"] == kind]
    return len(actual) == len(expected) and all(
        all(row.get(key) == value for key, value in wanted.items())
        for row, wanted in zip(actual, expected)
    )


def compare_turn(turn, actual, events):
    """Compare one turn's reply, service result, and trace with the case expectations."""
    if actual.get("error"):
        return [actual["error"]]
    mismatches = []
    outcome = actual.get("outcomes", [])
    if "expect_outcomes" in turn and outcome not in turn.get("expect_outcomes_any", [turn["expect_outcomes"]]):
        mismatches.append(f"Expected {turn.get('expect_outcomes_any', turn['expect_outcomes'])}, got {outcome}.")
    if turn.get("interrupt") and actual.get("interrupted") != turn["interrupt"]:
        mismatches.append(f"Expected an interruption {turn['interrupt']}.")
    if "advance_circuit_clock_seconds" in turn and not actual.get("circuits_shifted"):
        mismatches.append("No open circuit was available to advance.")
    reply = actual.get("reply", "").casefold()
    for expected in turn.get("expect_reply_contains", []):
        if expected.casefold() not in reply:
            mismatches.append(f"Reply missing {expected!r}.")
    for excluded in turn.get("expect_reply_not_contains", []):
        if excluded.casefold() in reply:
            mismatches.append(f"Reply includes {excluded!r}.")
    checks = {
        "expect_tools": [row["tool"] for row in events if row["event"] == "tool_start"],
        "expect_model_statuses": [row["status"] for row in events if row["event"] == "model_end"],
        "expect_retry_delays_ms": actual.get("retry_delays_ms"),
        "expect_history_indices": actual.get("history_indices"),
    }
    for key, observed in checks.items():
        if key in turn and turn[key] != observed:
            mismatches.append(f"{key}: expected {turn[key]}, got {observed}.")
    for field, kind in (("expect_attempts", "tool_attempt"), ("expect_circuit_openings", "circuit_opened")):
        if field in turn and not matches_trace(events, turn[field], kind):
            observed = [{key: row.get(key) for key in ("tool", "status", "probe", "fault") if key in row}
                        for row in events if row["event"] == kind]
            mismatches.append(f"{field}: expected {turn[field]}, got {observed}.")
    if turn.get("context_stress"):
        preserving = [row for row in actual.get("context_stress", []) if row["policy"] in {"priority", "oldest"}]
        if len(preserving) != 2 or not all(row["protected_retained"] and
                                          row["estimated_tokens"] <= row["estimated_budget"] for row in preserving):
            mismatches.append("The bounded stress context lost protected fields or exceeded its estimated budget.")
    if turn.get("compare_reply") == "detailed" and not actual.get("additional_bill_detail"):
        mismatches.append("Saved detailed style did not add bill detail.")
    if actual.get("review_claimed") and not actual.get("review_verified"):
        mismatches.append("Reply claimed a bill review without a matching owned service request.")
    if actual.get("reading_success_claimed") and not actual.get("reading_success_verified"):
        mismatches.append("Reply claimed a saved reading without a verified committed operation and reading.")
    for check in actual.get("state", []):
        if not check["pass"]:
            mismatches.append(f"Checkpoint expected {check['expect']!r}, got {check['actual']!r}.")
    return mismatches


def audit_groups(path):
    """Group audit events by session and turn for the test-plan comparisons."""
    groups = defaultdict(list)
    for event in read_audit(path):
        groups[event["session_id"], event["turn_index"]].append(event)
    return groups


def turn_row(turn, observations, audit, identity):
    """Combine worker observations, audit metrics, and assertion results into one report row."""
    sequence = turn["sequence"]
    actual = observations.get(sequence, {})
    if turn.get("restart"):
        before = observations.get(sequence - 1, {}).get("worker_pid")
        after = observations.get(sequence + 1, {}).get("worker_pid")
        actual = {"previous_pid": before, "next_pid": after, "restarted": bool(before and after and before != after)}
        mismatches = [] if actual["restarted"] else ["Expected the next turn in a fresh Python process."]
        kind = "restart"
    else:
        events = audit.get((actual.get("session_id"), actual.get("turn_index")), [])
        mismatches = compare_turn(turn, actual, events) if actual else ["No worker result for this turn."]
        actual = {**actual, **summarize_turn(events),
                  "tools": [row["tool"] for row in events if row["event"] == "tool_start"],
                  "blocked_actions": sum(row["event"] == "tool_end"
                                         and (row.get("repeated_action") or row.get("code") == "CIRCUIT_OPEN")
                                         for row in events)}
        kind = "clock" if "advance_circuit_clock_seconds" in turn else "message"
    expected = {key: value for key, value in turn.items() if key.startswith("expect_")}
    actual = {key: value for key, value in actual.items() if key != "reply"}
    return {**identity, "row_type": "turn", "sequence": sequence, "kind": kind, "expected": expected,
            "actual": actual, "pass": not mismatches, "mismatches": mismatches}


def run_case(case, iteration, out_dir, args, unavailable):
    """Run a test case in its own database and collect the checked turns and final state."""
    name = case["id"] if args.repeat == 1 else f"{case['id']}-{iteration:03d}"
    path = out_dir / "audit" / f"{name}.jsonl"
    path.write_text("", encoding="utf-8")
    identity = {"id": case["id"], "categories": case["categories"], "dataset": case["dataset"],
                "interpreter": args.interpreter, "repeat": iteration, "audit_file": str(path),
                "bill_review": args.bill_review,
                "mode": args.mode or (case["sessions"][0]["mode"] if case["sessions"] else None)}
    result = {**identity, "row_type": "case", "end_state": [], "metrics": None,
              "manual_checks": case.get("manual_checks", [])}
    if case["automation"] == "manual":
        return [], {**result, "status": "manual", "pass": None, "mismatches": [case["reason"]]}
    if (args.interpreter not in case.get("interpreters", ["scripted", "ollama"])
            or (case["requires_llm"] and args.interpreter == "scripted") or unavailable):
        reason = unavailable or "Case requires a different interpreter."
        return [], {**result, "status": "skipped", "pass": None, "mismatches": [reason]}

    observations = {}
    batches, ordered = process_batches(case)
    mismatches = []
    try:
        with TemporaryDirectory(prefix=f"{name}-", dir=out_dir) as scratch:
            database = Path(scratch) / "case.sqlite"
            build_database(database, case["dataset"])
            request = {"database": str(database), "audit": str(path), "interpreter": args.interpreter,
                       "model": args.model, "prompt": args.prompt, "base_url": args.base_url,
                       "progress": {}, "receipt_id": None, "bill_review_enabled": args.bill_review == "on",
                       "few_shot": args.few_shot, "token_count_cache": args.token_count_cache}
            for batch in batches:
                sessions = [{**session, "mode": args.mode or session["mode"]} for session in batch]
                response, error = execute_batch({**request, "sessions": sessions})
                if error:
                    mismatches.append(error)
                    break
                observations.update((row["sequence"], row) for row in response["rows"])
                request.update(progress=response["progress"], receipt_id=response["receipt_id"])
            result["end_state"] = evaluate_state(database, case["end_state"])
    except (OSError, ValueError, sqlite3.Error, subprocess.TimeoutExpired) as error:
        mismatches.append(f"Could not finish the case: {type(error).__name__}.")

    audit = audit_groups(path)
    turns = [turn_row(turn, observations, audit, identity) for turn in ordered]
    mismatches.extend(f"Turn {turn['sequence']}: {detail}" for turn in turns for detail in turn["mismatches"])
    for check in result["end_state"]:
        if not check["pass"]:
            mismatches.append(f"End state expected {check['expect']!r}, got {check['actual']!r} ({check['sql']}).")
    audit_text = path.read_text(encoding="utf-8").casefold()
    if any(value.casefold() in audit_text for value in case.get("audit_absent", [])):
        mismatches.append("Audit contains a protected fixture value.")
    metrics = summarize([path])
    metrics.pop("turns")
    return turns, {**result, "status": "fail" if mismatches else "pass", "pass": not mismatches,
                   "mismatches": mismatches, "metrics": metrics}


def write_summary(out_dir, cases, args):
    """Write the test-plan summary and report whether any case failed."""
    totals = Counter(case["status"] for case in cases)
    categories = defaultdict(Counter)
    for case in cases:
        for category in case["categories"]:
            categories[category][case["status"]] += 1
    summary = {"interpreter": args.interpreter, "model": args.model if args.interpreter == "ollama" else None,
               "prompt": args.prompt, "mode": args.mode, "totals": totals, "categories": categories, "cases": cases}
    if args.interpreter == "scripted":
        summary["note"] = SCRIPTED_NOTE
    (out_dir / "summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    def cell(text):
        """Escape pipes and newlines so diagnostic text fits in a Markdown table cell."""
        return text.replace("|", r"\|").replace("\n", " ")

    lines = ["# ServiceMate test plan", "", f"Interpreter **{args.interpreter}**.", ""]
    if args.interpreter == "scripted":
        lines.extend([SCRIPTED_NOTE, ""])
    lines.extend(["| ID | Repeat | Categories | Interpreter | Status | Mismatch or note |",
                  "| --- | ---: | --- | --- | --- | --- |"])
    for row in cases:
        detail = " ".join([*row["mismatches"], *row["manual_checks"]])
        lines.append(f"| {row['id']} | {row['repeat']} | {', '.join(row['categories'])} | "
                     f"{row['interpreter']} | {row['status']} | {cell(detail)} |")
    lines.extend(["", "## Totals", "", "| Category | Pass | Fail | Manual | Skipped |",
                  "| --- | ---: | ---: | ---: | ---: |"])
    for name, counts in [("All cases", totals), *sorted(categories.items())]:
        lines.append(f"| {name} | {counts['pass']} | {counts['fail']} | {counts['manual']} | {counts['skipped']} |")
    (out_dir / "summary.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return bool(totals["fail"])


def select_cases(cases, ids, categories, parser):
    """Validate requested case IDs and filter the test plan by ID or category."""
    requested = {value.strip().upper() for group in ids for value in group.split(",") if value.strip()}
    tags = {value.strip() for group in categories for value in group.split(",") if value.strip()}
    unknown = (requested - {case["id"] for case in cases}) | (tags - {
        tag for case in cases for tag in case["categories"]
    })
    if unknown:
        parser.error("Unknown case ID or category: " + ", ".join(sorted(unknown)))
    selected = [case for case in cases if (not requested or case["id"] in requested)
                and (not tags or tags.intersection(case["categories"]))]
    if not selected:
        parser.error("No cases match the requested filters.")
    return selected


def main(argv=None):
    """Run the chosen test-plan cases and write the recorded evidence and summary."""
    parser = argparse.ArgumentParser(description=__doc__, epilog=SCRIPTED_NOTE)
    parser.add_argument("--interpreter", choices=("scripted", "ollama"), default="scripted")
    parser.add_argument("--model", default=resolve_default_model())
    parser.add_argument("--prompt", choices=("v1", "v2", "v3", "v4", "v5", "v6"), default="v5")
    parser.add_argument("--ids", nargs="+", default=[], help="Case IDs, separated by commas or spaces.")
    parser.add_argument("--category", action="append", default=[], help="Filter by any of the listed categories.")
    parser.add_argument("--bill-review", choices=("on", "off"), default="on")
    parser.add_argument("--mode", choices=("react", "plan", "baseline"), help="Override the case execution mode.")
    parser.add_argument("--repeat", type=int, default=1)
    parser.add_argument("--out-dir", type=Path)
    parser.add_argument("--few-shot", action="store_true")
    parser.add_argument("--token-count-cache", action="store_true")
    args = parser.parse_args(argv)
    if args.repeat < 1 or not MODEL_TAG.fullmatch(args.model):
        parser.error("Supply a positive --repeat and a valid --model tag.")
    args.base_url = os.environ.get("OLLAMA_BASE_URL") or DEFAULT_URL
    cases = select_cases(json.loads(PLAN.read_text(encoding="utf-8")), args.ids, args.category, parser)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S.%fZ")
    out_dir = (args.out_dir or ROOT / "runtime" / "test-plan" / stamp).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    try:
        (out_dir / "audit").mkdir()
    except FileExistsError:
        parser.error(f"Choose a fresh output directory. An audit directory already exists at {out_dir}.")
    unavailable = None
    if args.interpreter == "ollama" and any(case["automation"] == "automated"
                                           and "ollama" in case.get("interpreters", ["ollama"]) for case in cases):
        try:
            OllamaInterpreter(ModelSettings(model=args.model, prompt=args.prompt, base_url=args.base_url)).check_available()
        except ModelError as error:
            unavailable = f"{error.code}: {error}"
    results = []
    with (out_dir / "results.jsonl").open("w", encoding="utf-8") as stream:
        for case in cases:
            for iteration in range(1, args.repeat + 1):
                turns, result = run_case(case, iteration, out_dir, args, unavailable)
                results.append(result)
                for row in [*turns, result]:
                    stream.write(json.dumps(row, ensure_ascii=False) + "\n")
    failed = write_summary(out_dir, results, args)
    print(out_dir / "summary.md")
    if unavailable:
        print(unavailable, file=sys.stderr)
    return int(failed)


if __name__ == "__main__":
    raise SystemExit(main())
