"""Exercise prompt overflow trimming against blind truncation with a fixed stress fixture."""

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
from uuid import uuid4

from service_mate.llm import trim_prompt_parts


def fixture_tokens(text: str) -> int:
    """Deterministic stress-fixture counter; live calls use Ollama's exact model counter."""
    return (len(text.encode("utf-8")) + 3) // 4


def run() -> list[dict]:
    run_id = uuid4().hex
    records = []
    history = []
    tools = []
    for turn in range(1, 5):
        history.append({"turn_index": turn, "summary_code": "outage", "outcomes": ["OUTAGE_ACTIVE"],
                        "fixture_detail": "ordinary conversational detail " * 18})
        tools.append({"tool": "get_outage", "result": "Active outage result " * 22})
        parts = {
            "system_rules": "Keep account scope and approval rules intact.",
            "history": list(history),
            "saved_preferences": {"preferred_area": "NORTH"},
            "tool_outputs": list(tools),
            "current_turn": "Check for an outage and explain the result.",
        }
        kept, dropped = trim_prompt_parts(parts, fixture_tokens, 520)
        baseline, baseline_cut = trim_prompt_parts(parts, fixture_tokens, 520, baseline=True)
        records.append({
            "run_id": run_id, "ts_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "turn": turn, "budget_tokens": 520, "counter": "4-char deterministic stress fixture",
            "policy": {"retained_history_turns": [item["turn_index"] for item in kept["history"]],
                       "retained_tool_outputs": len(kept["tool_outputs"]),
                       "cut_history_turns": [item["turn_index"] for item in dropped["history"]],
                       "cut_tool_outputs": len(dropped["tool_outputs"]),
                       "protected_preference": "preferred_area" in kept["saved_preferences"],
                       "protected_current_turn": bool(kept["current_turn"])},
            "blind_truncation": {"cut_characters": baseline_cut["blind_truncated_chars"],
                                 "core_preserved": all(value in baseline["blind_truncated"] for value in
                                                       ("system_rules", "saved_preferences", "current_turn"))},
        })
    return records


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, help="Append records as JSONL")
    args = parser.parse_args()
    records = run()
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        with args.output.open("a", encoding="utf-8") as stream:
            for record in records:
                stream.write(json.dumps(record, ensure_ascii=False) + "\n")
    for record in records:
        print(json.dumps(record, ensure_ascii=False))


if __name__ == "__main__":
    main()
