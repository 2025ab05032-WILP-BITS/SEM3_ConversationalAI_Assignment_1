"""Reproducible Task 2 prompting and structured-output experiment."""

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from service_mate.intents import PlanError, parse_plan
from service_mate.llm import ModelError, ModelSettings, OllamaInterpreter, resolve_default_model


CASES = ROOT / "experiments" / "task2_cases.json"
OUTPUT = ROOT / "experiments" / "task2_results.jsonl"
SUMMARY = ROOT / "experiments" / "task2_summary.json"
AREAS = frozenset({"NORTH", "EAST", "WEST", "SOUTH"})


def canonical(value):
    if isinstance(value, dict):
        return json.dumps(value, sort_keys=True, separators=(",", ":"))
    return json.dumps(value, sort_keys=True, separators=(",", ":"))


def result_row(case, config, expected, result=None, error=None):
    repairs = 0
    valid = False
    exact = False
    parsed = None
    latency_ms = None

    return {
        "ts_utc": datetime.now(timezone.utc).isoformat(timespec="milliseconds"),
        "case_id": case["id"],
        "category": case["category"],
        "input": case["input"],
        "config": config,
        "expected": expected,
        "parsed": parsed,
        "valid": valid,
        "exact": exact,
        "repair_count": repairs,
        "latency_ms": latency_ms,
        "input_tokens": None,
        "output_tokens": None,
        "error": error,
    }


def run_case(interpreter, case, config, expected=None, timeout=30):
    expected = expected if expected is not None else case["expected"]
    repair_code = None
    repairs = 0
    start = time.monotonic()
    parsed = None
    error = None
    error_type = None
    valid = False
    exact = False
    output = None
    latency = None

    for attempt in range(2):
        try:
            if attempt == 0 and "first_output" in case:
                # Recovery fixtures inject a known bad first response so this
                # test does not depend on the model reproducing malformed JSON.
                content = case["first_output"]
            else:
                output = interpreter.complete(case["input"], repair_code=repair_code, timeout=timeout)
                content = output.content
            latency = round((time.monotonic() - start) * 1000, 3)
            try:
                intents = parse_plan(content, case["input"], AREAS)
                parsed_intents = []
                for item in intents:
                    args = {}
                    if item.bill_id is not None:
                        args["bill_id"] = item.bill_id
                    if item.period is not None:
                        args["period"] = item.period
                    if item.area is not None:
                        args["area"] = item.area
                    if item.reading_kwh is not None:
                        args["reading_kwh"] = item.reading_kwh
                    if item.reading_date is not None:
                        args["reading_date"] = item.reading_date
                    if item.meter_id is not None:
                        args["meter_id"] = item.meter_id
                    parsed_intent = {"kind": item.kind.value, "args": args}
                    if item.when is not None:
                        parsed_intent["when"] = {
                            "after": item.when.after,
                            "condition": item.when.condition.value,
                        }
                    parsed_intents.append(parsed_intent)
                parsed = {"intents": parsed_intents}
                exact = parsed == expected
                valid = True
                error = None
                error_type = None
                break
            except PlanError as exc:
                repairs += 1
                repair_code = exc.code
                valid = False
                exact = False
                error = exc.code
                error_type = "plan_error"
                continue
        except Exception as exc:
            latency = round((time.monotonic() - start) * 1000, 3)
            valid = False
            exact = False
            error = exc.code if isinstance(exc, ModelError) else type(exc).__name__
            error_type = "provider_error" if isinstance(exc, ModelError) else "runtime_error"
            break

    if exact:
        outcome = "exact"
    elif valid:
        outcome = "valid_incorrect"
    elif error == "TIMEOUT":
        outcome = "timeout"
    elif error_type == "provider_error":
        outcome = "provider_error"
    elif error_type == "plan_error":
        outcome = "invalid_output"
    else:
        outcome = "runtime_error"

    return {
        "ts_utc": datetime.now(timezone.utc).isoformat(timespec="milliseconds"),
        "case_id": case["id"],
        "category": case["category"],
        "input": case["input"],
        "config": config,
        "expected": expected,
        "parsed": parsed,
        "valid": valid,
        "exact": exact,
        "outcome": outcome,
        "repair_count": repairs,
        "latency_ms": latency,
        "input_tokens": getattr(output, "input_tokens", None),
        "output_tokens": getattr(output, "output_tokens", None),
        "error": error,
        "error_type": error_type,
    }


def summarize(rows):
    summary = {}
    configs = sorted({row["config"] for row in rows})
    categories = sorted({row["category"] for row in rows})
    for config in configs:
        subset = [row for row in rows if row["config"] == config]
        outcomes = {outcome: sum(row.get("outcome") == outcome for row in subset)
                    for outcome in ("exact", "valid_incorrect", "invalid_output", "timeout", "provider_error", "runtime_error")}
        summary[config] = {
            "cases": len(subset),
            "valid_json_shape": sum(row["valid"] for row in subset),
            "valid_json_shape_pct": round(100 * sum(row["valid"] for row in subset) / len(subset), 2) if subset else 0,
            "exact_plan": sum(row["exact"] for row in subset),
            "exact_plan_pct": round(100 * sum(row["exact"] for row in subset) / len(subset), 2) if subset else 0,
            "outcomes": outcomes,
            "timeouts": outcomes["timeout"],
            "repair_count": sum(row["repair_count"] for row in subset),
            "mean_latency_ms": round(sum(row["latency_ms"] or 0 for row in subset) / len(subset), 3),
            "input_tokens": sum(row["input_tokens"] or 0 for row in subset),
            "output_tokens": sum(row["output_tokens"] or 0 for row in subset),
            "by_category": {},
        }
        for category in categories:
            group = [row for row in subset if row["category"] == category]
            if group:
                summary[config]["by_category"][category] = {
                    "cases": len(group),
                    "exact": sum(row["exact"] for row in group),
                    "exact_pct": round(100 * sum(row["exact"] for row in group) / len(group), 2) if group else 0,
                    "outcomes": {outcome: sum(row.get("outcome") == outcome for row in group)
                                 for outcome in outcomes},
                }
    return summary


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", default=resolve_default_model())
    parser.add_argument("--base-url", default="http://127.0.0.1:11434")
    parser.add_argument("--runs", type=int, default=1)
    parser.add_argument("--timeout", type=float, default=30)
    args = parser.parse_args()

    cases = json.loads(CASES.read_text(encoding="utf-8"))
    rows = []

    for prompt in ("v1", "v2", "v3"):
        for few_shot in (False, True):
            config = f"model={args.model}|prompt={prompt}|few_shot={few_shot}|temperature=0|seed=34"
            interpreter = OllamaInterpreter(ModelSettings(
                model=args.model,
                base_url=args.base_url,
                prompt=prompt,
                few_shot=few_shot,
                temperature=0.0,
                seed=34,
            ))
            for run in range(args.runs):
                for case in cases:
                    expected = case.get("expected_by_prompt", {}).get(prompt, case["expected"])
                    row = run_case(interpreter, case, config, expected=expected, timeout=args.timeout)
                    row["run"] = run + 1
                    rows.append(row)

    summary = summarize(rows)
    OUTPUT.write_text("".join(json.dumps(row, ensure_ascii=True) + "\n" for row in rows), encoding="utf-8")
    SUMMARY.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
