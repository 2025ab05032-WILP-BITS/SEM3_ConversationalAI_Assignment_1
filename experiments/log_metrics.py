"""Summarize privacy-safe audit events from one or more ServiceMate JSONL logs."""

import argparse
from collections import Counter
import json
from math import ceil
from pathlib import Path


def read_audit(path):
    """Yield parsed audit event dicts from a JSONL file, raising on malformed lines."""
    with path.open(encoding="utf-8") as stream:
        for number, line in enumerate(stream, 1):
            if line.strip():
                try:
                    row = json.loads(line)
                    if not isinstance(row, dict):
                        raise ValueError("expected an object")
                except ValueError as error:
                    raise ValueError(f"{path}:{number}: invalid audit event") from error
                yield row


def latency(values):
    """Summarize the available latency measurements with a sample count and two percentiles."""
    values = sorted(value for value in values if value is not None)
    return {"count": len(values), **{
        f"p{percent}": values[ceil(percent * len(values) / 100) - 1] if values else None
        for percent in (50, 95)
    }}


def summarize_turn(events):
    """Collect model call counts, token usage, and response time for one audited turn."""
    calls = [row for row in events if row["event"] == "llm_call"]
    replies = [row for row in events if row["event"] == "reply"]
    return {
        "llm_calls": len(calls),
        "llm_calls_by_purpose": dict(Counter(row["purpose"] for row in calls)),
        "input_tokens": sum(row.get("input_tokens") or 0 for row in calls),
        "output_tokens": sum(row.get("output_tokens") or 0 for row in calls),
        "llm_calls_without_input_tokens": sum(row.get("input_tokens") is None for row in calls),
        "llm_calls_without_output_tokens": sum(row.get("output_tokens") is None for row in calls),
        "latency_ms": replies[-1].get("latency_ms") if replies else None,
    }


def summarize(paths):
    """Aggregate tool reliability, model usage, and turn latency across audit files."""
    tools = {}
    turns = []
    calls = []
    outcomes = Counter()
    for path in paths:
        grouped = {}
        attempts = Counter()
        for row in read_audit(path):
            kind = row["event"]
            if row.get("turn_index") is not None:
                key = (row["session_id"], row["turn_index"])
                grouped.setdefault(key, []).append(row)
            if kind == "reply":
                outcomes.update(row.get("outcome_codes", []))
            if kind == "llm_call":
                calls.append(row)
            if kind in {"tool_attempt", "tool_end", "circuit_opened"}:
                tool = tools.setdefault(row["tool"], Counter({
                    "attempts": 0, "failures": 0, "retries": 0, "circuit_openings": 0, "blocked": 0,
                }))
                key = (row["session_id"], row.get("turn_index"), row["tool"], row.get("call_id"))
                if kind == "tool_attempt":
                    attempts[key] += 1
                    tool["attempts"] += 1
                    tool["failures"] += row["status"] != "SUCCESS"
                    tool["retries"] += row["attempt"] > 1
                elif kind == "circuit_opened":
                    tool["circuit_openings"] += 1
                else:
                    tool["attempts"] += max(0, row.get("attempts", 1) - attempts.pop(key, 0))
                    tool["failures"] += (
                        row.get("status") == "FAILED"
                        or ("attempts" not in row and row.get("code") == "TOOL_UNAVAILABLE")
                    )
                    tool["blocked"] += row.get("code") == "CIRCUIT_OPEN"
        for (session, index), events in grouped.items():
            if not any(row["event"] in {"turn_start", "reply", "llm_call"} for row in events):
                continue
            turns.append({"audit_file": str(path), "session_id": session, "turn_index": index,
                          **summarize_turn(events)})
    return {
        "turn_count": len(turns),
        "turns": turns,
        "llm_calls": len(calls),
        "llm_calls_by_purpose": dict(Counter(row["purpose"] for row in calls)),
        "input_tokens": sum(row.get("input_tokens") or 0 for row in calls),
        "output_tokens": sum(row.get("output_tokens") or 0 for row in calls),
        "llm_calls_without_input_tokens": sum(row.get("input_tokens") is None for row in calls),
        "llm_calls_without_output_tokens": sum(row.get("output_tokens") is None for row in calls),
        "turn_latency_ms": latency(turn["latency_ms"] for turn in turns),
        "llm_call_latency_ms": latency(row.get("latency_ms") for row in calls),
        "tools": tools,
        "outcome_codes": outcomes,
    }


def main(argv=None):
    """Summarize the supplied audit files and write the result to a file or standard output."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("audit", type=Path, nargs="+")
    parser.add_argument("--out", type=Path)
    args = parser.parse_args(argv)
    output = json.dumps(summarize(args.audit), indent=2, sort_keys=True) + "\n"
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(output, encoding="utf-8")
    else:
        print(output, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
