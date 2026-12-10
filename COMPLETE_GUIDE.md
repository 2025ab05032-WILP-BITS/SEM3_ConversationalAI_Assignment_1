# ServiceMate V34 — Complete Local Guide

This guide provides setup, commands, test flows and troubleshooting for Group 142, Variant V34. Run commands from the repository root.

## Requirements

- Python 3.11 or later
- Ollama for local chat/model experiments
- Graphviz only if regenerating the architecture SVG

The core CLI and tests use Python's standard library.

## Initial setup

```bash
cd /Users/mac/Desktop/Git-Repos/SEM3_ConversationalAI_Assignment_1
mkdir -p runtime evidence/final-run experiments
cp .env.example .env
```

Example environment values:

```text
SERVICEMATE_MODEL=qwen3:4b
OLLAMA_BASE_URL=http://127.0.0.1:11434
```

The shell does not automatically load `.env`. Export values or pass `--model` explicitly.

```bash
export SERVICEMATE_MODEL=qwen3:4b
export OLLAMA_BASE_URL=http://127.0.0.1:11434
```

## Install and start Ollama

Install Ollama from `https://ollama.com`, then run:

```bash
ollama pull qwen3:4b
ollama serve
```

Verify it:

```bash
ollama list
curl http://127.0.0.1:11434/api/tags
```

## Create the team working database

Use `data/Sample_billing_data_45.csv` for customer accounts, meters, bills, and historical readings. Use `data/service_areas_outages.json` for the named demo areas and outages. The imported accounts keep their meter-reader area codes. Outage examples use the named areas explicitly.

**Do not use, copy, or recreate `data/seed.json` for manual testing, demos, reports, or new work.** It serves the existing automated regression suite.

Run this command from the repository root with a fresh database path. No separate Python script or spreadsheet conversion is required.

```powershell
python -m service_mate import-billing --db runtime/billing-45.sqlite --csv data/Sample_billing_data_45.csv --service-data data/service_areas_outages.json --period 2026-11 --due-date 2026-11-25 --previous-reading-date 2026-10-20 --present-reading-date 2026-11-20
```

Expect `Imported 45 billing records.` The database contains 45 accounts, 45 meters, 45 bills, 90 historical readings, and two outages. The CSV covers one billing period, November 2026. The command supplies the dates for that demo snapshot. Keep using this database for the examples below.

### Reset and reload

Add `--reset` to clear the SQLite data at `--db` and reload the supplied files. This clears readings submitted during testing, service history, and other data recorded in that database since import. If the reload fails, the database keeps its previous data.

```powershell
python -m service_mate import-billing --reset --db runtime/billing-45.sqlite --csv data/Sample_billing_data_45.csv --service-data data/service_areas_outages.json --period 2026-11 --due-date 2026-11-25 --previous-reading-date 2026-10-20 --present-reading-date 2026-11-20
```

Expect `Database reloaded. Imported 45 billing records.`

## Bill commands

Latest bill:

```bash
python3 -m service_mate bill --db runtime/billing-45.sqlite --customer 2453076000 --date 2026-11-20 --json
```

Specific period:

```bash
python3 -m service_mate bill --db runtime/billing-45.sqlite --customer 2453076000 --period 2026-11 --date 2026-11-20 --json
```

Specific bill ID:

```bash
python3 -m service_mate bill --db runtime/billing-45.sqlite --customer 2453076000 --bill-id B2026112453076000 --date 2026-11-20 --json
```

Human-readable output:

```bash
python3 -m service_mate bill --db runtime/billing-45.sqlite --customer 2453076000 --date 2026-11-20
```

## Outage commands

```bash
python3 -m service_mate outage --db runtime/billing-45.sqlite --area North --date 2026-11-20 --json
python3 -m service_mate outage --db runtime/billing-45.sqlite --area East --date 2026-11-20 --json
python3 -m service_mate outage --db runtime/billing-45.sqlite --area South --date 2026-11-20 --json
python3 -m service_mate outage --db runtime/billing-45.sqlite --area Mars --date 2026-11-20 --json
```

## Run tests

All tests:

```bash
python3 -m unittest discover -s tests -p 'test*.py'
```

Verbose:

```bash
python3 -m unittest discover -s tests -p 'test*.py' -v
```

Individual suites:

```bash
python3 -m unittest discover -s tests -p 'test_phase1.py'
python3 -m unittest discover -s tests -p 'test_phase2.py'
python3 -m unittest discover -s tests -p 'test_billing_import.py'
```

