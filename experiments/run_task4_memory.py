"""Evaluate current-session memory windows and follow-ups on P01 and P04."""

import argparse
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4

from experiments.task4_evidence import RUNTIME, make_result_dir, model_status, read_case, replay, write_jsonl, write_summary
from service_mate.audit import AuditLog, open_log
from service_mate.db import open_db
from service_mate.intents import IntentKind, PlanError, parse_plan
from service_mate.llm import DEFAULT_URL, ModelError, ModelSettings, OllamaInterpreter, measure_prompt_tokens, resolve_default_model
from service_mate.memory import MemoryStore, estimate_tokens, recall_first_service, retained_slot_sources


WINDOWS = (2, 4, 6, 8)
AREA_QUESTION = "Check that area again."
POLICIES = [("full", None), *((policy, size) for policy in ("recency", "relevance", "summary") for size in WINDOWS)]


def p04_steps():
    """Expose the fixed P04 setup to the Streamlit evidence view."""
    turns = read_case("P04")["sessions"][0]["turns"]
    return tuple(
        (turn["text"], tuple(turn["expect_outcomes"]),
         parse_plan(json.dumps(turn["scripted_plan"]), turn["text"], frozenset()))
        for turn in turns if turn["scripted_plan"] is not None
    )


def latest_area(entries, preferred):
    """Use the most recent retained area, falling back to the approved preference."""
    return next((row["slots"]["area"] for row in reversed(entries) if row.get("slots", {}).get("area")), preferred)


def evaluate(memory, areas, case_id, settings, model, audit):
    """Compare first-service recall and token use across history policies and window sizes."""
    full = memory.short_history(policy="full")
    preferred = memory.get_preference("preferred_area")
    expected_first, expected_area, expected_last = {
        "P01": ("meter_reading", "NORTH", "meter_reading"),
        "P04": ("bill_lookup", "WEST", "outage"),
    }[case_id]
    for policy, limit in POLICIES:
        history = memory.short_history(limit, policy, current_intents=["outage_lookup"])
        kept = {row["turn_index"] for row in history if "turn_index" in row}
        omitted = [{"turn_index": row["turn_index"], "slot_keys": sorted(row["slots"])}
                   for row in full if row["turn_index"] not in kept]
        estimated_area = latest_area(history, preferred)
        live_area_match, actual_tokens, error = None, None, None
        if model is not None:
            def log(event):
                """Write the model event for the current memory comparison to the audit log."""
                audit.emit("llm_call", **event)
            try:
                actual_tokens = measure_prompt_tokens(settings, json.dumps(history, ensure_ascii=False, separators=(",", ":")),
                                                      on_llm_call=log, prompt_hash=model.prompt_hash)
                with model.audit_calls(f"{case_id}:{policy}:{limit}", log):
                    result = model.complete_with_context(AREA_QUESTION, repair_code=None, timeout=120, context={
                        "history": history, "saved_preferences": {"preferred_area": preferred} if preferred else {},
                    })
                sources = retained_slot_sources(history, areas, preferred)
                intents = parse_plan(result.content, AREA_QUESTION, areas, memory_sources=sources)
                proposed = next((intent.area or preferred for intent in intents if intent.kind is IntentKind.OUTAGE), None)
                live_area_match = not result.truncated and proposed == expected_area
            except PlanError as exc:
                live_area_match, error = False, exc.code
            except ModelError as exc:
                error = exc.code
        recalled_first = recall_first_service(history)
        yield {"case": case_id, "policy": policy, "window": limit, "retained_turns": sorted(kept),
               "evictions": omitted, "estimated_tokens": estimate_tokens(history), "ollama_tokens": actual_tokens,
               "first_service_correct": recalled_first == expected_first,
               "first_service_unknown": recalled_first is None, "deterministic_area_correct": estimated_area == expected_area,
               "ollama_area_correct": live_area_match, "durable_last_service_correct": memory.last_customer_service() == expected_last,
               "token_or_model_error": error}


def main(argv=None):
    """Run the selected memory cases and write their recall comparison evidence."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", default=resolve_default_model())
    parser.add_argument("--base-url", default=os.environ.get("OLLAMA_BASE_URL", DEFAULT_URL))
    parser.add_argument("--out-dir", type=Path)
    parser.add_argument("--output", type=Path, help="Also write the raw result rows to this JSONL path.")
    parser.add_argument("--estimator-only", action="store_true")
    args = parser.parse_args(argv)
    folder = make_result_dir("stm", args.out_dir)
    RUNTIME.mkdir(exist_ok=True)
    settings = ModelSettings(model=args.model, base_url=args.base_url, prompt="v4")
    skipped = model_status(settings, args.estimator_only)
    model = None if skipped else OllamaInterpreter(settings)
    records = []
    with TemporaryDirectory(dir=RUNTIME) as temporary, open_log(folder / "ollama.audit.jsonl") as output:
        audit = AuditLog(output, uuid4().hex)
        for case_id in ("P01", "P04"):
            case = read_case(case_id)
            session = case["sessions"][0]
            if case_id == "P04":
                session["turns"] = session["turns"][:6]
            case["sessions"] = [session]
            database = Path(temporary) / f"{case_id}.sqlite"
            _, session_id = replay(case, database, folder / f"{case_id}.audit.jsonl", settings)
            with open_db(database) as connection:
                memory = MemoryStore(connection, case["customer"], session_id)
                areas = frozenset(row[0] for row in connection.execute("SELECT area_id FROM areas"))
                records.extend(evaluate(memory, areas, case_id, settings, model, audit))

    path = folder / "results.jsonl"
    write_jsonl(path, records)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        write_jsonl(args.output, records)
    lines = ["# Task 4 short-term memory comparison", "", "[Source results](results.jsonl).", ""]
    if skipped:
        lines.extend([skipped, ""])
    lines.extend(["| Case | Policy | Window | Estimated tokens | Ollama tokens | First service | Recent area (scripted) | Recent area (Ollama) | Durable last service |",
                  "| --- | --- | ---: | ---: | ---: | --- | --- | --- | --- |"])
    for row in records:
        values = [row[key] for key in ("case", "policy", "window", "estimated_tokens", "ollama_tokens",
                                       "first_service_correct", "deterministic_area_correct", "ollama_area_correct",
                                       "durable_last_service_correct")]
        lines.append("| " + " | ".join(str(value) if value is not None else "—" for value in values) + " |")
    write_summary(folder, {"model": args.model, "live_status": skipped or "available", "rows": records}, lines)
    print(folder / "summary.md")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
