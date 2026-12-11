"""V34 reliability Monte Carlo, ablations, fixed regressions, and real lock checks."""

import argparse
from collections import Counter
from datetime import datetime, timedelta, timezone
import json
from math import ceil, comb
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch

from experiments.log_metrics import read_audit, summarize
from experiments.run_test_plan import ROOT, build_database, main as run_plan
from service_mate.agent import Agent
from service_mate.audit import AuditLog, customer_reference, open_log
from experiments.test_plan_worker import ScriptedInterpreter
from service_mate.db import write_database
from service_mate.intents import Intent, IntentKind
from service_mate.reliability import DEFAULT_FAILURE_RATE, DEFAULT_FAILURE_SEED, FAILURE_TOOLS, FailureSimulator, ReliabilityController
from service_mate.tools import ReadingReceipt, get_outage


MODES = {"production": (True, True), "no_retry": (False, True), "no_circuit": (True, False)}
DAY = datetime(2026, 11, 21, tzinfo=timezone.utc)
SEEDS = (1, 2, 3, 4, 5)
CASES = ("F01", "F02", "F03", "F04", "F05", "F06", "F07")
SUCCESS = {"BILL_FOUND", "OUTAGE_ACTIVE", "OUTAGE_CLEAR", "READING_CONFIRMATION_REQUIRED",
           "READING_SUBMITTED", "READING_RECEIPT_FOUND", "READING_CANCELED"}
FAILURE = {"TOOL_UNAVAILABLE", "CIRCUIT_OPEN", "READING_SUBMIT_FAILED", "READING_CANCEL_FAILED"}
RUNTIME = ROOT / "runtime"


class VirtualClock:
    def __init__(self):
        """Start the simulation clock at the fixture date and track requested waits."""
        self.now = DAY
        self.waits = []

    def sleep(self, seconds):
        """Record a retry delay and advance simulated time without waiting in real time."""
        self.waits.append(seconds * 1000)
        self.now += timedelta(seconds=seconds)

    def next_turn(self):
        """Leave a fixed amount of simulated time between customer turns."""
        self.now += timedelta(seconds=2)
        self.waits.clear()


def binomial_limits(n, probability, tail=0.025):
    """Calculate the central acceptance interval for the expected number of failures."""
    cumulative = 0.0
    limits = []
    for hits in range(n + 1):
        cumulative += comb(n, hits) * probability ** hits * (1 - probability) ** (n - hits)
        if not limits and cumulative >= tail:
            limits.append(hits)
        if cumulative >= 1 - tail:
            return limits[0], hits
    return limits[0], n


def seeded_draw_check(seed=SEEDS[0]):
    """Compare a thousand seeded fault draws with the expected binomial interval."""
    simulator = FailureSimulator(DEFAULT_FAILURE_RATE, seed)
    count = sum(simulator.next_fault("get_bill") == "fail" for _ in range(1000))
    low, high = binomial_limits(1000, DEFAULT_FAILURE_RATE)
    return {"draws": 1000, "seed": seed, "failures": count, "rate": count / 1000,
            "binomial_95_percent_counts": [low, high], "within_interval": low <= count <= high}


def verify_claim(connection, account, reply):
    """Check a response about a saved reading against the persisted receipt for that account."""
    codes = set(reply.outcomes)
    receipt = next((step.data for step in reply.steps if isinstance(step.data, ReadingReceipt)), None)
    if codes.intersection({"READING_SUBMITTED", "READING_RECEIPT_FOUND"}):
        if receipt is None:
            return True, None
        row = connection.execute(
            """SELECT 1 FROM reading_operations o JOIN readings r USING (operation_id)
               WHERE o.operation_id = ? AND o.customer_id = ? AND o.state = 'COMMITTED'
               AND r.meter_id = o.meter_id AND r.reading_date = o.reading_date AND r.value_kwh = o.value_kwh""",
            (receipt.operation_id, account),
        ).fetchone()
        return row is None, receipt.operation_id if row else None
    if "BILL_FOUND" in codes:
        bill = next((step.data for step in reply.steps if step.code == "BILL_FOUND"), None)
        saved = bill and connection.execute(
            "SELECT 1 FROM bills WHERE customer_id = ? AND bill_id = ? AND amount_paise = ?",
            (account, bill.bill_id, bill.amount_paise),
        ).fetchone()
        return not bool(saved), None
    if codes.intersection({"OUTAGE_CLEAR", "OUTAGE_ACTIVE"}):
        return get_outage(connection, "NORTH", DAY.date()).code.value not in codes, None
    return False, None


