"""One isolated worker process for a dated durable-memory evidence session."""

import argparse
from datetime import date
import json
from pathlib import Path

from experiments.task4_evidence import scan_customer_values
from service_mate.db import open_db
from service_mate.intents import Intent, IntentKind
from ui.backend import CustomerSession


def run(database: Path, logs: Path, day: date, phase: int) -> dict:
    """Run one dated phase of the preference lifecycle against a shared database."""
    session = CustomerSession(database, logs, "2453076000", day, failure_rate=0.0)
    checks = []

    def exercise(label: str, text: str, expected: tuple[str, ...], plan=None, *, approval=None):
        """Send a phase request and record its result only if the expected outcome matched."""
        reply = session.turn(text, plan, approval=approval)
        ok = reply.outcomes == expected
        checks.append({"step": label, "outcomes": list(reply.outcomes), "pass": ok})
        if not ok:
            raise RuntimeError(f"{label} failed with {reply.outcomes}")
        return reply

    if phase == 1:
        exercise("propose preference", "Remember North as my preferred outage area.",
                 ("MEMORY_CONSENT_REQUIRED",))
        exercise("approve preference", "yes", ("MEMORY_SAVED",),
                 approval=session.account_view().approval_target)
        exercise("operational service lookup", "Check outage in North.", ("OUTAGE_ACTIVE",),
                 (Intent(IntentKind.OUTAGE, area="NORTH"),))
    elif phase == 2:
        recalled = exercise("recall saved preference", "What do you remember about me?", ("MEMORY_RECALL",))
        if "preferred_area=NORTH" not in recalled.text:
            raise RuntimeError("North preference did not survive process restart")
        exercise("retrieve service history", "What was my last service request?", ("MEMORY_RECALL",))
        exercise("propose replacement", "Remember East as my preferred outage area.",
                 ("MEMORY_CONSENT_REQUIRED",))
        exercise("approve replacement", "yes", ("MEMORY_SAVED",),
                 approval=session.account_view().approval_target)
    elif phase == 3:
        recalled = exercise("recall replacement", "What do you remember about me?", ("MEMORY_RECALL",))
        if "preferred_area=EAST" not in recalled.text or "NORTH" in recalled.text:
            raise RuntimeError("Replacement preference was not isolated to East")
        exercise("request deletion", "Forget preferred area", ("MEMORY_CONSENT_REQUIRED",))
        exercise("confirm deletion", "yes", ("MEMORY_DELETED",), approval=session.account_view().approval_target)
        exercise("confirm no personal preference", "What do you remember about me?", ("MEMORY_RECALL",))
        final = exercise("area requires clarification", "Any outage?", ("AREA_REQUIRED",),
                         (Intent(IntentKind.OUTAGE),))
        if "North" in final.text or "East" in final.text:
            raise RuntimeError("Deleted preference affected the final outage request")
        remaining = exercise("operational history retained", "What was my last service request?",
                             ("MEMORY_RECALL",))
        if "outage" not in remaining.text.casefold():
            raise RuntimeError("Operational service history was unexpectedly deleted")

        with open_db(session.database) as connection:
            matches, table_scans = scan_customer_values(connection, session.account, ("NORTH", "EAST"))
            if matches:
                raise RuntimeError(f"Preference value remains in customer-scoped columns: {sorted(matches)}")

        transcript = json.dumps([{"text": turn.text, "reply": turn.reply.text}
                                 for turn in session.transcript], ensure_ascii=False).upper()
        if "NORTH" in transcript or "EAST" in transcript:
            raise RuntimeError("Deleted value remains in the current session transcript")
        if any("NORTH" in json.dumps(item).upper() or "EAST" in json.dumps(item).upper()
               for item in session._tool_outputs):
            raise RuntimeError("Deleted value remains in retained in-memory tool context")
        for log in logs.glob("*.jsonl"):
            log_bytes = log.read_bytes()
            downloaded_evidence = log_bytes  # The UI download endpoint serves these exact bytes.
            for artifact in (log_bytes, downloaded_evidence):
                artifact_text = artifact.decode("utf-8").upper()
                if "NORTH" in artifact_text or "EAST" in artifact_text or session.account in artifact_text:
                    raise RuntimeError("Preference value or customer PII remains in an audit/download artifact")
        checks.append({"step": "post-deletion full table/transcript/all-log/download scan", "pass": True,
                       "database_tables_scanned": table_scans})
    else:
        raise ValueError("phase must be 1, 2, or 3")
    return {"phase": phase, "session_id": session.session_id, "checks": checks,
            "deleted_value_scan": phase == 3}


def main() -> None:
    """Run the requested dated memory phase and emit its results."""
    parser = argparse.ArgumentParser()
    parser.add_argument("--db", type=Path, required=True)
    parser.add_argument("--logs", type=Path, required=True)
    parser.add_argument("--date", type=date.fromisoformat, required=True)
    parser.add_argument("--phase", type=int, choices=(1, 2, 3), required=True)
    args = parser.parse_args()
    print(json.dumps(run(args.db, args.logs, args.date, args.phase)))


if __name__ == "__main__":
    main()
