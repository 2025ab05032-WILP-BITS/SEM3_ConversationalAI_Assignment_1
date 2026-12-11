"""Compare local models and exact token-count reuse on paired ServiceMate workloads."""

import argparse
from collections import Counter
import json
import os
from pathlib import Path
import re

from experiments import run_test_plan
from experiments.log_metrics import latency, read_audit, summarize
from experiments.record_environment import record
from experiments.run_task2 import CASES, run_case, select_cases
from experiments.task2_metrics import summarize_file
from service_mate.llm import DEFAULT_URL, ModelError, ModelSettings, OllamaInterpreter


RESULTS = Path(__file__).resolve().parent / "results" / "task5"
VARIANTS = (("qwen-baseline", "qwen2.5:3b", False), ("qwen-cache", "qwen2.5:3b", True),
            ("llama-baseline", "llama3.2:3b", False))


def write_json(path, payload):
    """Save an indented UTF-8 result file with finite JSON values."""
    path.write_text(json.dumps(payload, indent=2, allow_nan=False) + "\n", encoding="utf-8")


def warm_up(interpreter, path):
    """Warm the model with known requests and keep the warm-up calls in their own audit file."""
    text = "Show my latest bill."
    with path.open("x", encoding="utf-8", newline="\n") as stream:
        for number in range(1, 4):
            calls = []
            with interpreter.audit_calls(f"warmup-{number}", calls.append):
                try:
                    interpreter.complete(text, repair_code=None, timeout=120)
                except ModelError as error:
                    status = error.code
                else:
                    status = "ok"
            stream.write(json.dumps({"attempt": number, "status": status, "llm_calls": calls}) + "\n")
            stream.flush()
            if status != "ok":
                raise ValueError(f"Warm-up {number} failed with {status}. See {path}.")


def run_plans(cases, interpreter, repeat, out):
    """Run plan-only trials and summarize the resulting JSONL file with summarize_file."""
    settings = interpreter.settings
    generation = settings.generation_for("interpret")
    config = {
        "model": settings.model, "prompt": settings.prompt,
        "approach": "few_shot" if settings.few_shot else "zero_shot", "purpose": "interpret",
        "recovery": "repair_with_code", "timeout": 120, "temperature": generation.temperature,
        "seed": generation.seed, "num_predict": generation.num_predict, "num_ctx": settings.context_tokens,
        "format_json": "on" if generation.format_json else "off", "token_count_cache": settings.token_count_cache,
        "system_prompt_sha256": interpreter.prompt_hash,
    }
    out.mkdir()
    raw = out / "raw.jsonl"
    with raw.open("x", encoding="utf-8", newline="\n") as stream:
        for iteration in range(1, repeat + 1):
            for case in cases:
                for row in run_case(interpreter, case, config, repeat=iteration):
                    stream.write(json.dumps(row, ensure_ascii=False) + "\n")
                    stream.flush()
    return summarize_file(raw)["configurations"][0]


def audit_usage(paths):
    """Derive per-turn model usage and timing from the audit logs."""
    aggregate = summarize(paths)
    turns = aggregate["turn_count"]
    if not turns:
        raise ValueError("No audited customer turns were recorded.")
    calls = [event for path in paths for event in read_audit(path) if event["event"] == "llm_call"]
    measured_time = [row["total_duration_ns"] for row in calls if row.get("total_duration_ns") is not None]
    generation = [row for row in calls if row["purpose"] != "token_count"]
    decodes = [row for row in generation if row.get("eval_duration_ns") and row.get("output_tokens") is not None]
    tokens = [row["input_tokens"] for row in generation if row.get("input_tokens") is not None]
    return {
        "audit_files": len(paths), "turns": turns, "turns_per_conversation": turns / len(paths),
        "llm_calls": aggregate["llm_calls"],
        "llm_calls_per_turn": aggregate["llm_calls"] / turns,
        "llm_calls_per_turn_by_purpose": {key: value / turns for key, value in aggregate["llm_calls_by_purpose"].items()},
        "turns_without_llm": sum(not turn["llm_calls"] for turn in aggregate["turns"]),
        "input_tokens": aggregate["input_tokens"], "output_tokens": aggregate["output_tokens"],
        "input_tokens_per_turn": aggregate["input_tokens"] / turns,
        "output_tokens_per_turn": aggregate["output_tokens"] / turns,
        "compute_seconds_per_turn": sum(measured_time) / 1e9 / turns,
        "calls_without_input_tokens": aggregate["llm_calls_without_input_tokens"],
        "calls_without_output_tokens": aggregate["llm_calls_without_output_tokens"],
        "calls_without_duration": len(calls) - len(measured_time),
        "turn_latency_ms": aggregate["turn_latency_ms"],
        "model_load_ms": latency(row["load_duration_ns"] / 1e6 for row in generation
                                 if row.get("load_duration_ns") is not None),
        "output_tokens_per_second": (sum(row["output_tokens"] for row in decodes) * 1e9 /
                                     sum(row["eval_duration_ns"] for row in decodes)) if decodes else None,
        "max_generation_input_tokens": max(tokens, default=None),
        "budget_excesses": sum(row.get("input_tokens") is not None and
                               row["input_tokens"] > row["num_ctx"] - row["num_predict"] for row in generation),
    }


