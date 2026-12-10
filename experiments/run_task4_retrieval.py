"""Repeatable exact-key/date-ranked retrieval comparison against a unified-recency baseline."""

import argparse
from contextlib import closing
from datetime import date
import json
from pathlib import Path
import sqlite3
import tempfile

from service_mate.memory import MemoryStore
from service_mate.tools import get_outage


def run() -> dict:
    runtime = Path(__file__).resolve().parent.parent / "runtime"
    runtime.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="servicemate-retrieval-", dir=runtime) as temp:
        database = Path(temp) / "retrieval.sqlite"
        with closing(sqlite3.connect(database)) as connection:
            connection.row_factory = sqlite3.Row
            connection.executescript("""
                CREATE TABLE customer_preferences (
                    customer_id TEXT NOT NULL, key TEXT NOT NULL, value TEXT NOT NULL,
                    consented INTEGER NOT NULL, updated_date TEXT NOT NULL,
                    PRIMARY KEY (customer_id, key)
                );
                CREATE TABLE conversation_turns (
                    conversation_turn_id INTEGER PRIMARY KEY, customer_id TEXT NOT NULL,
                    session_id TEXT NOT NULL, turn_index INTEGER NOT NULL, session_date TEXT NOT NULL,
                    summary_code TEXT NOT NULL, outcomes TEXT NOT NULL
                );
                CREATE TABLE areas (area_id TEXT PRIMARY KEY);
                CREATE TABLE outages (
                    outage_id TEXT PRIMARY KEY, area_id TEXT NOT NULL, start_date TEXT NOT NULL,
                    end_date TEXT NOT NULL, summary_code TEXT NOT NULL
                );
                INSERT INTO areas VALUES ('NORTH'), ('EAST');
                INSERT INTO outages VALUES
                    ('RANK-CURRENT-NORTH', 'NORTH', '2026-11-20', '2026-11-22', 'UNPLANNED'),
                    ('RANK-ALT-EAST', 'EAST', '2026-11-21', '2026-11-22', 'SCHEDULED');
            """)
            customer = "C001"
            connection.execute(
                "INSERT INTO customer_preferences VALUES (?, 'preferred_area', 'NORTH', 1, '2026-11-20')",
                (customer,),
            )
            connection.execute(
                "INSERT INTO customer_preferences VALUES (?, 'reply_style', 'BRIEF', 1, '2026-11-21')",
                (customer,),
            )
            memory = MemoryStore(connection, customer, "ranked-session")
            # Insertion order conflicts with event date to expose the ordering decision.
            memory.record_turn(1, date(2026, 11, 20), "outage", ("OUTAGE_ACTIVE",))
            memory.record_turn(2, date(2026, 11, 19), "bill_lookup", ("BILL_FOUND",))
            current_service = memory.last_customer_service()
            insertion_baseline = connection.execute(
                """SELECT summary_code FROM conversation_turns WHERE customer_id = ?
                   AND summary_code != 'conversation' ORDER BY conversation_turn_id DESC LIMIT 1""",
                (customer,),
            ).fetchone()[0]
            exact_preference = memory.get_preference("preferred_area")
            unified_recency = connection.execute(
                "SELECT value FROM customer_preferences WHERE customer_id = ? ORDER BY rowid DESC LIMIT 1",
                (customer,),
            ).fetchone()[0]
            exact_outage = get_outage(connection, "NORTH", date(2026, 11, 21)).code.value
            unrelated_latest_outage = connection.execute(
                """SELECT area_id FROM outages WHERE start_date <= '2026-11-21'
                   AND '2026-11-21' < end_date ORDER BY start_date DESC, outage_id ASC LIMIT 1"""
            ).fetchone()
            fuzzy_outage = unrelated_latest_outage[0] if unrelated_latest_outage else None
            return {
                "experiment": "task4_retrieval_exact_key_and_date_rank_vs_unified_recency",
                "fixture": "fixed synthetic preferences, competing active areas, and out-of-order dated service history",
                "comparisons": [
                    {"query": "preferred outage area", "current": exact_preference,
                     "alternative": unified_recency, "current_correct": exact_preference == "NORTH",
                     "alternative_correct": unified_recency == "NORTH"},
                    {"query": "outage status for NORTH", "current": exact_outage,
                     "alternative": fuzzy_outage, "current_correct": exact_outage == "OUTAGE_ACTIVE",
                     "alternative_correct": fuzzy_outage == "NORTH"},
                    {"query": "latest service by event date", "current": current_service,
                     "alternative": insertion_baseline, "current_correct": current_service == "outage",
                     "alternative_correct": insertion_baseline == "outage"},
                ],
                "notes": "Current retrieval uses exact preference keys and area IDs, then session date plus insertion ID for service history. The baseline uses latest inserted value/episode without query-key or event-date ranking.",
            }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    result = run()
    text = json.dumps(result, ensure_ascii=False)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        with args.output.open("a", encoding="utf-8") as stream:
            stream.write(text + "\n")
    print(text)


if __name__ == "__main__":
    main()
