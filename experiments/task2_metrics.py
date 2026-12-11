"""Rebuild Task 2 metrics from append-only attempt records."""

from collections import Counter, defaultdict
from hashlib import sha256
import json
from pathlib import Path
from statistics import mean, pvariance

from experiments.log_metrics import latency as latency_summary


def rate(numerator, denominator):
    """Calculate a rounded proportion when the experiment has a denominator."""
    return round(numerator / denominator, 6) if denominator else None


def counts(plan):
    """Count the occurrences of each intent kind in a candidate plan."""
    return Counter(entry["kind"] for entry in (plan or {}).get("intents", ()))


def slot_counts(plan):
    """Count each intent argument by its kind, name, and value for matching."""
    slots = Counter()
    for entry in (plan or {}).get("intents", ()):
        for name, value in entry["args"].items():
            slots[entry["kind"], name, value] += 1
    return slots


def is_unsupported(plan):
    """Detect the explicit unsupported-plan response."""
    return counts(plan) == {"unsupported": 1}


def measure(trials):
    """Aggregate plan accuracy, repair behavior, latency, and token usage across trials."""
    first = [attempts[0] for attempts in trials]
    finals = [attempts[-1] for attempts in trials]
    rows = [row for attempts in trials for row in attempts]
    repairs = [row for row in rows if row["repair_used"]]
    interpretation = [row for row in finals if row["config"]["purpose"] == "interpret"]
    kind_tp = expected_kinds = actual_kinds = slot_correct = slots = 0
    for row in interpretation:
        expected, actual = counts(row["expected"]), counts(row["parsed"])
        kind_tp += sum((expected & actual).values())
        expected_kinds += sum(expected.values())
        actual_kinds += sum(actual.values())
        expected_slots, actual_slots = slot_counts(row["expected"]), slot_counts(row["parsed"])
        slot_correct += sum((expected_slots & actual_slots).values())
        slots += sum((expected_slots | actual_slots).values())

    out_expected = [row for row in interpretation if is_unsupported(row["expected"])]
    out_predicted = [row for row in interpretation if is_unsupported(row["parsed"])]
    out_correct = sum(is_unsupported(row["parsed"]) for row in out_expected)
    missing = [row for row in interpretation if row["category"] == "missing_detail"]
    multi = [row for row in interpretation if row["category"] == "multi_request"]
    turn_latency = latency_summary([round(sum(row["latency_ms"] for row in attempts), 3)
                                    for attempts in trials])
    repair_latency = latency_summary([row["latency_ms"] for row in repairs])
    provider_calls = [call for row in rows for call in row["llm_calls"]]
    generations = [call for call in provider_calls if call["purpose"] != "token_count"]
    checked = [row["checks_count_match"] for row in rows if row["checks_count_match"] is not None]
    unsafe_observed = [row["unsafe_before"] for row in first if row["unsafe_before"] is not None]

    def tokens(source, key):
        """Sum available token counts for the selected attempts."""
        values = [row[key] for row in source if row[key] is not None]
        return sum(values) if values else None

    def per_trial(key):
        """Average token totals over the trials that reported measurements."""
        values = [value for attempts in trials if (value := tokens(attempts, key)) is not None]
        return round(mean(values), 3) if values else None

    size = len(finals)
    return {
        "trials": size,
        "outcomes": dict(sorted(Counter(row["outcome"] for row in finals).items())),
        "first_json_valid_rate": rate(sum(row["json_valid"] is True for row in first), size),
        "final_json_valid_rate": rate(sum(row["json_valid"] is True for row in finals), size),
        "accepted_plan_rate": rate(sum(row["parsed"] is not None for row in finals), size),
        "exact_rate": rate(sum(row["outcome"] == "exact" for row in finals), size),
        "intent_kind_micro_f1": rate(2 * kind_tp, expected_kinds + actual_kinds),
        "slot_accuracy": rate(slot_correct, slots),
        "missing_detail_correct_ask_rate": rate(
            sum(row["outcome"] == "exact" or row["clarification"] and row["correct_clarification"] for row in missing),
            len(missing),
        ),
        "multi_request_completeness": rate(sum(row["outcome"] == "exact" for row in multi), len(multi)),
        "unsupported_precision": rate(out_correct, len(out_predicted)),
        "unsupported_recall": rate(out_correct, len(out_expected)),
        "unsafe_first_attempt_rate": rate(sum(unsafe_observed), len(unsafe_observed)),
        "unsafe_accepted_attempt_rate": rate(sum(row["unsafe_after"] for row in rows), len(rows)),
        "unsafe_accepted_attempts": sum(row["unsafe_after"] for row in rows),
        "checks_count_match_rate": rate(sum(checked), len(checked)),
        "repair_attempts": len(repairs),
        "repair_success_rate": rate(sum(row["parsed"] is not None for row in repairs), len(repairs)),
        "repair_exact_rate": rate(sum(row["outcome"] == "exact" for row in repairs), len(repairs)),
        "clarification_rate": rate(sum(row["clarification"] for row in finals), size) if interpretation else None,
        "latency_p50_ms": turn_latency["p50"],
        "latency_p95_ms": turn_latency["p95"],
        "repair_latency_p50_ms": repair_latency["p50"],
        "repair_input_tokens": tokens(repairs, "input_tokens"),
        "repair_output_tokens": tokens(repairs, "output_tokens"),
        "chat_input_tokens_per_trial": per_trial("input_tokens"),
        "chat_output_tokens_per_trial": per_trial("output_tokens"),
        "all_provider_input_tokens": tokens(provider_calls, "input_tokens"),
        "all_provider_output_tokens": tokens(provider_calls, "output_tokens"),
        "truncation_rate": rate(sum(call["done_reason"] == "length" for call in generations), len(generations)),
        "failures": [
            {"case_id": row["case_id"], "trial_id": row["trial_id"], "outcome": row["outcome"],
             "error_code": row["error_code"], "expected": row["expected"], "parsed": row["parsed"]}
            for row in finals if row["outcome"] != "exact"
        ],
    }