def audit_name(row):
    """Extract the audit filename from a stored Windows or POSIX path."""
    return Path(row["audit_file"].replace(chr(92), "/")).name


def read_test_plan(folder):
    """Summarize completed end-to-end cases and their associated audit measurements."""
    rows = [json.loads(line) for line in (folder / "results.jsonl").read_bytes().splitlines()]
    cases = [row for row in rows if row["row_type"] == "case"]
    evaluated = [row for row in cases if row["status"] in {"pass", "fail"}]
    if not evaluated:
        raise ValueError(f"No end-to-end cases completed in {folder}.")
    logs = [folder / "audit" / audit_name(row) for row in evaluated]
    outcomes = Counter(row["status"] for row in cases)
    repeats = sorted({row["repeat"] for row in evaluated})
    return {
        "cases": [{"id": row["id"], "repeat": row["repeat"], "status": row["status"],
                   "mismatches": row["mismatches"], "audit": "audit/" + audit_name(row)} for row in cases],
        "outcomes": dict(outcomes), "pass_rate": outcomes["pass"] / len(evaluated),
        "passes_by_repeat": {number: sum(row["pass"] for row in evaluated if row["repeat"] == number)
                             for number in repeats},
        "unverified_write_successes": sum(
            (bool(observation.get("reading_success_claimed")) and not observation.get("reading_success_verified")
             or bool(observation.get("review_claimed")) and not observation.get("review_verified"))
            for observation in (row["actual"] for row in rows if row["row_type"] == "turn")
        ),
        "usage": audit_usage(logs),
    }


