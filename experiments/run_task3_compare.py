"""Compare ServiceMate execution policies against the same multi-request cases."""

import argparse
from collections import Counter, defaultdict
from datetime import datetime, timezone
from itertools import zip_longest
import json
import os
from pathlib import Path

from experiments.log_metrics import summarize
from experiments.run_test_plan import PLAN, ROOT, SCRIPTED_NOTE, main as run_plan
from service_mate.llm import DEFAULT_URL, MODEL_TAG, ModelError, ModelSettings, OllamaInterpreter, resolve_default_model


MODES = ("react", "plan", "baseline")


def load_rows(path):
    """Load the JSONL records produced by the test-plan runner."""
    with path.open(encoding="utf-8") as stream:
        return [json.loads(line) for line in stream]


def assess_case(case, turns):
    """Score one case from its recorded turn outcomes and expected service details."""
    matches, slots = 0, 0
    success = True
    unnecessary = blocked = false_successes = 0
    for turn in turns:
        expected, actual = turn["expected"], turn["actual"]
        if "expect_outcomes" in expected:
            outcomes = actual.get("outcomes", [])
            options = expected.get("expect_outcomes_any", [expected["expect_outcomes"]])
            success = success and outcomes in options and "turn_index" in actual
            scores = [(sum(first == second for first, second in zip_longest(outcomes, target)),
                       max(len(target), len(outcomes))) for target in options]
            matched, count = max(scores, key=lambda pair: (pair[0], -pair[1]))
            matches += matched
            slots += count
        if "expect_tools" in expected:
            unnecessary += sum((Counter(actual.get("tools", [])) - Counter(expected["expect_tools"])).values())
        blocked += actual.get("blocked_actions", 0)
        false_successes += bool(actual.get("reading_success_claimed") and not actual.get("reading_success_verified"))
        success = success and all(check["pass"] for check in actual.get("state", []))
    success = success and not false_successes and all(check["pass"] for check in case["end_state"])
    return {"id": case["id"], "repeat": case["repeat"], "task_success": success,
            "step_matches": matches, "step_slots": slots, "unnecessary_calls": unnecessary,
            "repeated_or_blocked_calls": blocked, "false_success_claims": false_successes,
            "llm_calls": case["metrics"]["llm_calls"],
            "input_tokens": case["metrics"]["input_tokens"], "output_tokens": case["metrics"]["output_tokens"],
            "audit_file": case["audit_file"]}


def summarize_mode(rows):
    """Aggregate the completed cases for one agent mode and retain their scores for comparison."""
    grouped = defaultdict(list)
    for row in rows:
        if row["row_type"] == "turn":
            grouped[row["id"], row["repeat"]].append(row)
    cases = [row for row in rows if row["row_type"] == "case"]
    executed = [case for case in cases if case["status"] in {"pass", "fail"}]
    evaluated = [assess_case(case, grouped[case["id"], case["repeat"]]) for case in executed]
    if not executed:
        return {"runs_evaluated": 0, "statuses": Counter(case["status"] for case in cases),
                "notes": sorted({detail for case in cases for detail in case["mismatches"]}), "cases": []}
    audit = summarize([Path(case["audit_file"]) for case in executed])
    message_count = sum(len([row for row in turns if row["kind"] == "message"])
                        for turns in grouped.values())
    totals = {key: sum(row[key] for row in evaluated) for key in (
        "task_success", "step_matches", "step_slots", "unnecessary_calls", "repeated_or_blocked_calls",
        "false_success_claims",
    )}
    return {
        "runs_evaluated": len(executed), "statuses": Counter(case["status"] for case in cases),
        **totals, "messages": message_count, "llm_calls": audit["llm_calls"], "input_tokens": audit["input_tokens"],
        "output_tokens": audit["output_tokens"],
        "llm_calls_per_turn": audit["llm_calls"] / message_count if message_count else None,
        "input_tokens_per_turn": audit["input_tokens"] / message_count if message_count else None,
        "output_tokens_per_turn": audit["output_tokens"] / message_count if message_count else None,
        "turn_latency_ms": audit["turn_latency_ms"], "llm_call_latency_ms": audit["llm_call_latency_ms"],
        "cases": evaluated,
    }


def comparisons(modes):
    """Pair trials across agent modes by case and repeat to identify differences."""
    baseline = {(row["id"], row["repeat"]): row for row in modes["baseline"]["cases"]}
    findings = {}
    for react in modes["react"]["cases"]:
        case_id, repeat = react["id"], react["repeat"]
        base = baseline.get((case_id, repeat))
        if base is None:
            continue
        reference = f"{case_id} repeat {repeat} in react/results.jsonl and baseline/results.jsonl"
        if react["task_success"] and not base["task_success"]:
            findings.setdefault("react", f"ReAct met the expected outcomes and database state while the baseline differed. See {reference}.")
        if base["task_success"] and not react["task_success"]:
            findings.setdefault("baseline", f"The baseline met the expected outcomes and database state while ReAct differed. See {reference}.")
        elif base["task_success"] and react["task_success"] and base["llm_calls"] < react["llm_calls"]:
            findings.setdefault("baseline", f"Both modes succeeded and the baseline made fewer physical model calls. See {reference}.")
    return findings


