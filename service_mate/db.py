"""Create, seed, and open the local SQLite database."""

from contextlib import contextmanager
import json
from pathlib import Path
import sqlite3

from .billing_schema import BILLS_SQL, BILLING_SCHEMA
from .contracts import BillStatus, normalize_code, parse_date, parse_period


DEFAULT_SEED = Path(__file__).resolve().parent.parent / "data" / "seed.json"
SCHEMA_VERSION = 6
BUSY_TIMEOUT_MS = 3000

SERVICE_EPISODES_SQL = """
    CREATE TABLE IF NOT EXISTS service_episodes (
        episode_id TEXT PRIMARY KEY NOT NULL,
        customer_id TEXT NOT NULL REFERENCES customers(customer_id),
        operation_id TEXT UNIQUE REFERENCES reading_operations(operation_id),
        review_id INTEGER UNIQUE REFERENCES service_requests(id),
        kind TEXT NOT NULL CHECK (kind IN ('METER_READING', 'BILL_REVIEW')),
        created_at TEXT NOT NULL,
        summary_code TEXT NOT NULL,
        CHECK ((kind = 'METER_READING' AND review_id IS NULL)
               OR (kind = 'BILL_REVIEW' AND review_id IS NOT NULL AND operation_id IS NULL))
    )
"""

SERVICE_REQUEST_SCHEMA = (
    """
    CREATE TABLE IF NOT EXISTS service_requests (
        id INTEGER PRIMARY KEY,
        customer_id TEXT NOT NULL REFERENCES customers(customer_id),
        bill_id TEXT NOT NULL REFERENCES bills(bill_id),
        kind TEXT NOT NULL CHECK (kind IN ('BILL_CORRECTION', 'MISSING_USAGE')),
        details TEXT NOT NULL,
        missing_kwh INTEGER,
        status TEXT NOT NULL DEFAULT 'OPEN' CHECK (status IN ('OPEN', 'IN_REVIEW', 'CLOSED')),
        filed_on TEXT NOT NULL,
        updated_on TEXT NOT NULL,
        CHECK (
            (kind = 'MISSING_USAGE' AND typeof(missing_kwh) = 'integer'
             AND missing_kwh BETWEEN 1 AND 999999)
            OR (kind = 'BILL_CORRECTION' AND missing_kwh IS NULL AND length(trim(details)) > 0)
        )
    )
    """,
    """CREATE UNIQUE INDEX IF NOT EXISTS requests_by_missing_usage
       ON service_requests(customer_id, bill_id, missing_kwh) WHERE kind = 'MISSING_USAGE'""",
    """CREATE UNIQUE INDEX IF NOT EXISTS requests_by_correction
       ON service_requests(customer_id, bill_id, details COLLATE NOCASE) WHERE kind = 'BILL_CORRECTION'""",
    "CREATE INDEX IF NOT EXISTS requests_by_account ON service_requests(customer_id, id DESC)",
)

SCHEMA = (
    """
    CREATE TABLE areas (
        area_id TEXT PRIMARY KEY NOT NULL
    )
    """,
    """
    CREATE TABLE customers (
        customer_id TEXT PRIMARY KEY NOT NULL,
        area_id TEXT NOT NULL REFERENCES areas(area_id)
    )
    """,
    """
    CREATE TABLE meters (
        meter_id TEXT PRIMARY KEY NOT NULL,
        customer_id TEXT NOT NULL UNIQUE REFERENCES customers(customer_id)
    )
    """,
    BILLS_SQL,
    """
    CREATE TABLE outages (
        outage_id TEXT PRIMARY KEY NOT NULL,
        area_id TEXT NOT NULL REFERENCES areas(area_id),
        start_date TEXT NOT NULL,
        end_date TEXT NOT NULL,
        summary_code TEXT NOT NULL,
        CHECK (start_date < end_date)
    )
    """,
    "CREATE INDEX outages_by_area_and_start ON outages(area_id, start_date DESC, outage_id)",
    """
    CREATE TABLE readings (
        reading_id TEXT PRIMARY KEY NOT NULL,
        meter_id TEXT NOT NULL REFERENCES meters(meter_id),
        reading_date TEXT NOT NULL,
        value_kwh INTEGER NOT NULL
            CHECK (typeof(value_kwh) = 'integer' AND value_kwh BETWEEN 0 AND 999999),
        operation_id TEXT UNIQUE,
        UNIQUE (meter_id, reading_date)
    )
    """,
)

