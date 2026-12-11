"""Shared replay and evidence helpers for Task 4 experiments."""

from datetime import datetime, timezone
import json
from pathlib import Path
import re

from experiments.run_test_plan import PLAN, ROOT, build_database, execute_batch, process_batches
from service_mate.llm import ModelError, OllamaInterpreter


RESULTS = ROOT / "experiments" / "results" / "task4"
RUNTIME = ROOT / "runtime"


def make_result_dir(kind, out_dir=None):
    """Create a fresh directory for a run using the chosen path or a timestamped default."""
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S.%fZ")
    out_dir = (out_dir or RESULTS / kind / stamp).resolve()
    out_dir.mkdir(parents=True, exist_ok=False)
    return out_dir


def model_status(settings, estimator_only):
    """Return the reason live token measurements will be skipped, if any."""
    if estimator_only:
        return "Deterministic run. Live Ollama measurements were skipped."
    try:
        OllamaInterpreter(settings).check_available()
    except ModelError as error:
        return f"{error.code}: {error}"
    return None


def read_case(case_id):
    """Find the requested case in the shared test plan."""
    return next(case for case in json.loads(PLAN.read_text(encoding="utf-8")) if case["id"] == case_id)


def replay(case, database, audit, settings):
    """Start a genuine worker per planned process and inspect durable state in the caller."""
    build_database(database, case["dataset"])
    batches, _ = process_batches(case)
    request = {"database": str(database), "audit": str(audit), "interpreter": "scripted", "model": settings.model,
               "prompt": settings.prompt, "base_url": settings.base_url, "progress": {}, "receipt_id": None}
    turns = []
    for sessions in batches:
        response, error = execute_batch({**request, "sessions": sessions})
        if error:
            raise RuntimeError(error)
        turns.extend(response["rows"])
        request.update(progress=response["progress"], receipt_id=response["receipt_id"])
    return turns, batches[-1][-1]["session_id"]


def write_jsonl(path, rows):
    """Save each experiment row as one UTF-8 JSON line."""
    path.write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows), encoding="utf-8")


def write_summary(folder, summary, lines):
    """Write the experiment summary in both JSON and Markdown."""
    (folder / "summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    (folder / "summary.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def scan_customer_values(connection, customer_id, values):
    """Return table/column matches in owned records, excluding static service assignments."""
    needles = [re.compile(rf"(?<!\w){re.escape(value)}(?!\w)", re.IGNORECASE) for value in values]
    matches = set()
    checked = 0
    for (table,) in connection.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"):
        if table in {"areas", "outages"}:
            continue
        quoted = '"' + table.replace('"', '""') + '"'
        columns = [row[1] for row in connection.execute(f"PRAGMA table_info({quoted})")]
        if "customer_id" in columns:
            scope = "customer_id = ?"
        elif "meter_id" in columns:
            scope = "meter_id IN (SELECT meter_id FROM meters WHERE customer_id = ?)"
        elif "operation_id" in columns:
            scope = "operation_id IN (SELECT operation_id FROM reading_operations WHERE customer_id = ?)"
        else:
            continue
        checked += 1
        for row in connection.execute(f"SELECT * FROM {quoted} WHERE {scope}", (customer_id,)):
            for column, value in zip(columns, row):
                if (table, column) == ("customers", "area_id"):
                    continue  # Service assignment is an independent static record.
                if isinstance(value, str) and any(pattern.search(value) for pattern in needles):
                    matches.add((table, column))
    return matches, checked
