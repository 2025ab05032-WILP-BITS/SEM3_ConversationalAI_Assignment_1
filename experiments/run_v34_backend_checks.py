"""Run the V34 acceptance checks with real SQLite lock contention."""

from contextlib import closing
from datetime import date, datetime, timezone
import json
from pathlib import Path
import sqlite3
import sys
from tempfile import mkdtemp
from time import perf_counter_ns

from service_mate.agent import Agent
from service_mate.audit import AuditLog, open_log
from service_mate.billing_import import import_billing
from service_mate.contracts import Outcome
from service_mate.db import open_db, write_database
from service_mate.chat import OfflineInterpreter
from service_mate.reliability import RETRY_DELAY_SECONDS
from service_mate.tools import get_reading_receipt


ROOT = Path(__file__).resolve().parents[1]
CUSTOMER = "2453076000"
READING = 5500
SESSION_DATE = date(2026, 11, 21)
EXPECTED_WAIT_MS = 150.0


def run_reading_case(run_dir: Path, name: str, *, release_after_first_error: bool) -> dict:
    """Exercise reading submission against a real SQLite write lock and verify the resulting state."""
    db = run_dir / f"{name}.sqlite"
    backend_db = run_dir / f"{name}-backend.sqlite"
    log = run_dir / f"{name}.audit.jsonl"
    imported = import_billing(
        db, ROOT / "data/Sample_billing_data_45.csv", csv_input=True,
        service_data=ROOT / "data/service_areas_outages.json", period="2026-11",
        due=date(2026, 11, 25), previous=date(2026, 10, 20), present=date(2026, 11, 20),
    )
    with open_db(db) as conn:
        readings_before = conn.execute("SELECT COUNT(*) FROM readings").fetchone()[0]

    starts = []
    backend_errors = []
    with (closing(sqlite3.connect(backend_db)) as lock_owner,
          closing(sqlite3.connect(backend_db, timeout=0)) as backend,
          write_database(db) as (conn, _),
          open_log(log) as stream):
        lock_owner.execute("CREATE TABLE write_gate (writes INTEGER NOT NULL)")
        lock_owner.execute("INSERT INTO write_gate VALUES (0)")
        lock_owner.commit()
        lock_owner.execute("BEGIN IMMEDIATE")

        def try_backend_write() -> None:
            """Attempt a gated backend write and optionally release the lock after the first error."""
            starts.append(perf_counter_ns())
            try:
                backend.execute("UPDATE write_gate SET writes = writes + 1")
                backend.commit()
            except sqlite3.OperationalError as error:
                backend.rollback()
                backend_errors.append(str(error))
                if release_after_first_error:
                    lock_owner.rollback()
                raise

        conn.create_function("v34_try_backend_write", 0, try_backend_write)
        conn.execute(
            """CREATE TEMP TRIGGER v34_backend_write BEFORE INSERT ON main.readings
               BEGIN SELECT v34_try_backend_write(); END"""
        )
        conn.commit()
        agent = Agent(
            conn, CUSTOMER, SESSION_DATE, OfflineInterpreter(),
            AuditLog(stream, name), session_id=name,
        )
        confirmation = agent.turn(f"Submit reading {READING}")
        operation_id = agent.pending_reading_operation
        replies = [agent.turn("yes")]
        if not release_after_first_error:
            replies.append(agent.turn("yes"))

    with open_db(db) as conn:
        circuit = conn.execute(
            "SELECT state, consecutive_failures FROM tool_circuits WHERE tool_name = 'submit_reading'"
        ).fetchone()
        added_readings = conn.execute("SELECT COUNT(*) FROM readings").fetchone()[0] - readings_before
        episodes = conn.execute("SELECT COUNT(*) FROM service_episodes").fetchone()[0]
        receipt = get_reading_receipt(conn, CUSTOMER, operation_id) if operation_id else None

    audit = [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines()]
    attempts = [event for event in audit if event["event"] == "tool_attempt" and event["tool"] == "submit_reading"]
    tool_ends = [event for event in audit
                 if event["event"] == "tool_end" and event["tool"] == "submit_reading"]
    receipt_found = receipt is not None and receipt.code is Outcome.READING_RECEIPT_FOUND
    return {
        "audit_file": log.name, "database_file": db.name, "accounts_imported": imported.rows,
        "confirmation": {"codes": confirmation.outcomes, "text": confirmation.text},
        "backend_errors": backend_errors, "backend_attempts": len(starts),
        "attempt_gap_ms": [round((end - start) / 1_000_000, 3) for start, end in zip(starts, starts[1:])],
        "attempts_logged": [
            {key: event[key] for key in ("status", "error", "fault")} for event in attempts
        ],
        "tool_results": [{key: event[key] for key in ("code", "attempts")} for event in tool_ends],
        "customer_replies": [{"codes": reply.outcomes, "text": reply.text} for reply in replies],
        "circuit": dict(circuit) if circuit else None, "new_readings": added_readings,
        "new_service_episodes": episodes, "receipt_found": receipt_found,
        "receipt_matches_reply": (
            receipt_found and receipt.data.value_kwh == READING and operation_id in replies[0].text
        ),
    }


