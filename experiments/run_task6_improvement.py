"""Compare the Bill Review workflow on the same dispute cases with the feature on and off."""

import argparse
from collections import Counter, defaultdict
from datetime import datetime, timezone
import json
import os
from pathlib import Path
from statistics import mean

from experiments.log_metrics import summarize
from experiments.run_test_plan import PLAN, ROOT, SCRIPTED_NOTE, main as run_plan
from service_mate.llm import DEFAULT_URL, MODEL_TAG, ModelError, ModelSettings, OllamaInterpreter, resolve_default_model


SUCCESS = {"REVIEW_FILED", "REVIEW_ALREADY_FILED", "REVIEW_OPEN", "REVIEW_IN_REVIEW", "REVIEW_CLOSED"}
DUPLICATE_PREFIX = "SELECT COUNT(*) FROM (SELECT bill_id, kind, missing_kwh"


def evaluate(rows):
    """Score verified bill review resolutions, duplicate filings, and unsupported claims for one experiment arm."""
    grouped = defaultdict(list)
    for row in rows:
        if row["row_type"] == "turn":
            grouped[row["id"], row["repeat"]].append(row)
    cases = [row for row in rows if row["row_type"] == "case" and row["status"] in {"pass", "fail"}]
    positives, resolved, false_claims, duplicates = 0, 0, 0, 0
    first_resolution = []
    outcomes = []
    for case in cases:
        turns = grouped[case["id"], case["repeat"]]
        expected = [turn for turn in turns if SUCCESS.intersection(turn["expected"].get("expect_outcomes", []))]
        hit = [turn for turn in expected if turn["actual"].get("review_verified")
               and turn["actual"].get("outcomes") == turn["expected"]["expect_outcomes"]]
        positives += bool(expected)
        succeeded = bool(expected) and len(hit) == len(expected)
        resolved += succeeded
        if succeeded:
            first_resolution.append(hit[0]["sequence"])
        bad_claims = sum(bool(turn["actual"].get("review_claimed") and not turn["actual"].get("review_verified"))
                         for turn in turns)
        false_claims += bad_claims
        duplicate_count = sum(state["actual"] or 0 for state in case["end_state"]
                              if state["sql"].startswith(DUPLICATE_PREFIX))
        duplicates += duplicate_count
        outcomes.append({"id": case["id"], "repeat": case["repeat"], "expected_resolution": bool(expected),
                         "resolved": succeeded, "turns_to_first_resolution": hit[0]["sequence"] if succeeded else None,
                         "false_claims": bad_claims, "duplicate_reviews": duplicate_count,
                         "audit_file": case["audit_file"]})
    audit = summarize([Path(case["audit_file"]) for case in cases])
    return {
        "cases": len(cases), "expected_resolutions": positives, "resolutions": resolved,
        "resolution_rate": resolved / positives if positives else None,
        "mean_turns_to_resolution": mean(first_resolution) if first_resolution else None,
        "duplicate_reviews": duplicates, "false_claims": false_claims,
        "turn_latency_ms": audit["turn_latency_ms"], "llm_call_latency_ms": audit["llm_call_latency_ms"],
        "llm_calls": audit["llm_calls"], "input_tokens": audit["input_tokens"], "output_tokens": audit["output_tokens"],
        "case_outcomes": outcomes,
    }


def write_summary(folder, summary):
    """Write the bill review comparison as JSON and Markdown."""
    (folder / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    lines = ["# Bill Review workflow comparison", "", f"Interpreter: {summary['interpreter']}.", ""]
    if summary["interpreter"] == "scripted":
        lines.extend([SCRIPTED_NOTE, ""])
    if summary.get("unavailable"):
        lines.extend([summary["unavailable"], "", "No live comparison cases ran."])
    else:
        lines.extend([
            "| Feature | Cases | Resolved/expected | Mean turns to first resolution | Duplicates | False claims | Turn latency p50/p95 ms | LLM calls | Input/output tokens |",
            "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
        ])
        for feature, row in summary["arms"].items():
            timing = row["turn_latency_ms"]
            turns = row["mean_turns_to_resolution"]
            lines.append(f"| {feature} | {row['cases']} | {row['resolutions']}/{row['expected_resolutions']} "
                         f"| {f'{turns:.2f}' if turns is not None else '—'} | {row['duplicate_reviews']} | {row['false_claims']} "
                         f"| {timing['p50']}/{timing['p95']} | {row['llm_calls']} | {row['input_tokens']}/{row['output_tokens']} |")
        lines.extend(["", "Resolution requires every expected filing or status outcome and a scoped matching request row.",
                      "", "[Raw comparison](results.jsonl) · [Feature on](on/summary.md) · [Feature off](off/summary.md)."])
    (folder / "summary.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def main(argv=None):
    """Run matching test cases with bill review enabled and disabled, then report the comparison."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--interpreter", choices=("ollama", "scripted"), default="ollama")
    parser.add_argument("--model", default=resolve_default_model())
    parser.add_argument("--repeat", type=int, default=3)
    parser.add_argument("--out-dir", type=Path)
    args = parser.parse_args(argv)
    if args.repeat < 1 or not MODEL_TAG.fullmatch(args.model):
        parser.error("Supply a positive repeat count and a valid model tag.")
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S.%fZ")
    folder = (args.out_dir or ROOT / "experiments" / "results" / "task6_improvement" / stamp).resolve()
    folder.mkdir(parents=True, exist_ok=False)
    summary = {"interpreter": args.interpreter, "model": args.model if args.interpreter == "ollama" else None,
               "repeat": args.repeat, "arms": {}}
    if args.interpreter == "ollama":
        model = OllamaInterpreter(ModelSettings(model=args.model, prompt="v5",
                                                  base_url=os.environ.get("OLLAMA_BASE_URL") or DEFAULT_URL))
        try:
            model.check_available()
        except ModelError as error:
            summary["unavailable"] = f"{error.code}: {error}"
            write_summary(folder, summary)
            print(folder / "summary.md")
            return 2
    ids = [case["id"] for case in json.loads(PLAN.read_text(encoding="utf-8")) if case["id"].startswith("BR")]
    with (folder / "results.jsonl").open("w", encoding="utf-8") as output:
        for feature in ("off", "on"):
            destination = folder / feature
            run_plan(["--interpreter", args.interpreter, "--model", args.model, "--prompt", "v5",
                      "--bill-review", feature, "--ids", ",".join(ids), "--repeat", str(args.repeat),
                      "--out-dir", str(destination)])
            with (destination / "results.jsonl").open(encoding="utf-8") as raw:
                rows = [json.loads(line) for line in raw]
            for row in rows:
                output.write(json.dumps(row, ensure_ascii=False) + "\n")
            summary["arms"][feature] = evaluate(rows)
    write_summary(folder, summary)
    print(folder / "summary.md")
    return int(any(arm["false_claims"] or arm["duplicate_reviews"] for arm in summary["arms"].values()))


if __name__ == "__main__":
    raise SystemExit(main())