SEED_FIELDS = {
    "areas": ("area_id",),
    "customers": ("customer_id", "area_id"),
    "meters": ("meter_id", "customer_id"),
    "bills": ("bill_id", "customer_id", "period", "amount_paise", "status", "due_date"),
    "outages": ("outage_id", "area_id", "start_date", "end_date", "summary_code"),
    "readings": ("reading_id", "meter_id", "reading_date", "value_kwh"),
}


class SeedError(ValueError):
    """The seed file cannot be safely imported."""


class DatabaseError(RuntimeError):
    """The database has not been set up or has an unsupported version."""


def _seed_value(field: str, value: object) -> str | int:
    """Validate and normalize a seed value according to the target database field."""
    if field in ("amount_paise", "value_kwh"):
        maximum = 999999 if field == "value_kwh" else 2**63 - 1
        if type(value) is not int or not 0 <= value <= maximum:
            raise ValueError(f"{field} must be an integer between 0 and {maximum}.")
        return value
    if not isinstance(value, str):
        raise ValueError(f"{field} must be a string.")
    if field.endswith("_date"):
        return parse_date(value).isoformat()
    if field == "period":
        return parse_period(value)
    if field == "status":
        return BillStatus(value).value
    return normalize_code(value)


def load_seed(
    path: Path, *, fields_by_table: dict[str, tuple[str, ...]] = SEED_FIELDS,
) -> dict[str, list[tuple[str | int, ...]]]:
    """Read the JSON fixture and validate its records against the expected table fields."""
    with path.open(encoding="utf-8") as source:
        data = json.load(source)
    if not isinstance(data, dict) or set(data) != set(fields_by_table):
        raise SeedError("Expected seed tables: " + ", ".join(fields_by_table))
    validated = {}
    for table, fields in fields_by_table.items():
        if not isinstance(data[table], list):
            raise SeedError(f"Seed table {table} must be a list.")
        rows = []
        for position, record in enumerate(data[table], start=1):
            if not isinstance(record, dict) or set(record) != set(fields):
                raise SeedError(f"{table} row {position} must contain: {', '.join(fields)}.")
            try:
                rows.append(tuple(_seed_value(field, record[field]) for field in fields))
            except ValueError as error:
                raise SeedError(f"{table} row {position}: {error}") from error
        validated[table] = rows
    return validated


@contextmanager
def _connection(path: Path, *, read_only: bool):
    """Open a configured SQLite connection and close it when the caller is done."""
    database = path.resolve()
    connect_path = database.as_uri() + "?mode=ro" if read_only else str(database)
    connection = sqlite3.connect(connect_path, uri=read_only, timeout=BUSY_TIMEOUT_MS / 1000)
    try:
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        yield connection
    finally:
        connection.close()


def _migrate_bill_reviews(connection: sqlite3.Connection, path: Path) -> None:
    """Bring review requests from the legacy sidecar into the main billing database."""
    legacy = path.with_name(f"{path.stem}-bill-reviews.sqlite")
    if not legacy.is_file():
        return
    with _connection(legacy, read_only=True) as source:
        columns = {row["name"] for row in source.execute("PRAGMA table_info(bill_reviews)")}
        if not columns:
            return
        status = "status" if "status" in columns else "'OPEN'"
        rows = source.execute(
            f"""SELECT id, customer_id, bill_id, bill_period, missing_kwh, filed_on, {status} AS status
                FROM bill_reviews ORDER BY id"""
        )
        connection.executemany(
            """INSERT INTO service_requests
                   (id, customer_id, bill_id, kind, details, missing_kwh, filed_on, updated_on, status)
               SELECT ?, customer_id, bill_id, 'MISSING_USAGE', '', ?, ?, ?, ?
               FROM bills WHERE customer_id = ? AND bill_id = ? AND period = ?""",
            ((row["id"], row["missing_kwh"], row["filed_on"], row["filed_on"], row["status"],
              row["customer_id"], row["bill_id"], row["bill_period"]) for row in rows),
        )