def run_seed(db, audit_path, mode, seed, cycles):
    """Run one seeded workload under the selected retry and circuit settings and check for duplicate writes."""
    retry, circuit = MODES[mode]
    simulator = FailureSimulator(DEFAULT_FAILURE_RATE, seed)
    clock = VirtualClock()
    rows = []
    with write_database(db) as (connection, _), open_log(audit_path) as output, patch(
        "service_mate.reliability.time.sleep", side_effect=clock.sleep,
    ):
        connection.commit()
        accounts = connection.execute(
            """SELECT m.customer_id, MAX(r.value_kwh) AS latest
               FROM meters m JOIN readings r USING (meter_id) GROUP BY m.customer_id ORDER BY m.customer_id LIMIT ?""",
            (cycles,),
        ).fetchall()
        if len(accounts) != cycles:
            raise ValueError("The billing fixture does not have enough independent accounts for the requested mix.")
        for sequence, account in enumerate(accounts, 1):
            customer = account["customer_id"]
            read_value = account["latest"] + 35
            session = f"{mode}-{seed}-{sequence}"
            audit = AuditLog(output, session)
            audit.emit("session_started", source="task6_v34", interpreter="scripted",
                       customer_ref=customer_reference(customer), session_date=DAY.date().isoformat(),
                       failure_rate=DEFAULT_FAILURE_RATE, failure_seed=seed, retry=retry, circuit=circuit)
            scripted = ScriptedInterpreter()
            scripted.for_turn({})
            agent = Agent(connection, customer, DAY.date(), scripted, audit, session_id=session)
            agent.reliability = ReliabilityController(connection, simulator, retry=retry, circuit=circuit)
            agent.reliability._utcnow = lambda: clock.now
            actions = [
                ("bill", "Show my latest bill.", (Intent(IntentKind.BILL),)),
                ("outage", "Check the outage in North.", (Intent(IntentKind.OUTAGE, area="NORTH"),)),
                ("prepare", f"Submit reading {read_value}.", None),
                ("cancel", "no", None) if sequence % 4 == 0 else ("approve", "yes", None),
                ("receipt", None, None),
            ]
            receipt = None
            for label, text, plan in actions:
                clock.next_turn()
                if label == "receipt":
                    text = f"Find receipt {receipt or '0' * 32}"
                reply = agent.turn(text, plan=plan)
                false_claim, verified_receipt = verify_claim(connection, customer, reply)
                receipt = verified_receipt or receipt
                rows.append({"kind": "turn", "mode": mode, "seed": seed, "session_id": session,
                             "interpreter": "scripted", "turn_index": agent.turn_index, "action": label,
                             "outcomes": reply.outcomes, "retry_wait_ms": round(sum(clock.waits), 3),
                             "false_success_claim": false_claim})
        duplicates = connection.execute(
            """SELECT COUNT(*) FROM (
                   SELECT meter_id, reading_date FROM readings GROUP BY meter_id, reading_date HAVING COUNT(*) > 1
               )"""
        ).fetchone()[0]
    return rows, duplicates


def percentile(values, p):
    """Read a nearest-rank percentile from the available observations."""
    ordered = sorted(values)
    return ordered[ceil(len(ordered) * p) - 1] if values else None


def summarize_mode(turns, paths, duplicates):
    """Summarize the verified outcomes, latency, and audit metrics for one reliability mode."""
    audit = summarize(paths)
    samples, faults = Counter(), Counter()
    logical = Counter()
    recovered_turns = set()
    for path in paths:
        for event in read_audit(path):
            if event["event"] == "tool_attempt":
                tool = event["tool"]
                samples[tool] += 1
                faults[tool] += event.get("fault") == "fail"
                if event["attempt"] > 1 and event["status"] in {"SUCCESS", "RECOVERED"}:
                    recovered_turns.add((event["session_id"], event["turn_index"]))
            elif event["event"] == "tool_end" and event.get("backend", True):
                logical[event["tool"]] += 1
    waits = [row["retry_wait_ms"] for row in turns]
    return {
        "turns": len(turns), "per_tool": {
            tool: {"physical_attempts": samples[tool], "faults": faults[tool], "logical_calls": logical[tool],
                   "observed_failure_rate": faults[tool] / samples[tool] if samples[tool] else None,
                   "attempts_per_call": samples[tool] / logical[tool] if logical[tool] else None}
            for tool in sorted(FAILURE_TOOLS)
        },
        "retry_resolved_turns": sum((row["session_id"], row["turn_index"]) in recovered_turns
                                    and bool(SUCCESS.intersection(row["outcomes"])) for row in turns),
        "customer_visible_failures": sum(bool(FAILURE.intersection(row["outcomes"])) for row in turns),
        "circuit_openings": sum(stats["circuit_openings"] for stats in audit["tools"].values()),
        "retry_wait_ms_p50": percentile(waits, 0.50), "retry_wait_ms_p95": percentile(waits, 0.95),
        "false_success_claims": sum(row["false_success_claim"] for row in turns),
        "duplicate_writes": duplicates,
    }


