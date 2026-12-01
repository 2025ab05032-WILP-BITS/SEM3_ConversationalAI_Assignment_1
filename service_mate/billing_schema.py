"""Schema for the workbook snapshot and its link to application bills."""

BILLS_SQL = """
CREATE TABLE bills (
    bill_id TEXT PRIMARY KEY NOT NULL,
    customer_id TEXT NOT NULL REFERENCES customers(customer_id),
    period TEXT NOT NULL,
    amount_paise INTEGER NOT NULL
        CHECK (typeof(amount_paise) = 'integer' AND amount_paise >= 0),
    status TEXT NOT NULL CHECK (status IN ('DUE', 'PAID', 'PENDING', 'OVERDUE')),
    due_date TEXT NOT NULL,
    UNIQUE (customer_id, period)
)
"""

# Workbook order is the import contract. Money columns are stored in integer paise.
WORKBOOK_COLUMNS = (
    ("S.No", "source_serial", "integer"),
    ("RR No", "rr_no", "text"),
    ("Account ID", "account_id", "text"),
    ("Sub Dvn", "subdivision_code", "text"),
    ("MR Code", "meter_reader_code", "text"),
    ("Consumer Name & Address", "consumer_name_and_address", "text"),
    ("Tariff", "tariff_code", "text"),
    ("Sanc Load (kW)", "sanctioned_load_kw", "decimal"),
    ("GJS Reg Date", "gjs_registration_date", "date"),
    ("Avg FY 22-23", "average_fy_22_23_kwh", "decimal"),
    ("Prev Rdg", "previous_reading_kwh", "integer"),
    ("Pres Rdg", "present_reading_kwh", "integer"),
    ("Consumption (kWh)", "consumption_kwh", "integer"),
    ("Eligible Units", "eligible_units_kwh", "integer"),
    ("Chargeable Units", "chargeable_units_kwh", "integer"),
    ("Fixed Chg (₹)", "fixed_charge_paise", "money"),
    ("Energy Chg (₹)", "energy_charge_paise", "money"),
    ("FPPCA Chg (₹)", "fppca_charge_paise", "money"),
    ("Tax @ 9% (₹)", "tax_9_percent_paise", "money"),
    ("Sub-Total 1 (₹)", "gross_subtotal_paise", "money"),
    ("Sub Fixed (₹)", "subsidy_fixed_paise", "money"),
    ("Sub Energy (₹)", "subsidy_energy_paise", "money"),
    ("Sub FPPCA (₹)", "subsidy_fppca_paise", "money"),
    ("Sub Tax 9% (₹)", "subsidy_tax_9_percent_paise", "money"),
    ("Sub-Total 2 (₹)", "subsidy_subtotal_paise", "money"),
    ("Bill Sub-Total (₹)", "bill_subtotal_paise", "money"),
    ("Arrears (₹)", "arrears_paise", "money"),
    ("Current Bill (₹)", "current_bill_paise", "money"),
    ("Net Payable (₹)", "net_payable_paise", "money"),
    ("Payment Status", "payment_status", "text"),
)

SQL_TYPE = {"integer": "INTEGER", "text": "TEXT", "date": "TEXT",
            "decimal": "REAL", "money": "INTEGER"}

LEDGER_FIELDS = tuple(field for _, field, _ in WORKBOOK_COLUMNS)

BILLING_SCHEMA = (
    """
    CREATE TABLE billing_imports (
        import_id INTEGER PRIMARY KEY,
        source_filename TEXT NOT NULL,
        source_sha256 TEXT NOT NULL,
        source_sheet TEXT NOT NULL,
        period TEXT NOT NULL,
        due_date TEXT NOT NULL,
        previous_reading_date TEXT NOT NULL,
        present_reading_date TEXT NOT NULL,
        row_count INTEGER NOT NULL CHECK (row_count > 0),
        UNIQUE (source_sha256, period)
    )
    """,
    """
    CREATE TABLE billing_ledger (
        bill_id TEXT PRIMARY KEY NOT NULL REFERENCES bills(bill_id),
        import_id INTEGER NOT NULL REFERENCES billing_imports(import_id),
        """ + ",\n        ".join(
            f"{field} {SQL_TYPE[kind]} NOT NULL" for _, field, kind in WORKBOOK_COLUMNS
        ) + """,
        UNIQUE (import_id, source_serial),
        UNIQUE (import_id, account_id)
    )
    """,
)