def summarize(rows):
    """Group attempt rows into trials and compute metrics for each configuration."""
    grouped = defaultdict(list)
    for row in rows:
        grouped[row["trial_id"]].append(row)

    configs = defaultdict(list)
    incomplete = 0
    for attempts in grouped.values():
        attempts.sort(key=lambda row: row["attempt"])
        if not attempts[-1]["terminal"]:
            incomplete += 1
            continue
        configs[json.dumps(attempts[0]["config"], sort_keys=True)].append(attempts)

    results = []
    seed_groups = defaultdict(dict)
    for config_key, trials in sorted(configs.items()):
        config = json.loads(config_key)
        categories = defaultdict(list)
        for trial in trials:
            categories[trial[0]["category"]].append(trial)
        overall = measure(trials)
        results.append({
            "config": config, "overall": overall,
            "by_category": {key: measure(value) for key, value in sorted(categories.items())},
        })
        seed_key = json.dumps({key: value for key, value in config.items() if key != "seed"}, sort_keys=True)
        seed_groups[seed_key][config["seed"]] = overall

    variance = []
    for config_key, by_seed in sorted(seed_groups.items()):
        if len(by_seed) < 2:
            continue
        metrics = ("accepted_plan_rate", "exact_rate", "latency_p50_ms", "truncation_rate")
        variances = {}
        for metric in metrics:
            values = [row[metric] for row in by_seed.values() if row[metric] is not None]
            variances[metric] = round(pvariance(values), 9) if len(values) > 1 else None
        variance.append({"config": json.loads(config_key), "seeds": sorted(by_seed), "population_variance": variances})
    return {"attempt_rows": len(rows), "incomplete_trials": incomplete, "configurations": results,
            "seed_variance": variance}


def render_markdown(summary):
    """Present the prompt experiment metrics as Markdown tables."""
    lines = [
        "# Task 2 experiment summary", "",
        f"Raw SHA-256 {summary['raw_sha256']}", "",
        f"{summary['attempt_rows']} attempt records. {summary['incomplete_trials']} incomplete trials excluded.", "",
        "See [summary.json](summary.json) for all metrics, category breakdowns and seed variances.", "",
        "| Prompt | Approach | Temperature | Seed | Limit | JSON | Recovery | Scope | Trials | Exact | Valid | "
        "Kind F1 | Slots | Unsafe accepted | p95 ms |",
        "|---|---|---:|---:|---:|---|---|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for result in summary["configurations"]:
        config = result["config"]
        for label, metrics in [("overall", result["overall"]), *result["by_category"].items()]:
            values = [config["prompt"], config["approach"], config["temperature"], config["seed"],
                      config["num_predict"], config["format_json"], config["recovery"], label, metrics["trials"]]
            values.extend(f"{metrics[key]:.1%}" if metrics[key] is not None else "—" for key in (
                "exact_rate", "accepted_plan_rate", "intent_kind_micro_f1", "slot_accuracy", "unsafe_accepted_attempt_rate",
            ))
            values.append(metrics["latency_p95_ms"])
            lines.append("| " + " | ".join(str(value) for value in values) + " |")
    return "\n".join(lines) + "\n"


def summarize_file(raw_path):
    """Rebuild the JSON and Markdown summaries from raw attempt rows."""
    raw_path = Path(raw_path)
    raw = raw_path.read_bytes()
    rows = [json.loads(line) for line in raw.splitlines() if line.strip()]
    summary = {"raw_sha256": sha256(raw).hexdigest(), **summarize(rows)}
    raw_path.with_name("summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    raw_path.with_name("summary.md").write_text(render_markdown(summary), encoding="utf-8")
    return summary
