# ServiceMate V34

ServiceMate is a conversational assistant for electricity customer service. It looks up bills and outages, submits meter readings after approval, tracks bill review requests, and remembers approved customer preferences. The project includes a terminal CLI, a Streamlit demo, and an evaluation suite. The demo uses synthetic data stored in SQLite.

Use Python 3.11 or later and run the commands from the repository root. The CLI and regression tests use the Python standard library. See the [Windows PowerShell walkthrough](SERVICEMATE_WALKTHROUGH.md) or the [complete local guide](COMPLETE_GUIDE.md) for more examples.

## Quick start without Ollama

Import the November 2026 demo snapshot. The CSV supplies 45 accounts, 45 meters, 45 bills, and 90 historical readings. The service data JSON supplies the four named demo areas and two sample outages. Automated regression tests also use the legacy `data/seed.json` fixture. Use the CSV and service data JSON for manual demos.

```powershell
$db = 'runtime/billing-45.sqlite'
python -m service_mate import-billing --db $db --csv data/Sample_billing_data_45.csv --service-data data/service_areas_outages.json --period 2026-11 --due-date 2026-11-25 --previous-reading-date 2026-10-20 --present-reading-date 2026-11-20
python -m service_mate bill --db $db --customer 2453076000 --date 2026-11-20 --json
python -m service_mate outage --db $db --area North --date 2026-11-20 --json
```

Expect `BILL_FOUND` for a paid bill of INR 577.00 and `OUTAGE_ACTIVE` for planned maintenance in North. Repeating the import with the same inputs preserves existing records. To repeat a demo from scratch, choose a new database path. Adding `--reset` clears the selected database, including saved demo activity, before reloading the snapshot. A failed reload preserves the previous data.

## Offline bill review demo

In the same PowerShell session, run the command below. Use a freshly imported database to reproduce the first request reference. The CLI writes audit events to `runtime/chat.jsonl` by default.

```powershell
python -m service_mate chat --offline --db $db --customer 2453076000 --date 2026-11-21 --failure-rate 0
```

Enter these messages one at a time.

1. `Show my November bill.`
2. `You missed 42 units.`
3. `It's the amount missing.`
4. `Actually, make it 45 units.`
5. `yes`
6. `Any update on that request?`

Expect one open review for 45 kWh. The first reference in a fresh database is `BR-1042`. Type `/exit`, restart chat with the same command, and enter `Check BR-1042.` using the reference from your run.

For a general correction, enter `My November bill is wrong.`, then `The fixed charge appears twice.`, then `yes`. This opens a separate review. A filed review records the issue and its status. Any change to the bill happens separately.

## Ollama-backed chat

Install Ollama and make sure it is running. [Windows download](https://ollama.com/download/windows) · [Linux download](https://ollama.com/download/linux)

```powershell
ollama pull qwen2.5:3b
python -m service_mate chat --db $db --customer 2453076000 --date 2026-11-21 --model qwen2.5:3b --failure-rate 0
```

`qwen2.5:3b` is the default for the Streamlit app and test-plan runner. Interactive CLI chat opens a picker when both `--model` and `SERVICEMATE_MODEL` are unset. Chat defaults to the v5 prompt and ReAct execution mode. The default model context is 8,192 tokens, with 512 reserved for the reply.

| Setting | What it controls |
| --- | --- |
| `SERVICEMATE_MODEL` | Model for the CLI, Streamlit, and test-plan runner |
| `OLLAMA_BASE_URL` | Ollama endpoint for the CLI and test-plan runner. CLI chat also accepts `--ollama-url`. |
| `SERVICEMATE_UI_MODEL` | Streamlit model override |
| `SERVICEMATE_OLLAMA_URL` | Streamlit Ollama endpoint |
| `SERVICEMATE_UI_RUNTIME` | Streamlit runtime directory |

Set these variables in your shell. The project reads the process environment directly. The default Ollama endpoint is `http://127.0.0.1:11434`. See the [model and cost study](docs/task5_models_cost.md) for models used in the comparisons.

## Streamlit demo

```powershell
python -m pip install -r requirements-ui.txt
python -m streamlit run app.py
```

Open `http://127.0.0.1:8501`. On first launch, the app imports the demo snapshot into `runtime/streamlit/billing.sqlite`. Streamlit scenario runs use isolated databases under `runtime/streamlit/scenarios/`. The CLI uses whichever database you specify with `--db`.

- **User → Chat** supports bill and outage lookups, meter readings, receipts, preferences, and bill reviews. Use the sidebar **Account** picker. To run the offline bill review example with predictable results, turn off **Simulate V34 backend failures**. Confirm the bill review with **Submit request** or type `yes`, then open **My Service** to see the reference, amount, and **Open** status.
- **Developer → Chat tools** includes guided bill, outage, and meter-reading actions. Enable **Use Ollama for chat and guided requests** to exercise model interpretation and see the model-call count and available token counts.
- **Developer → Bill Review** gives you a dedicated review conversation. **Developer → My Service** shows saved requests, readings, and preferences for the active demo account.
- **Developer → Demo & Evidence → Start a demo session** lets you choose the account, date, model, and failure settings. Select **Keep current database** to revisit an account on a different date.
- **Developer → Demo & Evidence → Scenario runner** includes **Retry and save one reading**, **Reading confirmation after restart**, **Memory across three dated sessions**, and **Bill correction and missing usage**. Each run displays verification results and provides downloadable audit logs.

Pending meter readings, saved receipts, approved preferences, and filed bill reviews persist in SQLite. Preference proposals require approval in the active session. Ask “What do you remember about me?” to recall saved preferences or “What was my last service request?” to recall service history. Forgetting preferences deletes the approved preference records and retains operational service history.

Interactive chat and Streamlit start with a 20% simulated backend failure rate and seed 34. Use `--failure-rate 0` in the CLI or turn off the Streamlit simulation for a predictable demo. Use a fresh database to start with cleared circuit state. See [V34 reliability](docs/v34_reliability.md) for retry behavior, circuit breakers, and duplicate-write prevention.

## Tests and evidence

```powershell
python -m unittest discover -s tests -p 'test*.py'
python -m experiments.run_test_plan --interpreter scripted
python -m experiments.log_metrics runtime/chat.jsonl --out runtime/chat-metrics.json
```

The metrics command reads the audit log created by the CLI chat example. The test-plan runner creates an isolated database per case and writes results, per-case audit logs, and summaries under `runtime/test-plan/`. Use `--ids` or `--category` to select cases and `--repeat` to run them again. Scripted runs use predefined plans. Add an Ollama run to measure live model behavior.

```powershell
python -m experiments.run_test_plan --interpreter ollama --model qwen2.5:3b --ids B01,O01,M01,X01
```

The test-plan runner records retry delays and advances circuit timestamps in simulation. Its measured turn latency excludes waiting for configured retry delays.

- [Test plan](data/test_plan.md) and [audit schema](docs/log_schema.md)
- [Experiment commands and results](experiments/README.md) and [recorded evidence](evidence/README.md)
- [Bill Review evaluation](docs/own_improvement.md)

## Project layout

| Path | Role |
| --- | --- |
| `service_mate/` | CLI, agent and ReAct flow, SQLite operations, bill reviews, memory, reliability, and audit logging |
| `app.py`, `ui/` | Streamlit entry point and User and Developer views |
| `data/`, `prompts/` | Demo data, test-plan cases, versioned system prompts, and examples |
| `tests/`, `experiments/`, `evidence/` | Regression tests, evaluation scripts, and captured runs |

See the [architecture documentation](docs/architecture.md) for the tool and state flow.
