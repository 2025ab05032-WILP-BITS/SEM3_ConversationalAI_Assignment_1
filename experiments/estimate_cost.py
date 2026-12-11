"""Project monthly costs from matched end-to-end llm_call audit logs."""

import argparse
from decimal import Decimal, InvalidOperation, ROUND_CEILING
from hashlib import sha256
import json
from pathlib import Path
import re

from experiments.log_metrics import read_audit
from experiments.run_task5_models import RESULTS, audit_name, audit_usage, write_json


PRICE_FILE = RESULTS / "prices.json"
SCALE = (Decimal("0.5"), Decimal("1"), Decimal("2"))


def read_usage(folder):
    """Read completed case identities and measured token and compute usage for the cost projection."""
    cases = [json.loads(line) for line in (folder / "results.jsonl").read_bytes().splitlines()]
    keys = {(row["id"], row["repeat"]): audit_name(row) for row in cases
            if row["row_type"] == "case" and row["status"] in {"pass", "fail"}}
    paths = [folder / "audit" / name for name in keys.values()]
    metrics = audit_usage(paths)
    calls = [event for path in paths for event in read_audit(path) if event["event"] == "llm_call"]
    if not any(event.get("input_tokens") is not None for event in calls):
        raise ValueError(f"No measured input tokens in {folder}.")
    if not any(event.get("total_duration_ns") is not None for event in calls):
        raise ValueError(f"No measured compute duration in {folder}.")
    return keys, {
        **metrics, "compute_ns": sum(event["total_duration_ns"] for event in calls
                                    if event.get("total_duration_ns") is not None),
        "audit_sources": [{"name": path.name, "sha256": sha256(path.read_bytes()).hexdigest()} for path in paths],
    }


def decimal_money(value):
    """Round a Decimal cost to two places for the report."""
    return format(value.quantize(Decimal("0.01")), "f")


def project(metrics, prices, daily, days, concurrency):
    """Project monthly token and server costs from measured usage and pricing assumptions."""
    count = Decimal(metrics["turns"])
    conversations = daily * days
    turns = conversations * count / metrics["audit_files"]
    input_tokens = Decimal(metrics["input_tokens"]) * turns / count
    output_tokens = Decimal(metrics["output_tokens"]) * turns / count
    server_hours = Decimal(metrics["compute_ns"]) * turns / count / (10**9 * 3600 * concurrency)
    capacity_hours = Decimal(24 * days)
    cloud = prices["self_hosted"]
    hourly = Decimal(cloud["hourly_usd"])
    always_on = min(capacity_hours * hourly, Decimal(cloud["monthly_cap_usd"]))
    replicas = max(1, int((server_hours / capacity_hours).to_integral_value(rounding=ROUND_CEILING)))
    return {
        "monthly_conversations": float(conversations), "monthly_turns": float(turns),
        "estimated_input_tokens": float(input_tokens), "estimated_output_tokens": float(output_tokens),
        "hosted_equivalent_usd": {
            rate["model"]: decimal_money((input_tokens * Decimal(rate["input_per_million_usd"])
                                          + output_tokens * Decimal(rate["output_per_million_usd"])) / 10**6)
            for rate in prices["hosted"]
        },
        "server_hours": float(server_hours), "metered_compute_equivalent_usd": decimal_money(server_hours * hourly),
        "always_on_monthly_minimum_usd": decimal_money(always_on),
        "always_on_servers_at_average_load": replicas,
        "always_on_fleet_usd": decimal_money(replicas * always_on),
    }


