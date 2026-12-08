## ServiceMate V34 billing data

Use Python 3.11 or later. Billing import and fixture tests use Python's standard library. Run the commands from the repository root.

| File | Contents |
|---|---|
| `data/Sample_billing_data.ods` | Original 15 mock billing records across 30 columns. |
| `data/Sample_billing_data_45.csv` | The same 15 records plus 30 synthetic accounts with unique account and meter IDs. |
| `data/seed.json` | Fixed test fixture with three customers, three meters, three bills, three readings, and two outages. |
| `data/test_plan.md` | Planned scenarios and expected outcomes for team testing. |

### Load billing data into SQLite

```powershell
python -m service_mate import-billing --db runtime/billing-15.sqlite --ods data/Sample_billing_data.ods --period 2026-11 --due-date 2026-11-25 --previous-reading-date 2026-10-20 --present-reading-date 2026-11-20
python -m service_mate bill --db runtime/billing-15.sqlite --customer 2453076000 --date 2026-11-30 --json
```

The dates are demo assumptions. The importer preserves all 30 columns in `billing_ledger`, stores two dated readings per meter, and skips duplicate imports of the same workbook and period.

For all 45 records, open the CSV as UTF-8 with comma delimiters and leave monetary columns numeric. Set `RR No`, `Account ID`, `Sub Dvn`, `MR Code`, and `GJS Reg Date` to text. Save it as `data/Sample_billing_data_45.ods`, then use that file with `--ods` and a fresh database such as `runtime/billing-45.sqlite`. The importer accepts ODS.

### Run the team fixture and import tests

Use the fixed fixture for repeatable outage, account-boundary, and multi-turn tests. The billing workbook supplies account and billing data.

```powershell
python -m service_mate init --db runtime/fixture.sqlite
python -m service_mate outage --db runtime/fixture.sqlite --area North --date 2026-11-20 --json
python -m unittest discover -s tests -p test_billing_import.py
```

Chnages committed ..

## Team implementation workflow

Use the existing modules and fixed scenarios rather than starting a second application structure.

### 1. Verify the baseline

```bash
python3 -m unittest discover -s tests -p 'test*.py'
python3 -m service_mate init --db runtime/fixture.sqlite
python3 -m service_mate bill --db runtime/fixture.sqlite --customer C001 --date 2026-11-20 --json
python3 -m service_mate outage --db runtime/fixture.sqlite --area North --date 2026-11-20 --json
```

The baseline should retain the existing behavior and pass all current tests before feature work begins.

### 2. Build the first vertical slice

Extend the existing modules in this order:

1. Add the pending meter-reading and operation tables to `service_mate/db.py`.
2. Add validated reading preparation and confirmation in `service_mate/tools.py` and `service_mate/agent.py`.
3. Add one operation/receipt implementation so a repeated request cannot create duplicate readings.
4. Add a write-capable test database context in `tests/` and add R01–R12 cases.
5. Add V34 retry and circuit state without changing the existing read-tool interfaces.

### 3. Preserve the architecture

- `service_mate/agent.py` owns turn state and ReAct sequencing.
- `service_mate/intents.py` owns plan validation and grounding checks.
- `service_mate/tools.py` owns input validation and database tool operations.
- `service_mate/db.py` owns schema, migrations, seed data and transaction boundaries.
- `service_mate/audit.py` owns privacy-safe JSONL events.
- `service_mate/chat.py` owns terminal and JSONL interaction.
- `prompts/` owns system prompt versions and few-shot examples.

Additional design and experiment scaffolding is documented in:

- `docs/architecture.md`
- `experiments/README.md`
- `evidence/README.md`

### 4. Add evidence continuously

Use the fixed scenarios in `data/test_plan.md`, and store final-run output under `evidence/`. A report number should be traceable to an unedited JSONL or test summary. Do not put credentials or real customer data in logs or reports.