def _prepare_schema(connection: sqlite3.Connection, path: Path) -> bool:
    """Create or upgrade the SQLite schema and report whether the database was uninitialized."""
    version = connection.execute("PRAGMA user_version").fetchone()[0]
    if version == SCHEMA_VERSION:
        return False
    if version == 1:
        # Version 1 has no foreign keys pointing at bills. Rebuild its status constraint.
        connection.execute("ALTER TABLE bills RENAME TO bills_v1")
        connection.execute(BILLS_SQL)
        connection.execute(
            """INSERT INTO bills (bill_id, customer_id, period, amount_paise, status, due_date)
               SELECT bill_id, customer_id, period, amount_paise, status, due_date FROM bills_v1"""
        )
        connection.execute("DROP TABLE bills_v1")
    elif version == 0:
        existing = connection.execute(
            "SELECT 1 FROM sqlite_master WHERE name NOT LIKE 'sqlite_%' LIMIT 1"
        ).fetchone()
        if existing:
            raise DatabaseError("Choose an empty file or a ServiceMate database.")
        for statement in SCHEMA:
            connection.execute(statement)
    elif version not in {2, 3, 4, 5}:
        raise DatabaseError(f"Unsupported database schema version {version}.")

    if version < 2:
        for statement in BILLING_SCHEMA:
            connection.execute(statement)

    runtime_tables = (
        """
        CREATE TABLE IF NOT EXISTS reading_operations (
            operation_id TEXT PRIMARY KEY NOT NULL,
            customer_id TEXT NOT NULL REFERENCES customers(customer_id),
            meter_id TEXT NOT NULL REFERENCES meters(meter_id),
            reading_date TEXT NOT NULL,
            value_kwh INTEGER NOT NULL
                CHECK (typeof(value_kwh) = 'integer' AND value_kwh BETWEEN 0 AND 999999),
            state TEXT NOT NULL CHECK (state IN ('PENDING_APPROVAL', 'APPROVED', 'COMMITTED', 'CANCELED')),
            created_turn INTEGER NOT NULL CHECK (created_turn >= 1),
            UNIQUE (meter_id, reading_date)
        )
        """,
        SERVICE_EPISODES_SQL,
        """
        CREATE TABLE IF NOT EXISTS conversation_turns (
            conversation_turn_id INTEGER PRIMARY KEY,
            customer_id TEXT NOT NULL REFERENCES customers(customer_id),
            session_id TEXT NOT NULL,
            turn_index INTEGER NOT NULL,
            session_date TEXT NOT NULL,
            summary_code TEXT NOT NULL,
            outcomes TEXT NOT NULL,
            slots_json TEXT NOT NULL DEFAULT '{}',
            UNIQUE (session_id, turn_index)
        )
        """,
        """
        CREATE TABLE IF NOT EXISTS customer_preferences (
            customer_id TEXT NOT NULL REFERENCES customers(customer_id),
            key TEXT NOT NULL,
            value TEXT NOT NULL,
            consented INTEGER NOT NULL CHECK (consented IN (0, 1)),
            updated_date TEXT NOT NULL,
            PRIMARY KEY (customer_id, key)
        )
        """,
        """
        CREATE TABLE IF NOT EXISTS pending_preferences (
            pending_id INTEGER PRIMARY KEY,
            customer_id TEXT NOT NULL REFERENCES customers(customer_id),
            key TEXT NOT NULL,
            value TEXT NOT NULL,
            proposed_date TEXT NOT NULL
        )
        """,
        """
        CREATE TABLE IF NOT EXISTS tool_circuits (
            tool_name TEXT PRIMARY KEY NOT NULL,
            state TEXT NOT NULL CHECK (state IN ('CLOSED', 'OPEN')),
            consecutive_failures INTEGER NOT NULL CHECK (consecutive_failures >= 0),
            opened_at TEXT,
            updated_at TEXT NOT NULL
        )
        """,
    )
    for statement in runtime_tables:
        connection.execute(statement)
    columns = {row["name"] for row in connection.execute("PRAGMA table_info(conversation_turns)")}
    if "slots_json" not in columns:
        connection.execute("ALTER TABLE conversation_turns ADD COLUMN slots_json TEXT NOT NULL DEFAULT '{}'")
    customer_columns = {row["name"] for row in connection.execute("PRAGMA table_info(customers)")}
    if "memory_revision" not in customer_columns:
        connection.execute("ALTER TABLE customers ADD COLUMN memory_revision INTEGER NOT NULL DEFAULT 0")
    for statement in SERVICE_REQUEST_SCHEMA:
        connection.execute(statement)
    if version in {2, 3}:
        _migrate_bill_reviews(connection, path)
    if "review_id" not in {row["name"] for row in connection.execute("PRAGMA table_info(service_episodes)")}:
        connection.execute("ALTER TABLE service_episodes RENAME TO service_episodes_v5")
        connection.execute(SERVICE_EPISODES_SQL)
        columns = "episode_id, customer_id, operation_id, kind, created_at, summary_code"
        connection.execute(f"INSERT INTO service_episodes ({columns}) SELECT {columns} FROM service_episodes_v5")
        connection.execute("DROP TABLE service_episodes_v5")
    connection.execute(
        """INSERT INTO service_episodes (episode_id, customer_id, review_id, kind, created_at, summary_code)
           SELECT 'BR-E-' || id, customer_id, id, 'BILL_REVIEW', filed_on, 'REVIEW_FILED'
           FROM service_requests WHERE true ON CONFLICT DO NOTHING"""
    )
    connection.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")
    return version == 0


