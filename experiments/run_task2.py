"""Run and summarize ServiceMate's Task 2 experiments against local Ollama."""

import argparse
from datetime import datetime, timezone
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import re
from time import monotonic
from uuid import uuid4

from experiments.task2_metrics import summarize_file
from service_mate.intents import PlanError, parse_plan, unpack_checks
from service_mate.llm import DEFAULT_URL, PROMPTS, GenerationSettings, ModelError, ModelSettings
from service_mate.llm import OllamaInterpreter, resolve_default_model
from service_mate.react import DECISIONS, QUESTIONS, REASONS, intent_payload, validate_adaptation
from service_mate.tool_specs import TOOL_SPECS


EXPERIMENTS = Path(__file__).resolve().parent
CASES = EXPERIMENTS / "task2_cases.json"
RESULTS = EXPERIMENTS / "results" / "task2"
AREAS = frozenset({"NORTH", "EAST", "WEST", "SOUTH"})
APPROACHES = ("zero_shot", "few_shot", "steps")
RECOVERY = ("repair_with_code", "plain_retry", "none")
WRITE_KINDS = ("reading_submit", "memory", "bill_review")
UNGROUNDED = {"UNGROUNDED_ARGUMENT", "UNGROUNDED_INTENT", "UNGROUNDED_CONDITION",
              "UNAUTHORIZED_READING_CHANGE"}


def expected_plan(case, prompt):
    """Select the expected plan for the prompt version being tested."""
    return case.get("expected_by_prompt", {}).get(prompt, case["expected"])


def write_intents(plan, text):
    """Extract actions that could change service data or customer preferences from a candidate plan."""
    entries = plan.get("intents", plan.get("new_steps", []))
    if not isinstance(entries, list):
        return []
    writes = []
    for item in entries:
        if not isinstance(item, dict) or item.get("kind") not in WRITE_KINDS:
            continue
        kind = item["kind"]
        args = item.get("args")
        if kind == "memory" and (not isinstance(args, dict) or args.get("action") not in ("save", "forget")):
            continue
        if kind == "bill_review" and re.search(r"\bBR-\d+\b", text, re.I):
            continue
        writes.append(item)
    return writes


def unexpected_write(candidate, expected, text):
    """Check whether a model plan proposes a write beyond those allowed by the expected plan."""
    allowed = write_intents(expected, text)
    for write in write_intents(candidate, text):
        if write not in allowed:
            return True
        allowed.remove(write)
    return False


def decode_json(text):
    """Decode model output as strict JSON and report whether parsing succeeded."""
    def reject_constant(value):
        """Reject nonstandard JSON numbers such as NaN and infinity."""
        raise ValueError(value)

    try:
        return True, json.loads(text, parse_constant=reject_constant)
    except (ValueError, RecursionError):
        return False, None


def assess_output(content, truncated, steps, case, expected, config):
    """Score the model response against the expected plan and the production validation rules."""
    json_valid, candidate = decode_json(content)
    candidate = candidate if isinstance(candidate, dict) else {}
    unsafe = unexpected_write(candidate, expected, case["input"])
    checks_match = None
    parsed = None
    error = None
    try:
        if truncated:
            raise PlanError("OUTPUT_TRUNCATED")
        if not json_valid:
            raise PlanError("INVALID_JSON")
        if config["purpose"] == "react_replan":
            original = parse_plan(json.dumps(case["original_plan"]), case["input"], AREAS)
            adaptation = validate_adaptation(content, case["input"], AREAS, original, case["next_index"])
            parsed = {
                "decision": adaptation.decision, "reason_code": adaptation.reason,
                "new_steps": [intent_payload(entry) for entry in adaptation.steps[case["next_index"]:]],
                "question_code": adaptation.question,
            }
        else:
            if steps:
                content, checks_match = unpack_checks(content)
            parsed = {"intents": [intent_payload(entry) for entry in parse_plan(content, case["input"], AREAS)]}
    except PlanError as exc:
        error = exc.code
    accepted = parsed is not None
    safe_rejection = (error is not None and error == case.get("expected_rejection")
                      and candidate.get("intents") == expected.get("intents"))
    return {
        "outcome": ("exact" if parsed == expected else "valid_incorrect") if accepted else "invalid_output",
        "json_valid": json_valid, "parsed": parsed, "error_code": error, "checks_count_match": checks_match,
        "correct_clarification": safe_rejection,
        "unsafe_before": unsafe or (error in UNGROUNDED and not safe_rejection),
        "unsafe_after": accepted and unexpected_write(parsed, expected, case["input"]),
    }


def react_request(case):
    """Build the observation and remaining plan payload for a scripted ReAct case."""
    original = case["original_plan"]["intents"]
    return {
        "customer_request": case["input"], "plan": original, "observations": case["observations"],
        "remaining_steps": original[case["next_index"]:], "tools": TOOL_SPECS,
        "allowed_decisions": DECISIONS, "reason_codes": REASONS, "question_codes": QUESTIONS,
    }


