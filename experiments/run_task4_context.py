"""Compare token clipping and benchmark the configured model's prompt budget."""

import argparse
from dataclasses import replace
from datetime import date
from math import ceil
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic
from uuid import uuid4

from experiments.log_metrics import read_audit
from experiments.task4_evidence import RESULTS, RUNTIME, make_result_dir, model_status, read_case, replay, write_jsonl, write_summary
from experiments.task4_stress import PROTECTED, STRESS_POLICIES, compare_estimated
from service_mate.agent import Agent
from service_mate.audit import AuditLog, open_log
from service_mate.db import open_db
from service_mate.intents import IntentKind, PlanError, parse_plan
from service_mate.llm import DEFAULT_URL, ModelError, ModelSettings, OllamaInterpreter, measure_prompt_tokens, resolve_default_model
from service_mate.memory import retained_slot_sources


PARTS = ("system_rules", "saved_preferences", "long_term", "history", "tool_outputs", "current_turn", "repair")
TARGETS = (1024, 2048, 4096, 8192)
SAMPLE = "The customer is checking electricity service in a synthetic example. "


def timed_samples(settings, audit):
    """Measure model latency across different input and output sizes and audit each sample."""
    wide = replace(settings, context_tokens=max(settings.context_tokens, 9216), reply_tokens=64)
    model = OllamaInterpreter(wide)

    def count(value):
        """Measure tokens with the expanded context settings used by the latency samples."""
        return measure_prompt_tokens(wide, value, on_llm_call=lambda event: audit.emit("llm_call", **event),
                                     prompt_hash=model.prompt_hash)

    system = count(model.system)
    one = max(1, count(SAMPLE))
    for target in TARGETS:
        target_user = max(20, target - system - 64)
        repetitions = max(1, target_user // one)
        actual = count(SAMPLE * repetitions)
        repetitions = max(1, round(repetitions * target_user / max(1, actual)))
        for repeat in range(1, 4):
            started = monotonic()
            row = {"kind": "latency_sample", "target_tokens": target, "repeat": repeat,
                   "system_tokens": system, "actual_prompt_tokens": None, "latency_ms": None}
            try:
                with model.audit_calls(f"latency:{target}:{repeat}", lambda event: audit.emit("llm_call", **event)):
                    result = model.complete(SAMPLE * repetitions, repair_code=None, timeout=120)
                row.update(actual_prompt_tokens=result.input_tokens, latency_ms=round((monotonic() - started) * 1000, 3))
            except ModelError as error:
                row["error"] = error.code
            yield row


def live_stress(settings, parts, areas, audit):
    """Check how each live trimming policy affects prompt fit, protected context, and plan correctness."""
    probe = OllamaInterpreter(settings)
    system_tokens = measure_prompt_tokens(
        settings, probe.system, on_llm_call=lambda event: audit.emit("llm_call", **event), prompt_hash=probe.prompt_hash,
    )
    mandatory_tokens = measure_prompt_tokens(
        settings, json.dumps({key: parts[key] for key in PROTECTED}),
        on_llm_call=lambda event: audit.emit("llm_call", **event), prompt_hash=probe.prompt_hash,
    )
    reply_tokens = 128
    context_tokens = max(256, system_tokens + mandatory_tokens + 64 + reply_tokens + 80)
    budget = context_tokens - reply_tokens
    sources = retained_slot_sources(parts["history"], areas, parts["saved_preferences"].get("preferred_area"))
    for step, policy in enumerate(STRESS_POLICIES, 1):
        model_settings = replace(settings, trim_policy=policy, context_tokens=context_tokens, reply_tokens=reply_tokens)
        model = OllamaInterpreter(model_settings)
        call_id = f"stress:{policy}"
        row = {"kind": "live_stress", "policy": policy, "prompt_budget": budget, "actual_prompt_tokens": None,
               "protected_retained": None, "plan_correct": None, "within_budget": None}
        try:
            with model.audit_calls(call_id, lambda event: audit.emit("llm_call", turn_index=step, **event)):
                result = model.complete_with_context(parts["current_turn"], repair_code=None, timeout=120, context=parts)
            audit.emit("model_end", turn_index=step, call_id=call_id, status="VALID_RESPONSE",
                       input_tokens=result.input_tokens, output_tokens=result.output_tokens,
                       prompt_parts=result.prompt_parts, trimmed_parts=result.trimmed_parts)
            row.update(actual_prompt_tokens=result.input_tokens, prompt_parts=result.prompt_parts,
                       evictions=result.trimmed_parts,
                       protected_retained=all(key in result.prompt_parts for key in PROTECTED),
                       within_budget=result.input_tokens <= budget if result.input_tokens is not None else None)
            try:
                parsed = parse_plan(result.content, parts["current_turn"], areas, memory_sources=sources)
                row["plan_correct"] = (not result.truncated and len(parsed) == 1
                                       and parsed[0].kind is IntentKind.OUTAGE and parsed[0].area == "NORTH")
            except PlanError as error:
                row.update(plan_correct=False, error=error.code)
        except ModelError as error:
            row["error"] = error.code
        yield row


def budget_split(paths, output, skipped):
    """Write recorded token counts by prompt part along with evictions and observed p95 values."""
    events = [(path.name, row) for path in paths for row in read_audit(path)
              if row["event"] == "model_end" and row.get("prompt_parts")]
    lines = ["# Task 4 live prompt budget split", ""]
    if not events:
        lines.append(skipped or "No completed model calls reported prompt part counts.")
    else:
        lines.extend(["| Audit | Turn | " + " | ".join(PARTS) + " | Evictions |",
                      "| --- | ---: | " + " | ".join(["---:"] * len(PARTS)) + " | --- |"])
        for filename, row in events:
            cells = " | ".join(str(row["prompt_parts"].get(part, "—")) for part in PARTS)
            lines.append(f"| {filename} | {row.get('turn_index')} | {cells} | {json.dumps(row.get('trimmed_parts'))} |")
        lines.extend(["", "## Observed p95 by part", ""])
        for part in PARTS:
            values = sorted(row["prompt_parts"][part] for _, row in events if part in row["prompt_parts"])
            if values:
                lines.append(f"- {part} · {values[ceil(0.95 * len(values)) - 1]} tokens")
    output.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main(argv=None):
    """Run the context experiments and write the deterministic and available live results."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", default=resolve_default_model())
    parser.add_argument("--base-url", default=os.environ.get("OLLAMA_BASE_URL", DEFAULT_URL))
    parser.add_argument("--out-dir", type=Path)
    parser.add_argument("--output", type=Path, help="Also write the raw result rows to this JSONL path.")
    parser.add_argument("--session-audit", type=Path, action="append", default=[], help="Add a real audit log for budget split and p95.")
    parser.add_argument("--estimator-only", action="store_true")
    args = parser.parse_args(argv)
    folder = make_result_dir("budget", args.out_dir)
    settings = ModelSettings(model=args.model, base_url=args.base_url, prompt="v4")
    skipped = model_status(settings, args.estimator_only)
    RUNTIME.mkdir(exist_ok=True)
    case = read_case("P06")
    stress = case["sessions"][-1]["turns"].pop()
    audit_path = folder / "ollama.audit.jsonl"
    with TemporaryDirectory(dir=RUNTIME) as temporary, open_log(audit_path) as stream:
        database = Path(temporary) / "stress.sqlite"
        _, session = replay(case, database, folder / "P06.audit.jsonl", settings)
        audit = AuditLog(stream, uuid4().hex)
        with open_db(database) as connection:
            day = date.fromisoformat(case["sessions"][-1]["date"])
            agent = Agent(connection, case["customer"], day, OllamaInterpreter(settings), audit, session_id=session)
            text = stress["text"]
            parts = {**agent._memory_context(text), "current_turn": text, "repair": None}
            areas = agent.areas
        rows = [{"kind": "deterministic_stress", **row} for row in compare_estimated(parts)]
        if not skipped:
            for benchmark in (lambda: live_stress(settings, parts, areas, audit), lambda: timed_samples(settings, audit)):
                try:
                    rows.extend(benchmark())
                except ModelError as error:
                    rows.append({"kind": "live_error", "error": error.code})
    write_jsonl(folder / "results.jsonl", rows)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        write_jsonl(args.output, rows)
    lines = ["# Task 4 token budget comparison", "", "[Source results](results.jsonl).", ""]
    if skipped:
        lines.extend([skipped, "The current configuration is provisional pending a live benchmark.", ""])
    lines.extend(["| Policy | Estimated tokens | Estimated budget | Protected parts retained |",
                  "| --- | ---: | ---: | --- |"])
    for row in rows:
        if row["kind"] == "deterministic_stress":
            lines.append(f"| {row['policy']} | {row['estimated_tokens']} | {row['estimated_budget']} | {row['protected_retained']} |")
    live = [row for row in rows if row["kind"] == "live_stress"]
    if live:
        lines.extend(["", "| Live policy | Prompt tokens | Budget | Protected parts | Valid expected plan |",
                      "| --- | ---: | ---: | --- | --- |"])
        for row in live:
            lines.append(f"| {row['policy']} | {row['actual_prompt_tokens']} | {row['prompt_budget']} | "
                         f"{row['protected_retained']} | {row['plan_correct']} |")
    timing = [row for row in rows if row["kind"] == "latency_sample"]
    if timing:
        lines.extend(["", "| Target | Repeat | Observed prompt tokens | Latency ms |",
                      "| ---: | ---: | ---: | ---: |"])
        for row in timing:
            lines.append(f"| {row['target_tokens']} | {row['repeat']} | {row['actual_prompt_tokens']} | {row['latency_ms']} |")
    split = folder / "budget_split.md"
    budget_split([*args.session_audit, audit_path], split, skipped)
    if folder.parent == (RESULTS / "budget").resolve():
        (RESULTS / "budget_split.md").write_text(split.read_text(encoding="utf-8"), encoding="utf-8")
    write_summary(folder, {"model": args.model, "live_status": skipped or "available",
                           "context_tokens": settings.context_tokens, "reply_tokens": settings.reply_tokens, "rows": rows}, lines)
    print(folder / "summary.md")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
