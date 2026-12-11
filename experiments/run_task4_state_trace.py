"""Write a privacy-safe trace of the fixed Task 4 conversation."""

import argparse
from pathlib import Path
from tempfile import TemporaryDirectory

from experiments.log_metrics import read_audit
from experiments.task4_evidence import RESULTS, RUNTIME, replay
from service_mate.llm import ModelSettings


def message(text, code, *intents):
    """Build a scripted test turn with its expected outcomes and optional intent plan."""
    return {"text": text, "expect_outcomes": list(code), "scripted_plan": {"intents": intents} if intents else None}


OUTAGE = {"kind": "outage_lookup", "args": {"area": "NORTH"}}
BILL_IF_ACTIVE = {"kind": "bill_lookup", "args": {}, "when": {"after": 0, "condition": "outage_active"}}
TURNS = [
    message("Any outage?", ["AREA_REQUIRED"], {"kind": "outage_lookup", "args": {}}),
    message("North", ["OUTAGE_ACTIVE"]),
    message("Check North for an outage. If there is an outage, show my latest bill.",
            ["OUTAGE_ACTIVE", "BILL_FOUND"], OUTAGE, BILL_IF_ACTIVE),
    message("Submit reading 1235", ["READING_CONFIRMATION_REQUIRED"]),
    message("yes", ["READING_SUBMITTED"]),
    message("Remember East as my preferred outage area.", ["MEMORY_CONSENT_REQUIRED"]),
    message("yes", ["MEMORY_SAVED"]),
    message("What do you remember about me?", ["MEMORY_RECALL"]),
]


def main(argv=None):
    """Run the scripted state trace and write evidence for account scope and memory changes."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out-dir", type=Path, default=RESULTS)
    args = parser.parse_args(argv)
    out = args.out_dir.resolve()
    out.mkdir(parents=True, exist_ok=True)
    RUNTIME.mkdir(exist_ok=True)
    audit = out / "state_trace.jsonl"
    audit.touch(exist_ok=False)
    case = {"customer": "C001", "dataset": "seed", "sessions": [
        {"date": "2026-11-20", "process": "same", "mode": "react", "failure_rate": 0,
         "failure_scripts": [], "turns": TURNS},
    ]}
    with TemporaryDirectory(dir=RUNTIME) as temp:
        turns, _ = replay(case, Path(temp) / "trace.sqlite", audit, ModelSettings(prompt="v4"))
    for expected, actual in zip(TURNS, turns, strict=True):
        if expected["expect_outcomes"] != actual["outcomes"]:
            raise RuntimeError(f"Unexpected outcome on turn {actual['turn_index']}: {actual['outcomes']}")

    events = list(read_audit(audit))
    replies = {item["turn_index"]: item["outcome_codes"] for item in events if item["event"] == "reply"}
    table = ["# Task 4 conversation state trace", "", "Scripted synthetic session. Source [state trace JSONL](state_trace.jsonl).",
             "", "| Turn | Outcomes | Pending plan | Next index | Pending reading | Awaiting value | Preference key | Tool actions | Replans |",
             "| ---: | --- | --- | ---: | --- | --- | --- | ---: | ---: |"]
    for item in events:
        if item["event"] != "state_snapshot":
            continue
        index = item["turn_index"]
        table.append(f"| {index} | {', '.join(replies[index])} | {', '.join(item['pending_intents']) or '—'} | "
                     f"{item['next_index'] if item['next_index'] is not None else '—'} | {item['reading_state'] or '—'} | "
                     f"{item['awaiting_reading_value']} | {item['preference_key'] or '—'} | {item['tool_actions']} | "
                     f"{item['replan_calls']} |")
    output = out / "state_trace.md"
    output.write_text("\n".join(table) + "\n", encoding="utf-8")
    print(output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