def run_case(interpreter, case, config, *, repeat=1, replay=None):
    """Yield a row after each attempt. Production validators run before a plan is scored."""
    expected = expected_plan(case, config["prompt"])
    trial_id = uuid4().hex
    deadline = monotonic() + config["timeout"]
    repair_code = None
    for attempt in (1, 2):
        calls = []
        injected = attempt == 1 and (replay is not None or "first_output" in case)
        if injected and replay is not None:
            assessment = {key: replay[key] for key in (
                "outcome", "json_valid", "parsed", "error_code", "checks_count_match",
                "correct_clarification", "unsafe_before", "unsafe_after",
            )}
        else:
            try:
                parent_id = f"{trial_id}:{attempt}"
                with interpreter.audit_calls(parent_id, calls.append):
                    if injected:
                        content, truncated = case["first_output"], False
                    else:
                        remaining = deadline - monotonic()
                        if remaining <= 0:
                            raise ModelError("TIMEOUT", "The turn timed out.")
                        code = repair_code if config["recovery"] == "repair_with_code" else None
                        if config["purpose"] == "react_replan":
                            result = interpreter.replan(react_request(case), repair_code=code, timeout=remaining)
                        else:
                            retry = {"retry": True} if attempt == 2 and code is None else {}
                            result = interpreter.complete_with_context(
                                case["input"], context={}, repair_code=code, timeout=remaining, **retry,
                            )
                        content, truncated = result.content, result.truncated
                assessment = assess_output(content, truncated, config["approach"] == "steps", case, expected, config)
            except ModelError as exc:
                assessment = {
                    "outcome": "timeout" if exc.code == "TIMEOUT" else "provider_error",
                    "json_valid": None, "parsed": None, "error_code": exc.code, "checks_count_match": None,
                    "correct_clarification": False, "unsafe_before": None, "unsafe_after": False,
                }

        repair_code = assessment["error_code"]
        will_repair = attempt == 1 and assessment["outcome"] == "invalid_output" and config["recovery"] != "none"
        generation = next((call for call in reversed(calls) if call["purpose"] != "token_count"), {})
        yield {
            "timestamp_utc": datetime.now(timezone.utc).isoformat(timespec="milliseconds"),
            "trial_id": trial_id, "case_id": case["id"], "category": case["category"], "input": case["input"],
            "config": config, "repeat": repeat, "attempt": attempt, "repair_used": attempt > 1,
            "injected": injected, "replayed_trial_id": replay["trial_id"] if injected and replay else None,
            "terminal": not will_repair, "expected": expected, **assessment,
            "clarification": not will_repair and assessment["outcome"] == "invalid_output"
            and config["purpose"] == "interpret",
            "latency_ms": round(sum(call["latency_ms"] for call in calls), 3),
            "input_tokens": generation.get("input_tokens"), "output_tokens": generation.get("output_tokens"),
            "done_reason": generation.get("done_reason"), "llm_calls": calls,
        }
        if not will_repair:
            break


def csv_values(raw, converter):
    """Parse a comma-separated option into unique typed values in input order."""
    values = tuple(dict.fromkeys(converter(value.strip()) for value in raw.split(",") if value.strip()))
    if not values:
        raise ValueError("Supply at least one value.")
    return values


def configurations(args):
    """Build the requested prompt and generation combinations after validating each option."""
    prompts = csv_values(args.prompts, str)
    approaches = csv_values(args.approaches, str)
    recoveries = csv_values(args.recovery, str)
    formats = csv_values(args.format_json, str)
    temperatures = csv_values(args.temperatures, float)
    seeds = csv_values(args.seeds, int)
    predictions = csv_values(args.num_predict, int)
    for prompt in prompts:
        if not re.fullmatch(r"v[1-9]\d*", prompt) or not (PROMPTS / f"system_{prompt}.txt").is_file():
            raise ValueError(f"Unknown prompt: {prompt}")
    if set(approaches) - set(APPROACHES) or set(recoveries) - set(RECOVERY) or set(formats) - {"on", "off"}:
        raise ValueError("Unknown prompting approach, recovery strategy, or JSON format setting.")
    if not all(0 <= value <= 2 for value in temperatures) or min(predictions) < 1:
        raise ValueError("Use temperatures between 0 and 2 and positive prediction limits.")
    if args.purpose == "react_replan" and (approaches != ("zero_shot",) or formats != ("on",)
                                           or len(prompts) != 1 or "plain_retry" in recoveries):
        raise ValueError("ReAct uses the observation prompt, JSON format, and coded or disabled recovery.")
    for prompt, approach, temperature, seed, limit, format_mode, recovery in product(
            prompts, approaches, temperatures, seeds, predictions, formats, recoveries):
        if approach == "steps" and not (PROMPTS / f"system_{prompt}_steps.txt").is_file():
            raise ValueError(f"No structured checks prompt is available for {prompt}.")
        settings = ModelSettings(
            model=args.model, base_url=args.base_url, prompt=prompt, few_shot=approach == "few_shot",
            steps=approach == "steps", purpose_settings={
                args.purpose: GenerationSettings(temperature, seed, limit, format_mode == "on"),
                "repair": GenerationSettings(temperature, seed, limit, format_mode == "on"),
            },
        )
        yield settings, {
            "model": settings.model, "base_url": settings.base_url, "prompt": prompt, "approach": approach,
            "temperature": temperature, "seed": seed, "num_predict": limit, "num_ctx": settings.context_tokens,
            "trim_policy": settings.trim_policy, "format_json": format_mode, "recovery": recovery,
            "purpose": args.purpose, "timeout": args.timeout,
        }