Capture a test log:

```bash
python3 -m unittest discover -s tests -p 'test*.py' -v > evidence/final-run/test-run.txt 2>&1
```

## Interactive chat

```bash
python3 -m service_mate chat --db runtime/billing-45.sqlite --customer 2453076000 --date 2026-11-21 --model qwen3:4b
```

Example input:

```text
Show my latest bill
Outage in North
Any power outage?
North
Submit reading 5500
yes
no
/cancel
/help
/exit
```

Chat options:

```bash
python3 -m service_mate chat --db runtime/billing-45.sqlite --customer 2453076000 --date 2026-11-21 --model qwen3:4b --prompt v1
python3 -m service_mate chat --db runtime/billing-45.sqlite --customer 2453076000 --date 2026-11-21 --model qwen3:4b --prompt v2 --few-shot
python3 -m service_mate chat --db runtime/billing-45.sqlite --customer 2453076000 --date 2026-11-21 --model qwen3:4b --temperature 0.0 --seed 34
python3 -m service_mate chat --db runtime/billing-45.sqlite --customer 2453076000 --date 2026-11-21 --model qwen3:4b --mode react
python3 -m service_mate chat --db runtime/billing-45.sqlite --customer 2453076000 --date 2026-11-21 --model qwen3:4b --mode baseline
python3 -m service_mate chat --db runtime/billing-45.sqlite --customer 2453076000 --date 2026-11-20
```

Terminal model selection appears when `--model` is omitted.

Chat defaults to prompt `v3` for bill lookups, outage lookups, and meter-reading requests. Use `v1` or `v2` for the original read-only prompt experiments.

## JSONL chat

```bash
printf '%s\n' '{"text":"Show my latest bill"}' '{"text":"Outage in North"}' '{"text":"/exit"}' | python3 -m service_mate chat --db runtime/billing-45.sqlite --customer 2453076000 --date 2026-11-21 --model qwen3:4b --io jsonl
```

Write JSONL audit events to another location:

```bash
printf '%s\n' '{"text":"Show my latest bill"}' '{"text":"/exit"}' | python3 -m service_mate chat --db runtime/billing-45.sqlite --customer 2453076000 --date 2026-11-21 --model qwen3:4b --io jsonl --log evidence/final-run/chat.jsonl
```

## Meter-reading confirmation flow

Start a chat with `--date 2026-11-21`. Account `2453076000` already has a reading of 5487 kWh on November 20.

```text
You> Submit reading 5500
ServiceMate> Submit meter reading 5500 kWh for meter AEH10077 on 2026-11-21? Reply exactly yes or no.
You> yes
ServiceMate> Reading submitted. Receipt ...
```

Safety rules:

- No write occurs before exact approval.
- Only `yes` or `no` is an exact confirmation response.
- `yes, but use 1240` is not approval.
- Future dates are refused.
- Dates more than seven days old are refused.
- Lower readings are refused.
- Deltas above 1000 kWh are refused.
- Foreign meters are refused.
- Repeated operation submissions do not duplicate rows.

## Test the V34 unreliable back end

Chat can simulate failures for `get_bill`, `get_outage`, and `submit_reading`. Simulation is off by default. Pass `--failure-rate` to use a 20% probability per backend attempt, or supply a rate such as `--failure-rate 0.20`. The same `--failure-seed`, starting database state, and tool-attempt order reproduce the random sequence. A short run can show a different failure percentage.

Use `--failure-script TOOL=STEP,STEP` for exact scenarios. A script can contain `fail` or `ok`. The `submit_reading` script also accepts `commit-timeout`, which saves a valid, approved reading and simulates a lost response. Each backend attempt consumes one step. Calls blocked by an open circuit consume none. When a script ends, the tool uses the configured random rate. Use the flag once per tool.

### Automated checks

From the repo root, run these in PowerShell. The tests provide their own databases and model responses. The recovery-probe test advances a fake clock so it can verify the full cooldown sequence without waiting.

```powershell
python -m unittest discover -s tests -p 'test_task3_reliability.py' -v
python -m unittest discover -s tests -p 'test*.py'
```

In the first command, look for these cases.