def run_real_check(out):
    """Run the SQLite lock checks in a subprocess and collect their recorded results."""
    run = subprocess.run([sys.executable, "-B", "-m", "experiments.run_v34_backend_checks"], cwd=ROOT,
                         capture_output=True, encoding="utf-8", check=False)
    line = next(line for line in run.stdout.splitlines() if line.startswith("Evidence files: "))
    folder = Path(line.removeprefix("Evidence files: "))
    rows = list(read_audit(folder / "results.jsonl"))
    (out / "backend_results.json").write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")
    shutil.copyfile(folder / "results.jsonl", out / "backend_results.jsonl")
    for log in folder.glob("*.audit.jsonl"):
        shutil.copyfile(log, out / "audit" / f"real-{log.name}")
    return run.returncode, rows


def main(argv=None):
    """Run the seeded comparisons and real backend checks and write the reliability report."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out-dir", type=Path)
    parser.add_argument("--cycles", type=int, default=16, help="Independent billing accounts per seed.")
    args = parser.parse_args(argv)
    if not 12 <= args.cycles <= 45:
        parser.error("Use 12–45 cycles per seed to cover at least 300 turns with the billing fixture.")
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S.%fZ")
    out = (args.out_dir or ROOT / "experiments" / "results" / "task6_v34" / stamp).resolve()
    (out / "audit").mkdir(parents=True)
    RUNTIME.mkdir(exist_ok=True)
    result = {"interpreter": "scripted", "seed_draw_check": seeded_draw_check(),
              "runtime_seed_draw_check": seeded_draw_check(DEFAULT_FAILURE_SEED), "modes": {}}
    with TemporaryDirectory(dir=RUNTIME) as scratch, (out / "results.jsonl").open("w", encoding="utf-8") as stream:
        template = Path(scratch) / "billing45.sqlite"
        build_database(template, "billing45")
        for mode in MODES:
            turns, paths, duplicates = [], [], 0
            for seed in SEEDS:
                db = Path(scratch) / f"{mode}-{seed}.sqlite"
                shutil.copyfile(template, db)
                path = out / "audit" / f"{mode}-{seed}.jsonl"
                rows, count = run_seed(db, path, mode, seed, args.cycles)
                for row in rows:
                    stream.write(json.dumps(row) + "\n")
                turns.extend(rows)
                paths.append(path)
                duplicates += count
            result["modes"][mode] = summarize_mode(turns, paths, duplicates)
    fixture_status = run_plan(["--interpreter", "scripted", "--ids", ",".join(CASES),
                               "--out-dir", str(out / "fixed")])
    fixture = json.loads((out / "fixed" / "summary.json").read_text(encoding="utf-8"))
    result["fixed_cases"] = {case["id"]: case["status"] for case in fixture["cases"]}
    real_status, real = run_real_check(out)
    result["real_checks"] = {row["id"]: row["passed"] for row in real if row["kind"] == "check"}
    (out / "summary.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    lines = [
        "# V34 unreliable backend results", "",
        "Scripted customer turns with seeded injected failures. Retry wait is elapsed simulation time from requested waits.", "",
        "| Mode | Turns | Retry-resolved turns | Visible failures | Openings | Wait p50/p95 ms | False successes | Duplicates |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for mode, row in result["modes"].items():
        lines.append(f"| {mode} | {row['turns']} | {row['retry_resolved_turns']} | {row['customer_visible_failures']} "
                     f"| {row['circuit_openings']} | {row['retry_wait_ms_p50']}/{row['retry_wait_ms_p95']} "
                     f"| {row['false_success_claims']} | {row['duplicate_writes']} |")
    lines.extend(["", "## Production tool attempts", "",
                  "| Tool | Attempts | Logical calls | Injected failures | Observed rate | Attempts/call |",
                  "| --- | ---: | ---: | ---: | ---: | ---: |"])
    for tool, row in result["modes"]["production"]["per_tool"].items():
        rate, ratio = row["observed_failure_rate"], row["attempts_per_call"]
        lines.append(f"| {tool} | {row['physical_attempts']} | {row['logical_calls']} | {row['faults']} "
                     f"| {f'{rate:.1%}' if rate is not None else '—'} | {f'{ratio:.2f}' if ratio is not None else '—'} |")
    draw = result["seed_draw_check"]
    default_draw = result["runtime_seed_draw_check"]
    lines.extend(["", f"First experiment seed ({draw['seed']}): {draw['failures']}/{draw['draws']} failures. "
                  f"Central 95% binomial count interval: {draw['binomial_95_percent_counts']}.",
                  f"Runtime seed ({default_draw['seed']}): {default_draw['failures']}/{default_draw['draws']} failures "
                  f"in the same diagnostic ({'inside' if default_draw['within_interval'] else 'outside'} the interval).", "",
                  "[Fixed F01–F07 expected-versus-actual results](fixed/summary.md).",
                  "[Real SQLite lock results](backend_results.jsonl).", "[Raw simulated turns](results.jsonl)."])
    (out / "summary.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(out / "summary.md")
    bad = any(row["false_success_claims"] or row["duplicate_writes"] for row in result["modes"].values())
    return int(bool(fixture_status or real_status or bad or not draw["within_interval"]))


if __name__ == "__main__":
    raise SystemExit(main())