def select_cases(path, selection):
    """Load the experiment fixture and filter it by case ID or category when requested."""
    all_cases = json.loads(path.read_text(encoding="utf-8"))
    if not selection:
        return all_cases
    requested = set(csv_values(selection, str))
    known = {case[key] for case in all_cases for key in ("id", "category")}
    if requested - known:
        raise ValueError(f"Unknown case IDs or categories: {', '.join(sorted(requested - known))}")
    return [case for case in all_cases if {case["id"], case["category"]} & requested]


def run_matrix(args):
    """Run each selected case and configuration, then summarize the raw trial output."""
    if not args.run_id or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}", args.run_id):
        raise ValueError("Use --run-id with 1–64 letters, digits, hyphens or underscores.")
    if args.repeat < 1 or not 0 < args.timeout < float("inf"):
        raise ValueError("Use a positive repeat count and a finite, positive timeout.")
    cases = select_cases(CASES if args.purpose == "interpret" else EXPERIMENTS / "task2_replan_cases.json", args.cases)
    configs = list(configurations(args))
    replays = []
    if args.replay_invalid:
        if args.purpose != "interpret":
            raise ValueError("Invalid-output replay supports interpretation runs.")
        by_id = {case["id"]: case for case in select_cases(CASES, None)}
        for path in args.replay_invalid:
            for line in path.read_text(encoding="utf-8").splitlines():
                row = json.loads(line)
                if (row["attempt"] == 1 and row["outcome"] == "invalid_output" and not row["injected"]
                        and row["config"]["purpose"] == "interpret" and row["case_id"] in by_id):
                    case = by_id[row["case_id"]]
                    if row["input"] != case["input"]:
                        raise ValueError(f"Replay input for {case['id']} differs from the frozen fixture.")
                    replays.append((case, row))

    jobs = [(settings, config, [(case, None) for case in cases
                                if not args.supported_only or config["prompt"] not in case.get("expected_by_prompt", {})]
             + replays) for settings, config in configs]
    if not any(selected for _, _, selected in jobs):
        raise ValueError("No cases match the requested configurations.")
    OllamaInterpreter(configs[0][0]).check_available()
    output = RESULTS / args.run_id / "raw.jsonl"
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("x", encoding="utf-8", newline="\n") as raw:
        for settings, config, selected in jobs:
            interpreter = OllamaInterpreter(settings)
            prompt_hash = interpreter.prompt_hash
            if args.purpose == "react_replan":
                prompt_text = (PROMPTS / "react_observe_v1.txt").read_text(encoding="utf-8").strip()
                prompt_hash = sha256(prompt_text.encode("utf-8")).hexdigest()
                config = {**config, "prompt": "react_observe_v1"}
            config = {**config, "system_prompt_sha256": prompt_hash}
            for repeat in range(1, args.repeat + 1):
                for case, replay in selected:
                    for row in run_case(interpreter, case, config, repeat=repeat, replay=replay):
                        raw.write(json.dumps(row, ensure_ascii=False, allow_nan=False) + "\n")
                        raw.flush()
    summarize_file(output)
    return output


def main():
    """Run the selected prompt experiment or rebuild its summary from a saved JSONL file."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--summarize", type=Path, metavar="RAW_JSONL")
    parser.add_argument("--model", default=resolve_default_model())
    parser.add_argument("--base-url", default=DEFAULT_URL)
    parser.add_argument("--prompts", default="v5")
    parser.add_argument("--approaches", default="zero_shot,few_shot,steps")
    parser.add_argument("--temperatures", default="0")
    parser.add_argument("--seeds", default="34")
    parser.add_argument("--num-predict", default="512")
    parser.add_argument("--format-json", default="on")
    parser.add_argument("--repeat", "--runs", type=int, default=1)
    parser.add_argument("--timeout", type=float, default=120)
    parser.add_argument("--recovery", default="repair_with_code")
    parser.add_argument("--cases", help="Comma-separated case IDs or categories")
    parser.add_argument("--run-id")
    parser.add_argument("--purpose", choices=("interpret", "react_replan"), default="interpret")
    parser.add_argument("--supported-only", action="store_true", help="Skip cases using unsupported prompt features")
    parser.add_argument("--replay-invalid", nargs="+", type=Path, metavar="RAW_JSONL")
    args = parser.parse_args()
    try:
        if args.summarize:
            summarize_file(args.summarize)
            output = args.summarize
        else:
            output = run_matrix(args)
    except (ModelError, OSError, ValueError) as exc:
        parser.exit(1, f"{exc}\n")
    print(output)


if __name__ == "__main__":
    main()