| Test | Expected result |
| --- | --- |
| `test_cli_seeded_twenty_percent_mode_retries_a_bill` | Seed 1 fails the first attempt. The bill succeeds on attempt two after a 150 ms retry delay. |
| `test_failed_recovery_probe_reopens_the_circuit_and_blocks_immediately` | Three failures open the outage circuit. The next call has zero attempts. After 31 seconds the probe fails once and restarts the cooldown. The next immediate call also has zero attempts. A later successful probe closes the circuit. |
| `test_cli_reconciles_commit_then_timeout_without_resubmitting` | After confirmation, the saved receipt verifies the write. Chat returns success after one submission attempt. Exactly one reading and one service episode exist. |
| `test_timeout_before_commit_retries_the_same_operation` | The first receipt lookup finds no commit. The retry uses the same operation ID and returns one receipt. |

### Set up a manual test

Create a fresh database and log location from the 45-row CSV for each complete run. Use an Ollama model tag listed by `ollama list` in `$model`.

```powershell
$run = 'runtime/v34-' + [guid]::NewGuid().ToString('N')
New-Item -ItemType Directory -Path $run | Out-Null
$db = Join-Path $run 'billing.sqlite'
$model = 'llama3.2:3b'
python -m service_mate import-billing --db $db --csv data/Sample_billing_data_45.csv --service-data data/service_areas_outages.json --period 2026-11 --due-date 2026-11-25 --previous-reading-date 2026-10-20 --present-reading-date 2026-11-20
```

### Run a seeded retry

```powershell
$retryLog = Join-Path $run 'retry.jsonl'
@('{"text":"Show my latest bill."}', '{"text":"/exit"}') |
    python -m service_mate chat --db $db --customer 2453076000 --date 2026-11-21 --model $model --io jsonl --failure-rate --failure-seed 1 --log $retryLog
Get-Content -LiteralPath $retryLog | ForEach-Object { $_ | ConvertFrom-Json } |
    Where-Object event -eq tool_attempt | Format-Table tool, attempt, status, fault, probe
```

Expect `BILL_FOUND`. The log shows `FAILED` with `fault=fail` on attempt 1, then `SUCCESS` on attempt 2.

### Run the failed recovery probe

```powershell
$probeLog = Join-Path $run 'probe.jsonl'
python -m service_mate chat --db $db --customer 2453076000 --date 2026-11-21 --model $model --failure-script 'get_outage=fail,fail,fail,fail,ok' --log $probeLog
```

1. Enter `Outage in North.` twice. The first request fails three times. The second has zero backend attempts if it reaches the backend within 31 seconds of the circuit opening.
2. Wait at least 31 seconds from the first failure reply. Ask again. Expect exactly one failed probe. Ask again immediately and expect the circuit to block the call again.
3. Wait at least 31 seconds from the failed-probe reply. Ask again. Expect one successful probe and an active North outage. Enter `/exit`.

```powershell
Get-Content -LiteralPath $probeLog | ForEach-Object { $_ | ConvertFrom-Json } |
    Where-Object event -eq tool_end | Format-Table turn_index, code, attempts
```

The expected attempt counts are `3, 0, 1, 0, 1`. The blocked requests should show `CIRCUIT_OPEN`. The cooldown is measured when a tool call arrives, so model latency can change the timing of a manual run. Use the automated check to verify the exact timing.

### Run a commit followed by a timeout

```powershell
$timeoutLog = Join-Path $run 'commit-timeout.jsonl'
@('{"text":"Submit reading 5500."}', '{"text":"yes"}', '{"text":"/exit"}') |
    python -m service_mate chat --db $db --customer 2453076000 --date 2026-11-21 --model $model --io jsonl --failure-script 'submit_reading=commit-timeout' --log $timeoutLog
Get-Content -LiteralPath $timeoutLog | ForEach-Object { $_ | ConvertFrom-Json } |
    Where-Object { $_.tool -eq 'submit_reading' -or $_.event -eq 'reading_reconciliation' } |
    Format-Table event, attempt, status, fault, code, attempts
```

Expect a confirmation request followed by `READING_SUBMITTED` with a receipt. The audit log shows `READING_RECEIPT_FOUND`, `RECOVERED` with `fault=commit-timeout`, and `attempts=1`. To check the actual database rows, run this from the same PowerShell session.

```powershell
@'
from contextlib import closing
from pathlib import Path
import sqlite3
import sys

database = Path(sys.argv[1]).resolve().as_uri() + "?mode=ro"
with closing(sqlite3.connect(database, uri=True)) as connection:
    rows = connection.execute(
        """SELECT r.value_kwh, o.state,
                  (SELECT COUNT(*) FROM service_episodes e WHERE e.operation_id = o.operation_id)
           FROM reading_operations o JOIN readings r ON r.operation_id = o.operation_id
           WHERE o.customer_id = ? AND o.reading_date = ?""",
        ("2453076000", "2026-11-21"),
    ).fetchall()
assert rows == [(5500, "COMMITTED", 1)], rows
print(rows)
'@ | python - $db
```