def main() -> int:
    """Run the database lock scenarios and report whether all reliability checks passed."""
    runtime = ROOT / "runtime"
    runtime.mkdir(exist_ok=True)
    run_dir = Path(mkdtemp(prefix="v34-real-", dir=runtime))
    retry = run_reading_case(run_dir, "retry", release_after_first_error=True)
    circuit = run_reading_case(run_dir, "circuit", release_after_first_error=False)

    retry_passed = (
        RETRY_DELAY_SECONDS * 1000 == EXPECTED_WAIT_MS
        and retry["backend_errors"] == ["database is locked"]
        and retry["backend_attempts"] == 2
        and retry["attempt_gap_ms"][0] >= EXPECTED_WAIT_MS - 5
        and retry["attempts_logged"] == [
            {"status": "FAILED", "error": "OperationalError", "fault": None},
            {"status": "SUCCESS", "error": None, "fault": None},
        ]
        and retry["tool_results"] == [{"code": "READING_SUBMITTED", "attempts": 2}]
        and retry["circuit"] == {"state": "CLOSED", "consecutive_failures": 0}
    )
    circuit_passed = (
        circuit["backend_errors"] == ["database is locked"] * 3
        and circuit["backend_attempts"] == 3
        and circuit["attempts_logged"] == [
            {"status": "FAILED", "error": "OperationalError", "fault": None}
        ] * 3
        and circuit["tool_results"] == [
            {"code": "READING_SUBMIT_FAILED", "attempts": 3},
            {"code": "CIRCUIT_OPEN", "attempts": 0},
        ]
        and circuit["circuit"] == {"state": "OPEN", "consecutive_failures": 3}
    )
    honest_passed = (
        retry["receipt_matches_reply"] and retry["new_readings"] == retry["new_service_episodes"] == 1
        and "Reading submitted." in retry["customer_replies"][0]["text"]
        and not circuit["receipt_found"] and circuit["new_readings"] == circuit["new_service_episodes"] == 0
        and len(circuit["customer_replies"]) == 2
        and "was not saved" in circuit["customer_replies"][0]["text"]
        and "Nothing was changed" in circuit["customer_replies"][1]["text"]
    )
    rows = [
        {
            "kind": "run", "run_id": run_dir.name, "timestamp_utc": datetime.now(timezone.utc).isoformat(),
            "python_version": sys.version.split()[0], "sqlite_version": sqlite3.sqlite_version,
            "fault_source": "SQLite write lock on a separate test database",
            "servicemate_fault_simulator": False, "retry_target_ms": EXPECTED_WAIT_MS,
            "retry_timing_tolerance_ms": 5,
        },
        {"kind": "check", "id": "V34-01", "requirement": "Retry with a short wait",
         "passed": retry_passed, "evidence_case": "retry"},
        {"kind": "check", "id": "V34-02", "requirement": "Stop after three failures in a row",
         "passed": circuit_passed, "evidence_case": "circuit"},
        {"kind": "check", "id": "V34-03", "requirement": "Tell the customer honestly",
         "passed": honest_passed, "evidence_case": "retry and circuit"},
        {"kind": "evidence", "case": "retry", **retry},
        {"kind": "evidence", "case": "circuit", **circuit},
    ]
    results = "\n".join(json.dumps(row) for row in rows)
    (run_dir / "results.jsonl").write_text(results + "\n", encoding="utf-8")
    print("BEGIN V34 REAL BACKEND RESULTS")
    print(results)
    print("END V34 REAL BACKEND RESULTS")
    print(f"Evidence files: {run_dir}")
    return 0 if retry_passed and circuit_passed and honest_passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