def render(result):
    """Turn the cost projections and assumptions into a Markdown report."""
    assumptions = result["assumptions"]
    prices = result["price_sources"]
    labels = [rate["model"] for rate in prices["hosted"]]
    text = [
        "# Task 5 monthly cost", "",
        f"The base workload assumes {assumptions['customers']:,} customers, a daily contact rate of "
        f"{assumptions['daily_contact_rate']:.1%}, {assumptions['days']} days per month and "
        f"{assumptions['concurrency']} simultaneous request per replica.",
        "",
        "Hosted figures apply published rates to the observed local token counts for all call purposes, "
        "including token counting. They are an equivalent workload estimate. Cloud server-hours use observed "
        "local provider duration as a proxy and assume serial service. The always-on estimate rounds up to "
        "whole servers at average load and applies the listed monthly cap and idle minimum.",
        "",
        "| Configuration | Volume | Turns/month | " + " | ".join(labels) +
        " | Server-hours | Metered compute | Always-on servers | Always-on fleet |",
        "|---|---:|---:|" + "---:|" * (len(labels) + 4),
    ]
    for name, entry in result["configurations"].items():
        for factor, row in entry["projections"].items():
            values = [name, factor + "×", f"{row['monthly_turns']:,.0f}"]
            values.extend("$" + row["hosted_equivalent_usd"][label] for label in labels)
            values.extend([f"{row['server_hours']:,.1f}", "$" + row["metered_compute_equivalent_usd"],
                           str(row["always_on_servers_at_average_load"]), "$" + row["always_on_fleet_usd"]])
            text.append("| " + " | ".join(values) + " |")
    if any(entry["incomplete_provider_metrics"] for entry in result["configurations"].values()):
        text.extend(["", "Some call metrics were unavailable. The affected estimates are lower bounds on observed usage."])
    text.extend(["", "Published prices (USD)", ""])
    for rate in prices["hosted"]:
        text.append(f"- {rate['model']} charges USD {rate['input_per_million_usd']} per million input tokens and "
                    f"USD {rate['output_per_million_usd']} per million output tokens. "
                    f"Accessed {rate['accessed']}. [Provider pricing]({rate['url']})")
    cloud = prices["self_hosted"]
    text.append(f"- {cloud['service']} costs USD {cloud['hourly_usd']} per hour, capped at USD "
                f"{cloud['monthly_cap_usd']} per month. Accessed {cloud['accessed']}. [Provider pricing]({cloud['url']})")
    text.extend(["", "The audit file names, hashes and per-turn values are recorded in [cost.json](cost.json).", ""])
    return "\n".join(text)


def run(args):
    """Compare matching baseline and cached runs and write their cost projections."""
    prices = json.loads(args.prices.read_text(encoding="utf-8"))
    source = RESULTS / "models" / args.model_run
    configurations = {}
    reference = None
    for name in ("qwen-baseline", "qwen-cache"):
        folder = source / name / "test-plan"
        keys, metrics = read_usage(folder)
        cohort = (keys, metrics["turns"])
        if reference is not None and cohort != reference:
            raise ValueError("Baseline and cache must include the same audited conversations and turn count.")
        reference = cohort
        daily = Decimal(args.customers) * args.contact_rate
        configurations[name] = {
            "audit_directory": f"../../models/{args.model_run}/{name}/test-plan/audit",
            "metrics": metrics,
            "incomplete_provider_metrics": any(metrics[key] for key in
                                               ("calls_without_input_tokens", "calls_without_output_tokens",
                                                "calls_without_duration")),
            "projections": {str(factor): project(metrics, prices, daily * factor, args.days, args.concurrency)
                            for factor in SCALE},
        }
    result = {
        "assumptions": {"customers": args.customers, "daily_contact_rate": float(args.contact_rate),
                        "days": args.days, "concurrency": args.concurrency,
                        "daily_conversations": float(Decimal(args.customers) * args.contact_rate),
                        "turn_basis": "Audited turn groups per end-to-end case and repeat",
                        "usage_fields": ["input_tokens", "output_tokens", "total_duration_ns"],
                        "usage_event": "llm_call", "scenario": "Synthetic electricity customer desk"},
        "price_sources": prices, "configurations": configurations,
    }
    out = RESULTS / "cost" / args.run_id
    out.mkdir(parents=True, exist_ok=False)
    write_json(out / "cost.json", result)
    (out / "cost.md").write_text(render(result), encoding="utf-8")
    return out


def decimal_argument(text):
    """Convert a pricing argument to Decimal and report invalid input through argparse."""
    try:
        return Decimal(text)
    except InvalidOperation as error:
        raise argparse.ArgumentTypeError("Enter a decimal number.") from error


def main():
    """Read the model-run and pricing options for the cost report."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model-run", required=True)
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--prices", type=Path, default=PRICE_FILE)
    parser.add_argument("--customers", type=int, default=200000)
    parser.add_argument("--contact-rate", type=decimal_argument, default=Decimal("0.015"))
    parser.add_argument("--days", type=int, default=30)
    parser.add_argument("--concurrency", type=int, default=1)
    args = parser.parse_args()
    if (not args.contact_rate.is_finite() or not 0 < args.contact_rate <= 1
            or min(args.customers, args.days, args.concurrency) < 1
            or not all(re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}", value)
                       for value in (args.run_id, args.model_run))):
        parser.error("Supply valid run IDs and positive workload inputs.")
    try:
        print(run(args))
    except (OSError, ValueError, KeyError) as error:
        parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    main()
