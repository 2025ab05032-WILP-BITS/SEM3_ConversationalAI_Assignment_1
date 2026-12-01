# ServiceMate V34

This Python project sets up a fictional electricity service database and provides bill and outage lookups through a terminal chat or direct commands. Python 3.11 or later is required. Python's built-in SQLite module and test runner cover all Phase 1 commands.

## Load and use your billing workbook

From the project directory, load the workbook into the project database:

```powershell
python -m service_mate import-billing --db runtime/billing.sqlite --ods "../../Sample_billing_data.ods" --period 2026-11 --due-date 2026-11-25 --previous-reading-date 2026-10-20 --present-reading-date 2026-11-20
```

The import creates or upgrades the database. Run it again with the same workbook, period and dates to check the existing import without inserting duplicates. The source contains a subsidy registration date. It has no billing period, due date or meter reading dates. The dates in this command are demo assumptions. The source payment status is imported as recorded.

The billing ledger stores all 30 source columns for each of the 15 mock billing records. Spreadsheet formula columns use their saved values. The workbook TOTAL row is a summary. Monetary values are stored in integer paise. The original account ID remains text, and RR No is used as the meter key. The area ID uses the meter-reader code for grouping in this demo. The workbook has no outage records.

Use a mock account ID from the workbook to look up its bill or start terminal chat:

```powershell
python -m service_mate bill --db runtime/billing.sqlite --customer 2453076000 --date 2026-11-30
python -m service_mate chat --db runtime/billing.sqlite --customer 2453076000 --date 2026-11-30
sqlite3 -readonly runtime/billing.sqlite ".schema billing_ledger"
```

`billing_ledger` contains the detailed snapshot and `billing_imports` records the source file, sheet, dates and checksum. The app uses `bills` for account-scoped lookups and `readings` for the two dated meter readings. Use this importer only with the workbook's mock records. The consumer name and address column is stored locally as supplied and is omitted from customer replies and audit logs.

## Run the regression fixture

Run these commands from the project directory in PowerShell.

```powershell
python -c "import sqlite3; print(sqlite3.sqlite_version)"
python -m service_mate init --db runtime/demo.sqlite
python -m service_mate bill --db runtime/demo.sqlite --customer C001 --date 2026-11-20
python -m service_mate bill --db runtime/demo.sqlite --customer C001 --period 2026-10 --date 2026-11-20
python -m service_mate outage --db runtime/demo.sqlite --area North --date 2026-11-20
python -m service_mate outage --db runtime/demo.sqlite --area East --date 2026-11-20 --json
python -m unittest discover -s tests -v
```

The first bill lookup returns B101 with INR 842.50 due on 2026-11-25. North has an active outage on that date. East is clear. Omitting `--period` and `--bill-id` selects the latest bill visible on the session date. Lookups open the database in read-only mode.

`--customer` sets the scope to a fictional account for the demo. The bill tool filters by the scoped account even when a specific bill ID is supplied. A bill from another account produces the same outward response as a missing bill. `--json` prints a stable outcome code, data where applicable, and a retryable flag. A handled business outcome such as `BILL_NOT_FOUND` or `AREA_UNKNOWN` exits normally. A missing database or invalid date exits with an error.

## Start the terminal chat

Start Ollama and initialize the database with the command above. Then run from the project folder:

```powershell
python -m service_mate chat --db runtime/demo.sqlite --customer C001 --date 2026-11-20
```

At startup, enter a number to select an installed Ollama model, or press Enter to use the suggested choice. If the menu has no models, run `ollama pull qwen2.5:3b` to add one. Add `--model llama3.2:latest` to choose that model directly, or set `SERVICEMATE_MODEL` for a default.

At the `You>` prompt, type:

1. `Is there an outage in North? If so, show my bill.` On this seed date, North has an active outage, so the assistant also retrieves bill B101.
2. `Is there an outage in East? If so, show my bill.` East is clear, so the assistant skips the bill lookup.
3. `Is there an outage?` Then send `North` when asked for the area.

Use `/help` for commands, `/cancel` to clear a pending lookup, and `/exit` to leave. This phase handles bill and outage lookups. Bill periods are given in `YYYY-MM` format.

The default mode is `react`. Add `--mode baseline` to use the same model and tools with a fixed order where conditional follow-ups must be requested separately. Add `--prompt v1`, `--few-shot`, or `--temperature 0.3` for later comparisons. Set `--ollama-url` or `OLLAMA_BASE_URL` to an approved Ollama endpoint if the service runs elsewhere.

For automation, add `--io jsonl` and optionally pin a model with `--model`. Send one JSON object per stdin line, for example `{"text":"Show my bill."}`. It emits a session header and a reply with outcome codes for each turn. In either mode, the separate audit file defaults to `runtime/chat.jsonl`. Set `--log` to pick a path. The log records call status, timing and available token counts. It omits chat text, raw model output, customer IDs and billing details.

`python -m unittest discover -s tests -v` runs the SQLite, workbook importer and terminal chat tests, including a scripted model and an HTTP client stub. The terminal commands above can be used to verify a live Ollama model.

## Data and tests

The seed in `data/seed.json` has four areas, three fictional customers, three meters, three bills, two outages and three dated meter readings. The billing fields use `Sample_billing_data.ods` as a reference. The records and IDs were made up for repeatable tests. Amounts are stored in integer paise and readings in integer kWh. Outage end dates are exclusive.

Initialization loads the seed once. To try another seed, pass `--seed PATH` with a new `--db` file. Existing initialized databases keep their records, including any later application changes.

`data/test_plan.md` records expected outcomes for all planned assignment cases. The automated Phase 1 tests exercise seed validation, account boundaries, bill visibility, outage date boundaries, and the CLI. Python, SQLite and the two proposed model tags should be checked on BITS Prayogshala before model experiments. Phase 1 needs no running model.

