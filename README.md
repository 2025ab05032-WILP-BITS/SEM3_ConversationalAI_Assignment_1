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

## Ollama setup

run below command to set up ollama
Linux :  
```bash 
curl -fsSL https://ollama.com/install.sh | sh```

PowerShell : 
```powershell
irm https://ollama.com/install.ps1 | iex
```

```
ollama pull qwen2.5:3b && ollama pull llama3.2:1b && ollama pull llama3.2:3b && ollama pull qwen3:4b-q4_K_M
```


## Streamlit demo app

From the repository root, install the optional UI dependency and launch the app.

```powershell
python -m pip install -r requirements-ui.txt
python -m streamlit run app.py
```

Open `http://127.0.0.1:8501` if it does not open automatically. The app imports the synthetic November 2026 snapshot into `runtime/streamlit/billing.sqlite` on first launch. Scenario runs create separate databases under `runtime/streamlit/scenarios`. The existing CLI uses its own database and log paths.

For free-text interpretation, start Ollama and install the primary model `qwen2.5:3b` with `ollama pull qwen2.5:3b` if needed. Set `SERVICEMATE_MODEL` to override the default for the CLI, UI and experiments. `SERVICEMATE_UI_MODEL` remains an optional UI-only override. **Developer → Demo & Evidence** can select a model for the developer session. `SERVICEMATE_OLLAMA_URL` sets the Ollama endpoint and `SERVICEMATE_UI_RUNTIME` overrides the UI runtime directory.

In **Developer → Chat tools**, turn on **Use Ollama for chat and guided requests** to use the selected model for guided bill, outage, and meter-reading requests, as well as typed bill reviews, preference questions, and reading shortcuts. Each reply shows the number of interpretation attempts and available chat token counts. Confirmations, cancellations, and receipt lookups use direct handling.

- **User** provides one conversation for bills, outages, readings, receipts, preferences, and bill requests. Switch the synthetic **Account** in the sidebar. **My Service → Service Requests** lists the selected account's submitted requests.
- **Developer** contains **Chat tools**, the guided **Bill Review** panel, **My Service**, and **Demo & Evidence**. For the three required evidence scenes, use **Retry and save one reading**, **Reading confirmation after restart**, and **Memory across three dated sessions**. Download the generated JSONL for the report.

Under **Developer → Demo & Evidence**, use **Start a demo session** with **Keep current database** to revisit the same account on a different date. User chat uses the standard demo date and its own conversation. Saved preferences, receipts, pending readings, and filed reviews survive a browser refresh in the selected SQLite database. Both account pickers use synthetic accounts.

Preference proposals stay in the active session's memory and enter SQLite only after explicit approval. “What do you remember about me?” reports approved personal preferences; service requests are retained separately as operational history and can be queried with “What was my last service request?” Forgetting preferences deletes personal preference rows while retaining operational service history. The default Ollama budget is 8,192 context tokens with 512 reserved for generation; measured system rules, history, preferences, tool results, and the current turn are fitted within the remaining input budget.

## Test bill corrections and missing usage

Confirmed bill requests have a BR reference and start open for review. Their status is saved in the same SQLite database as the bill. Applying a revised charge is a separate billing step.

### Command line

```powershell
python -m service_mate import-billing --db runtime/bill-requests-demo.sqlite --csv data/Sample_billing_data_45.csv --service-data data/service_areas_outages.json --period 2026-11 --due-date 2026-11-25 --previous-reading-date 2026-10-20 --present-reading-date 2026-11-20
python -m service_mate chat --offline --db runtime/bill-requests-demo.sqlite --customer 2453076000 --date 2026-11-21 --log runtime/bill-requests-demo.jsonl
```

Type these messages one at a time. The bill request workflow runs without Ollama.

1. `Show my November bill.`
2. `You missed 42 units.`
3. `It's the amount missing.`
4. `Actually, make it 45 units.`
5. `Yes, please.`
6. `Any update on that request?`

Expect one open request for 45 kWh. The first reference in a fresh database is `BR-1042`. Use `/exit`, reopen chat with the same command, and type `Check BR-1042.` (or use the reference from your run).

To test a general correction, type `My November bill is wrong.`, followed by `The fixed charge appears twice.` and `Go ahead.` Expect a separate open request.

### Streamlit

1. Launch the app with `python -m streamlit run app.py` and select **User → Chat**, account `2453076000`.
2. Enter the same messages through the edit in step 4. Confirm with **Submit request** or by typing `Yes, please.`. Use **Edit details** to replace the details or **Cancel request** to discard the draft.
3. Open **My Service → Service Requests** and check the reference, amount, and **Open** status.
4. Open **Developer → Demo & Evidence → Scenario runner**. Choose **Bill correction and missing usage** and click **Run scenario**. The check uses a fresh database and displays the conversation, verification results, and downloadable audit files.

## Team implementation workflow

Use the existing modules and fixed scenarios rather than starting a second application structure.

### 1. Verify the baseline

```bash
python -m unittest discover -s tests -p 'test*.py'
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

## Test plan and audit metrics

```powershell
$env:SERVICEMATE_MODEL = 'qwen2.5:3b'
python -m experiments.run_test_plan --interpreter scripted
python -m experiments.run_test_plan --interpreter ollama --ids B01,O01,M01,X01
python -m experiments.log_metrics runtime/chat.jsonl --out runtime/chat-metrics.json
```

The test-plan runner creates an isolated database for each case and writes `results.jsonl`, per-case audit files, and JSON and Markdown summaries under `runtime/test-plan/`. Use `--ids` or `--category` to select cases and `--repeat` to rerun them. Scripted results exercise the application with controlled plans. Only the Ollama mode measures live model behavior. The runner records requested retry delays and advances circuit timestamps without waiting, so measured turn latency excludes the configured retry waits. See [the audit schema](docs/log_schema.md) for field definitions and metric recipes.

## V34 runtime and bill review

Interactive chat and Streamlit start with a 20% backend failure simulation and seed 34. Pass `--failure-rate 0` in the CLI or turn off the V34 simulation in the UI for deterministic demos. The simulation setting appears at session start. Use a fresh demo database for a clean circuit state.

Use an exact `yes` or `no` to confirm or discard a bill review. The v5 prompt recognizes structured disputes and review lookups. See [V34 reliability](docs/v34_reliability.md) and [the Bill Review comparison](docs/own_improvement.md).
