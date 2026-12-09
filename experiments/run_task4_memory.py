"""Replay first-session memory cases and write one JSONL record per window and policy."""

import argparse
from contextlib import nullcontext
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from uuid import uuid4

from service_mate.audit import open_log
from service_mate.db import initialize_db
from service_mate.intents import Intent, IntentKind
from service_mate.llm import DEFAULT_URL, ModelSettings
from service_mate.memory import FIRST_SERVICE_WINDOW
from ui.backend import DEFAULT_UI_MODEL, DEMO_DATE, CustomerSession, compare_history, measure_history


P04_STEPS = (
    ("Show my latest bill.", ("BILL_FOUND",), (Intent(IntentKind.BILL),)),
    ("Check for an outage in North.", ("OUTAGE_ACTIVE",), (Intent(IntentKind.OUTAGE, area="NORTH"),)),
    ("Check for an outage in East.", ("OUTAGE_CLEAR",), (Intent(IntentKind.OUTAGE, area="EAST"),)),
    ("Check for an outage in South.", ("OUTAGE_CLEAR",), (Intent(IntentKind.OUTAGE, area="SOUTH"),)),
    ("Show my latest bill again.", ("BILL_FOUND",), (Intent(IntentKind.BILL),)),
    ("Check for an outage in West.", ("OUTAGE_CLEAR",), (Intent(IntentKind.OUTAGE, area="WEST"),)),
)
CASES = (
    ("P04", "bill_lookup", P04_STEPS),
    ("P04-early-outage", "outage", (P04_STEPS[1], P04_STEPS[0], *P04_STEPS[2:])),
    ("P04-leading-conversation", "outage",
     (("What do you remember about me?", ("MEMORY_RECALL",), None), *P04_STEPS[1:])),
)
WINDOW_SIZES = (2, 4, 5, FIRST_SERVICE_WINDOW)


def run(settings: ModelSettings, folder: Path):
    database = folder / "billing.sqlite"
    initialize_db(database)
    run_id = uuid4().hex
    for case_id, expected_first, steps in CASES:
        session = CustomerSession(database, folder, "C001", DEMO_DATE, settings=settings)
        for text, expected, plan in steps:
            actual = session.turn(text, plan).outcomes
            if actual != expected:
                raise RuntimeError(f"{case_id}: {text} expected {expected}, got {actual}")

        for limit in WINDOW_SIZES:
            windows = compare_history(session, limit)
            for record in measure_history(session, limit, windows):
                answer = record["first_service"]
                yield {
                    "run_id": run_id,
                    "ts_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                    "case_id": case_id,
                    "expected_first_service": expected_first,
                    "recall_status": "correct" if answer == expected_first else (
                        "unknown" if answer is None else "incorrect"
                    ),
                    **record,
                }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", default=os.environ.get("SERVICEMATE_UI_MODEL", DEFAULT_UI_MODEL))
    parser.add_argument("--base-url", default=os.environ.get("SERVICEMATE_OLLAMA_URL", DEFAULT_URL))
    parser.add_argument("--output", type=Path, help="Append JSONL here. Defaults to standard output.")
    args = parser.parse_args()
    settings = ModelSettings(model=args.model, base_url=args.base_url, prompt="v3")
    output = open_log(args.output) if args.output else nullcontext(sys.stdout)
    succeeded = True
    with TemporaryDirectory(prefix="servicemate-task4-") as folder, output as stream:
        for record in run(settings, Path(folder)):
            print(json.dumps(record, ensure_ascii=False), file=stream, flush=True)
            if record["token_count_error"] is not None or record["recall_status"] == "incorrect":
                succeeded = False
    return 0 if succeeded else 1


if __name__ == "__main__":
    raise SystemExit(main())
