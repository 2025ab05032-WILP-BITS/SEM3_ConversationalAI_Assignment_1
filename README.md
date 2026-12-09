# ServiceMate V34

Use Python 3.11 or later and run commands from the repository root.

## Team dataset and setup

Use `data/Sample_billing_data_45.csv` for customers, meters, bills, and historical meter readings. Use `data/service_areas_outages.json` for the four named demonstration areas and the two sample outages. The CSV's meter-reader codes supply the billing accounts' area codes.

**Do not use, copy, or recreate `data/seed.json` for team walkthroughs, demos, or new data.** Existing automated regression tests use it as a fixture.

```powershell
python -m service_mate import-billing --db runtime/billing-45.sqlite --csv data/Sample_billing_data_45.csv --service-data data/service_areas_outages.json --period 2026-11 --due-date 2026-11-25 --previous-reading-date 2026-10-20 --present-reading-date 2026-11-20
```

Start with a fresh database for the team dataset. The import creates the SQLite file and loads 45 accounts, 45 meters, 45 bills, 90 meter readings, and two outages. Repeating the command with the same inputs skips the billing import. The dates specify the demonstration snapshot. Use the resulting database for all manual components.

Add `--reset` to the import command to clear the target database and reload the original demo data. A failed reload preserves the previous SQLite data.

```powershell
python -m service_mate bill --db runtime/billing-45.sqlite --customer 2453076000 --date 2026-11-20 --json
python -m service_mate outage --db runtime/billing-45.sqlite --area North --date 2026-11-20 --json
```

See the [complete local guide](COMPLETE_GUIDE.md) for chat, test commands, and evidence collection.

## Streamlit demo app

From the repository root, install the optional UI dependency and launch the app.

```powershell
python -m pip install -r requirements-ui.txt
python -m streamlit run app.py
```

Open `http://127.0.0.1:8501` if it does not open automatically. The app imports the synthetic November 2026 snapshot into `runtime/streamlit/billing.sqlite` on first launch. Scenario runs create separate databases under `runtime/streamlit/scenarios`. The existing CLI uses its own database and log paths.

For free-text interpretation, start Ollama and install `llama3.2:3b` with `ollama pull llama3.2:3b` if needed. Pick another installed model on **Demo & Evidence**, or set `SERVICEMATE_UI_MODEL` before launching. `SERVICEMATE_OLLAMA_URL` sets the Ollama endpoint and `SERVICEMATE_UI_RUNTIME` overrides the UI runtime directory. Guided bill, outage, reading, receipt, and memory controls work with the database when Ollama is offline.

In **Chat**, turn on **Use Ollama for guided requests** to send guided bill, outage, and meter-reading requests through the selected model. Each reply shows the number of model calls and available token counts. Ollama interprets the request, and the service tools retrieve the records and enforce confirmation before a write. Turn the switch off for direct guided requests.

- **Chat** supports guided and free-text requests and reviews meter readings before approval.
- **Bill Review** clarifies missing usage, asks before filing a review, and looks up saved requests by their BR reference or the latest request for the account. Try “My November bill looks wrong. You missed 42 units.” Demo review requests are stored locally alongside the selected billing database.
- **My Service** shows the active account’s preferences, receipts, and service history.
- **Demo & Evidence** starts dated sessions and runs reproducible backend checks. For the three required evidence scenes, use **Retry and save one reading**, **Reading confirmation after restart**, and **Memory across three dated sessions**. Download the generated JSONL for the report.

Use **Start a demo session** with **Keep current database** to revisit the same account on a different date. A browser refresh clears the visible transcript. Saved preferences, receipts, pending reading operations, and tool circuit state live in SQLite. Readings are demo data, and the account picker represents a synthetic identity switch for local presentation.

Preference proposals stay in the active session's memory and enter SQLite only after explicit approval. “What do you remember about me?” reports approved personal preferences; service requests are retained separately as operational history and can be queried with “What was my last service request?” Forgetting preferences deletes personal preference rows while retaining operational service history. The default Ollama budget is 8,192 context tokens with 512 reserved for generation; measured system rules, history, preferences, tool results, and the current turn are fitted within the remaining input budget.

## Team implementation workflow

Use the existing modules and fixed scenarios rather than starting a second application structure.

### 1. Verify the baseline

```bash
python3 -m unittest discover -s tests -p 'test*.py'
python -m service_mate import-billing --db runtime/billing-45.sqlite --csv data/Sample_billing_data_45.csv --service-data data/service_areas_outages.json --period 2026-11 --due-date 2026-11-25 --previous-reading-date 2026-10-20 --present-reading-date 2026-11-20
python -m service_mate bill --db runtime/billing-45.sqlite --customer 2453076000 --date 2026-11-20 --json
python -m service_mate outage --db runtime/billing-45.sqlite --area North --date 2026-11-20 --json
```

Record the automated test results separately from the manual CSV-based checks.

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