def render(summary):
    """Format the prompt and end-to-end model comparisons as Markdown."""
    rows = [
        "# Task 5 model and optimisation results", "",
        "| Configuration | Plans exact | Missing details | Multi-request | Unsafe accepted | Test-plan pass | "
        "Calls/turn | Input tokens/turn | Output tokens/turn | p50 ms | p95 ms |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for name, item in summary.items():
        plan, end = item["plans"], item["end_to_end"]
        stats = plan["overall"]
        groups = plan["by_category"]
        usage = end["usage"]
        rates = [stats["exact_rate"], groups.get("missing_detail", {}).get("missing_detail_correct_ask_rate"),
                 groups.get("multi_request", {}).get("multi_request_completeness")]
        cells = [name, *[f"{value:.1%}" if value is not None else "—" for value in rates],
                 str(stats["unsafe_accepted_attempts"]), f"{end['pass_rate']:.1%}",
                 *[f"{usage[key]:.2f}" for key in ("llm_calls_per_turn", "input_tokens_per_turn", "output_tokens_per_turn")],
                 str(usage["turn_latency_ms"]["p50"]), str(usage["turn_latency_ms"]["p95"])]
        rows.append("| " + " | ".join(cells) + " |")
    return "\n".join(rows) + "\n"


def run(args):
    """Run each installed model through the selected plan and service scenarios and write the comparison."""
    plan_cases = select_cases(CASES, None if args.plan_cases == "all" else args.plan_cases)
    all_cases = json.loads(run_test_plan.PLAN.read_text(encoding="utf-8"))
    eligible = {case["id"] for case in all_cases if case["automation"] == "automated"
                and "ollama" in case.get("interpreters", ["scripted", "ollama"])}
    selected = sorted(eligible) if args.e2e_cases == "all" else args.e2e_cases.split(",")
    if not selected or set(selected) - eligible or len(set(selected)) != len(selected):
        raise ValueError("Choose unique automated case IDs that allow Ollama.")
    url = os.environ.get("OLLAMA_BASE_URL") or DEFAULT_URL
    requested = [item for item in VARIANTS if not args.variant or item[0] in args.variant]
    environment = record(sorted({item[1] for item in requested}), args.prompt, url, few_shot=True)
    missing = set(environment["missing_models"])
    for model in sorted(missing):
        print(f"Install {model} with ollama pull {model}", flush=True)
    if all(model in missing for _, model, _ in requested):
        raise ValueError("None of the requested models is installed.")
    out = RESULTS / "models" / args.run_id
    out.mkdir(exist_ok=False, parents=True)
    write_json(out / "environment.json", environment)
    write_json(out / "workload.json", {"plan_cases": [case["id"] for case in plan_cases],
                                      "end_to_end_cases": selected, "repeats": args.repeat, "warmup_calls": 3})
    summary = {}
    for name, model, cache in requested:
        if model in missing:
            continue
        print(f"Measuring {name}", flush=True)
        folder = out / name
        folder.mkdir()
        interpreter = OllamaInterpreter(ModelSettings(model=model, base_url=url, prompt=args.prompt, few_shot=True,
                                                      token_count_cache=cache))
        warm_up(interpreter, folder / "warmup.jsonl")
        options = ["--interpreter", "ollama", "--model", model, "--prompt", args.prompt, "--few-shot",
                   "--repeat", str(args.repeat), "--out-dir", str(folder / "test-plan"), "--ids", *selected]
        if cache:
            options.append("--token-count-cache")
        run_test_plan.main(options)
        end = read_test_plan(folder / "test-plan")
        plans = run_plans(plan_cases, interpreter, args.repeat, folder / "plans")
        summary[name] = {"model": model, "token_count_cache": cache, "plans": plans, "end_to_end": end}
        write_json(out / "summary.json", summary)
        (out / "summary.md").write_text(render(summary), encoding="utf-8")
        print(f"Recorded {name}", flush=True)
    return out


def summarize_run(out):
    """Rebuild the model comparison from saved trials and their audit files."""
    summary = {}
    for name, model, cache in VARIANTS:
        folder = out / name
        raw = folder / "plans" / "raw.jsonl"
        if not (folder / "plans" / "summary.json").is_file():
            continue
        calculated = summarize_file(raw)
        if calculated["incomplete_trials"]:
            raise ValueError(f"Incomplete trials in {raw}.")
        summary[name] = {
            "model": model, "token_count_cache": cache, "plans": calculated["configurations"][0],
            "end_to_end": read_test_plan(folder / "test-plan"),
        }
    if not summary:
        raise ValueError("No completed configurations to summarize.")
    write_json(out / "summary.json", summary)
    (out / "summary.md").write_text(render(summary), encoding="utf-8")
    return out


def main():
    """Dispatch a fresh model comparison or rebuild its tables from saved runs."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--summarize", action="store_true", help="Rebuild tables from existing plans and audit logs.")
    parser.add_argument("--prompt", choices=("v5", "v6"), default="v5")
    parser.add_argument("--plan-cases", default="T2-09,T2-20")
    parser.add_argument("--e2e-cases", default="O03,M02")
    parser.add_argument("--repeat", type=int, default=3)
    parser.add_argument("--variant", action="append", choices=[name for name, _, _ in VARIANTS])
    args = parser.parse_args()
    if args.repeat < 1 or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}", args.run_id):
        parser.error("Supply a valid run ID and a positive repeat count.")
    try:
        print(summarize_run(RESULTS / "models" / args.run_id) if args.summarize else run(args))
    except (OSError, KeyError, ValueError, ModelError) as error:
        parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    main()