def _clear_database(connection: sqlite3.Connection) -> None:
    # Delete dependent records before the rows they reference.
    delete_order = (
        "conversation_turns", "customer_preferences", "pending_preferences",
        "service_episodes", "service_requests", "reading_operations", "tool_circuits", "billing_ledger",
        "billing_imports", "readings", "bills", "meters", "customers", "outages", "areas",
    )
    tables = {
        row["name"] for row in connection.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT GLOB 'sqlite_*'"
        )
    }
    if tables != set(delete_order):
        raise DatabaseError("Reset requires a standard ServiceMate database schema.")
    for table in delete_order:
        connection.execute(f"DELETE FROM {table}")


@contextmanager
def write_database(path: Path, *, reset: bool = False):
    """Create or upgrade the schema and do all requested writes in one transaction."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with _connection(path, read_only=False) as connection, connection:
        connection.execute("BEGIN IMMEDIATE")
        created = _prepare_schema(connection, path)
        if reset and not created:
            _clear_database(connection)
        yield connection, created


def initialize_db(path: Path, seed_path: Path = DEFAULT_SEED) -> bool:
    """Load the regression fixture once and upgrade existing databases in place."""
    with write_database(path) as (connection, created):
        if not created:
            return False
        seed = load_seed(seed_path)
        for table, fields in SEED_FIELDS.items():
            placeholders = ", ".join("?" for _ in fields)
            columns = ", ".join(fields)
            try:
                connection.executemany(
                    f"INSERT INTO {table} ({columns}) VALUES ({placeholders})", seed[table]
                )
            except sqlite3.IntegrityError as error:
                raise SeedError(f"Invalid rows or references in seed table {table}: {error}") from error
        return True


@contextmanager
def open_db(path: Path):
    """Open a seeded database read-only for the Phase 1 tools."""
    if not path.is_file():
        raise DatabaseError("Database does not exist. Run import-billing or init first.")
    with _connection(path, read_only=True) as connection:
        version = connection.execute("PRAGMA user_version").fetchone()[0]
        if version == 1:
            raise DatabaseError("Upgrade this version 1 database with init or import-billing first.")
        if version not in {2, 3, 4, 5, SCHEMA_VERSION}:
            raise DatabaseError(f"Unsupported database schema version {version}.")
        yield connection
