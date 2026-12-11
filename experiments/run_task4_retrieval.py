"""Evaluate ranked, recency-only and insertion-order retrieval on the dated P05 fixture."""

import argparse
import json
import os
from pathlib import Path
from statistics import mean
from tempfile import TemporaryDirectory
from uuid import uuid4

from experiments.task4_evidence import ROOT, RUNTIME, make_result_dir, model_status, read_case, replay, write_jsonl, write_summary
from service_mate.audit import AuditLog, open_log
from service_mate.db import open_db
from service_mate.llm import DEFAULT_URL, ModelError, ModelSettings, measure_prompt_tokens, resolve_default_model
from service_mate.memory import MemoryStore, estimate_tokens


K = 3
BUDGET = 512
POLICIES = ("ranked", "recency", "insertion")


def item_key(item):
    """Give a retrieved preference or dated event the key used in the expected-result fixture."""
    if item["kind"] == "preference":
        return item["key"]
    return f"{item['kind']}@{item['date']}"


def evaluate(memory, queries, settings, live, audit):
    """Score each retrieval policy against the labelled queries and optionally measure live token use."""
    from datetime import date
    for query in queries:
        date_at_query = date.fromisoformat(query["date"])
        relevant = set(query["relevant"])
        for policy in POLICIES:
            items = memory.retrieve(query["intents"], date_at_query, K, BUDGET, policy=policy)
            found = [item_key(item) for item in items]
            hit_ranks = [index for index, key in enumerate(found, 1) if key in relevant]
            actual_tokens, error = None, None
            if live:
                try:
                    actual_tokens = measure_prompt_tokens(
                        settings, json.dumps(items, ensure_ascii=False, separators=(",", ":")),
                        on_llm_call=lambda event: audit.emit("llm_call", **event),
                    )
                except ModelError as exc:
                    error = exc.code
            yield {"query": query["id"], "date": query["date"], "policy": policy, "k": K,
                   "retrieved": found, "relevant": sorted(relevant),
                   "precision_at_k": len(hit_ranks) / K,
                   "recall_at_k": len(relevant & set(found)) / len(relevant) if relevant else None,
                   "reciprocal_rank": 1 / hit_ranks[0] if hit_ranks else 0,
                   "estimated_tokens": estimate_tokens(items), "ollama_tokens": actual_tokens, "error": error}


def main(argv=None):
    """Prepare dated memory fixtures and record the results of the retrieval comparison."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", default=resolve_default_model())
    parser.add_argument("--base-url", default=os.environ.get("OLLAMA_BASE_URL", DEFAULT_URL))
    parser.add_argument("--out-dir", type=Path)
    parser.add_argument("--output", type=Path, help="Also write the raw result rows to this JSONL path.")
    parser.add_argument("--estimator-only", action="store_true")
    args = parser.parse_args(argv)
    settings = ModelSettings(model=args.model, base_url=args.base_url, prompt="v4")
    skipped = model_status(settings, args.estimator_only)
    folder = make_result_dir("ltm", args.out_dir)
    RUNTIME.mkdir(exist_ok=True)
    case = read_case("P05")
    queries = json.loads((ROOT / "data" / "task4_retrieval_queries.json").read_text(encoding="utf-8"))
    with TemporaryDirectory(dir=RUNTIME) as temporary, open_log(folder / "ollama.audit.jsonl") as output:
        database = Path(temporary) / "P05.sqlite"
        _, session = replay(case, database, folder / "P05.audit.jsonl", settings)
        with open_db(database) as connection:
            memory = MemoryStore(connection, case["customer"], session)
            rows = list(evaluate(memory, queries, settings, not skipped, AuditLog(output, uuid4().hex)))
    write_jsonl(folder / "results.jsonl", rows)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        write_jsonl(args.output, rows)
    averages = {}
    fields = ("precision_at_k", "recall_at_k", "reciprocal_rank", "estimated_tokens", "ollama_tokens")
    lines = ["# Task 4 long-term retrieval comparison", "", "[Source results](results.jsonl).", ""]
    if skipped:
        lines.extend([skipped, ""])
    lines.extend(["| Policy | Precision@k | Recall@k | MRR | Mean estimated tokens | Mean Ollama tokens |",
                  "| --- | ---: | ---: | ---: | ---: | ---: |"])
    for policy in POLICIES:
        matching = [row for row in rows if row["policy"] == policy]
        values = {}
        for field in fields:
            samples = [row[field] for row in matching if row[field] is not None]
            values[field] = mean(samples) if samples else None
        averages[policy] = values
        lines.append(f"| {policy} | " + " | ".join(f"{value:.3f}" if value is not None else "—"
                                                  for value in values.values()) + " |")
    write_summary(folder, {"model": args.model, "live_status": skipped or "available", "policies": averages}, lines)
    print(folder / "summary.md")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