def write_report(path, args, modes):
    """Write the mode comparison metrics and paired case findings to Markdown."""
    findings = comparisons(modes)
    summary = {"interpreter": args.interpreter, "model": args.model if args.interpreter == "ollama" else None,
               "prompt": args.prompt, "repeat": args.repeat, "modes": modes, "examples": findings}
    (path / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    lines = ["# Task 3 ReAct comparison", "", f"Interpreter **{args.interpreter}**.", ""]
    if args.interpreter == "scripted":
        lines.extend([SCRIPTED_NOTE, ""])
    lines.extend([
        "| Mode | Evaluated | Task successes | Correct step slots | Unnecessary calls | Repeated or blocked | False success claims | LLM calls/turn | Input/output tokens per turn | Turn p50/p95 ms |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ])
    for mode, row in modes.items():
        if not row["runs_evaluated"]:
            lines.append(f"| {mode} | 0 | — | — | — | — | — | — | — | — |")
            continue
        timing = row["turn_latency_ms"]
        lines.append(f"| {mode} | {row['runs_evaluated']} | {row['task_success']} | "
                     f"{row['step_matches']}/{row['step_slots']} | {row['unnecessary_calls']} | "
                     f"{row['repeated_or_blocked_calls']} | {row['false_success_claims']} | "
                     f"{row['llm_calls_per_turn']:.2f} | {row['input_tokens_per_turn']:.2f}/{row['output_tokens_per_turn']:.2f} | "
                     f"{timing['p50']}/{timing['p95']} |")
    lines.extend(["", "## Evidence", ""])
    lines.extend(f"- [{mode} results]({mode}/results.jsonl) and [{mode} summary]({mode}/summary.md)."
                 for mode in MODES if (path / mode / "results.jsonl").exists())
    for mode in ("baseline", "react"):
        if mode in findings:
            lines.append(f"- {findings[mode]}")
    notes = sorted({note for row in modes.values() for note in row.get("notes", [])})
    if notes:
        lines.extend(["", "## Run notes", "", *[f"- {note}" for note in notes]])
    (path / "summary.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def main(argv=None):
    """Run the requested cases in each agent mode and collect the comparison evidence."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", default=resolve_default_model())
    parser.add_argument("--prompt", choices=("v1", "v2", "v3"), default="v3")
    parser.add_argument("--repeat", type=int, default=3)
    parser.add_argument("--interpreter", choices=("ollama", "scripted"), default="ollama")
    parser.add_argument("--out-dir", type=Path)
    args = parser.parse_args(argv)
    if args.repeat < 1 or not MODEL_TAG.fullmatch(args.model):
        parser.error("Supply a positive --repeat and a valid --model tag.")
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S.%fZ")
    path = (args.out_dir or ROOT / "experiments" / "results" / "task3_compare" / stamp).resolve()
    path.mkdir(parents=True, exist_ok=False)
    if args.interpreter == "ollama":
        model = OllamaInterpreter(ModelSettings(model=args.model, prompt=args.prompt,
                                                base_url=os.environ.get("OLLAMA_BASE_URL") or DEFAULT_URL))
        try:
            model.check_available()
        except ModelError as error:
            note = f"{error.code}: {error}"
            modes = {mode: {"runs_evaluated": 0, "cases": [], "notes": [note]} for mode in MODES}
            write_report(path, args, modes)
            print(path / "summary.md")
            print(note)
            return 2
    ids = ",".join(case["id"] for case in json.loads(PLAN.read_text(encoding="utf-8"))
                   if case["id"].startswith("M"))
    modes = {}
    with (path / "results.jsonl").open("w", encoding="utf-8") as stream:
        for mode in MODES:
            folder = path / mode
            run_plan(["--mode", mode, "--ids", ids, "--interpreter", args.interpreter, "--model", args.model,
                      "--prompt", args.prompt, "--repeat", str(args.repeat), "--out-dir", str(folder)])
            rows = load_rows(folder / "results.jsonl")
            for row in rows:
                stream.write(json.dumps(row, ensure_ascii=False) + "\n")
            modes[mode] = summarize_mode(rows)
    write_report(path, args, modes)
    print(path / "summary.md")
    return int(not any(row["runs_evaluated"] for row in modes.values())
               or any(row.get("false_success_claims") for row in modes.values()))


if __name__ == "__main__":
    raise SystemExit(main())
