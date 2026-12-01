"""Run ServiceMate setup, lookup commands, and terminal chat."""

import argparse
from pathlib import Path
import sqlite3
import sys

from .billing_import import import_billing
from .chat import add_chat_command, run_chat
from .contracts import parse_date
from .db import DEFAULT_SEED, DatabaseError, initialize_db, open_db
from .llm import ModelError
from .replies import display
from .tools import get_bill, get_outage


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="ServiceMate V34 electricity customer service.")
    commands = parser.add_subparsers(dest="command", required=True)

    init = commands.add_parser("init", help="Create the database and load synthetic seed data.")
    init.add_argument("--db", type=Path, required=True)
    init.add_argument("--seed", type=Path, default=DEFAULT_SEED)

    billing = commands.add_parser("import-billing", help="Load the billing ledger from an ODS file.")
    billing.add_argument("--db", required=True, type=Path)
    billing.add_argument("--ods", required=True, type=Path)
    billing.add_argument("--period", required=True, help="Billing period in YYYY-MM format.")
    billing.add_argument("--due-date", required=True)
    billing.add_argument("--previous-reading-date", required=True)
    billing.add_argument("--present-reading-date", required=True)

    bill = commands.add_parser("bill", help="Look up a bill within a synthetic customer account.")
    bill.add_argument("--customer", required=True)
    bill_filter = bill.add_mutually_exclusive_group()
    bill_filter.add_argument("--bill-id")
    bill_filter.add_argument("--period", help="Billing period in YYYY-MM format.")

    outage = commands.add_parser("outage", help="Look up an active outage for a service area.")
    outage.add_argument("--area", required=True)

    for command in (bill, outage):
        command.add_argument("--db", type=Path, required=True)
        command.add_argument("--date", required=True, help="Session date in YYYY-MM-DD format.")
        command.add_argument("--json", action="store_true", help="Print a structured outcome.")
    add_chat_command(commands)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        if args.command == "init":
            created = initialize_db(args.db, args.seed)
            print("Database seeded." if created else "Database already initialized.")
            return 0

        if args.command == "import-billing":
            result = import_billing(
                args.db, args.ods, period=args.period,
                due=parse_date(args.due_date),
                previous=parse_date(args.previous_reading_date),
                present=parse_date(args.present_reading_date),
            )
            if result.already_loaded:
                print(f"This workbook and period are already loaded ({result.rows} billing records).")
            else:
                print(f"Imported {result.rows} billing records.")
            return 0

        if args.command == "chat":
            return run_chat(args)

        session_date = parse_date(args.date)
        with open_db(args.db) as connection:
            if args.command == "bill":
                result = get_bill(
                    connection, args.customer, session_date,
                    bill_id=args.bill_id, period=args.period,
                )
            else:
                result = get_outage(connection, args.area, session_date)
        print(display(result, structured=args.json))
        return 0
    except (OSError, ValueError, sqlite3.Error, DatabaseError, ModelError) as error:
        print(f"ServiceMate: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