## Audit logs

Default chat audit log:

```text
runtime/chat.jsonl
```

Custom log:

```bash
python3 -m service_mate chat --db runtime/billing-45.sqlite --customer 2453076000 --date 2026-11-21 --model qwen3:4b --log evidence/final-run/audit.jsonl
```

Raw customer text and raw model text are not recorded as personal audit fields.

## Architecture diagram

The current diagram renders in Mermaid in [docs/architecture.md](docs/architecture.md). The [Graphviz source](docs/architecture.dot) mirrors it.

To render an SVG locally after installing Graphviz:

~~~powershell
dot -V
dot -Tsvg docs/architecture.dot -o docs/architecture.svg
~~~

## SQLite inspection

Use Python without the SQLite CLI:

```bash
python3 - <<'PY'
import sqlite3

connection = sqlite3.connect('runtime/billing-45.sqlite')
connection.row_factory = sqlite3.Row
for table in ('areas', 'customers', 'meters', 'bills', 'outages', 'readings', 'reading_operations', 'service_episodes', 'tool_circuits'):
    try:
        print(table)
        for row in connection.execute(f'SELECT * FROM {table}'):
            print(dict(row))
    except sqlite3.Error as error:
        print(table, error)
print('foreign_key_check', connection.execute('PRAGMA foreign_key_check').fetchall())
print('user_version', connection.execute('PRAGMA user_version').fetchone()[0])
connection.close()
PY
```

With the SQLite CLI:

```bash
sqlite3 runtime/billing-45.sqlite '.tables'
sqlite3 runtime/billing-45.sqlite 'SELECT * FROM customers;'
sqlite3 runtime/billing-45.sqlite 'SELECT * FROM meters;'
sqlite3 runtime/billing-45.sqlite 'SELECT * FROM readings;'
sqlite3 runtime/billing-45.sqlite 'SELECT * FROM reading_operations;'
sqlite3 runtime/billing-45.sqlite 'SELECT * FROM service_episodes;'
sqlite3 runtime/billing-45.sqlite 'PRAGMA foreign_key_check;'
sqlite3 runtime/billing-45.sqlite 'PRAGMA user_version;'
```

## Evidence workflow

Suggested locations:

```text
evidence/final-run/
evidence/screenshots/
evidence/failures/
evidence/memory-restart/
```

Capture bill and outage evidence:

```bash
python3 -m service_mate bill --db runtime/billing-45.sqlite --customer 2453076000 --date 2026-11-20 --json > evidence/final-run/bill.txt
python3 -m service_mate outage --db runtime/billing-45.sqlite --area North --date 2026-11-20 --json > evidence/final-run/outage.txt
```

## Troubleshooting

### Ollama unreachable

```text
Could not contact Ollama. Check that it is running.
```

Run:

```bash
ollama list
curl http://127.0.0.1:11434/api/tags
ollama serve
```

### Model missing

```bash
ollama pull qwen3:4b
```

### Database locked

Stop other processes using the same database, close the previous Python connection and rerun the command. SQLite database files are not shared safely between simultaneous demo/test processes.

### Unknown area

The assistant asks for a known area from `areas` in SQLite.

### Invalid reading

Check:

- date
- previous reading
- delta
- meter ownership
- same-date conflict

### Mixed approval text

Reply exactly `yes` or `no`. No write occurs for mixed text.

## Baseline local run

```bash
python3 -m unittest discover -s tests -p 'test*.py'
python -m service_mate import-billing --db runtime/billing-45.sqlite --csv data/Sample_billing_data_45.csv --service-data data/service_areas_outages.json --period 2026-11 --due-date 2026-11-25 --previous-reading-date 2026-10-20 --present-reading-date 2026-11-20
python3 -m service_mate bill --db runtime/billing-45.sqlite --customer 2453076000 --date 2026-11-20 --json
python3 -m service_mate outage --db runtime/billing-45.sqlite --area North --date 2026-11-20 --json
python3 -m service_mate chat --db runtime/billing-45.sqlite --customer 2453076000 --date 2026-11-21 --model qwen3:4b
```
