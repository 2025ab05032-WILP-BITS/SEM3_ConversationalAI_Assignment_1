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

## Initialize the fixture database

```bash
python3 -m service_mate init --db runtime/fixture.sqlite
```

Re-running initialization preserves existing database changes.

Fresh reset:

```bash
rm -f runtime/fixture.sqlite
python3 -m service_mate init --db runtime/fixture.sqlite
```

## Bill commands

Latest bill:

```bash
python3 -m service_mate bill --db runtime/fixture.sqlite --customer C001 --date 2026-11-20 --json
```

Specific period:

```bash
python3 -m service_mate bill --db runtime/fixture.sqlite --customer C001 --period 2026-10 --date 2026-11-20 --json
```

Specific bill ID:

```bash
python3 -m service_mate bill --db runtime/fixture.sqlite --customer C001 --bill-id B101 --date 2026-11-20 --json
```

Human-readable output:

```bash
python3 -m service_mate bill --db runtime/fixture.sqlite --customer C001 --date 2026-11-20
```

## Outage commands

```bash
python3 -m service_mate outage --db runtime/fixture.sqlite --area North --date 2026-11-20 --json
python3 -m service_mate outage --db runtime/fixture.sqlite --area East --date 2026-11-20 --json
python3 -m service_mate outage --db runtime/fixture.sqlite --area South --date 2026-11-20 --json
python3 -m service_mate outage --db runtime/fixture.sqlite --area Mars --date 2026-11-20 --json
```

## Import original billing workbook

```bash
python3 -m service_mate import-billing --db runtime/billing-15.sqlite --ods data/Sample_billing_data.ods --period 2026-11 --due-date 2026-11-25 --previous-reading-date 2026-10-20 --present-reading-date 2026-11-20
```

Lookup an imported account:

```bash
python3 -m service_mate bill --db runtime/billing-15.sqlite --customer 2453076000 --date 2026-11-30 --json
```

Repeated imports of the same ODS workbook and period are skipped.

## Import 45-account CSV as ODS

1. Open `data/Sample_billing_data_45.csv` in LibreOffice Calc or a spreadsheet editor.
2. Use UTF-8 and comma delimiters.
3. Leave monetary columns numeric.
4. Set these columns to text:
   - `RR No`
   - `Account ID`
   - `Sub Dvn`
   - `MR Code`
   - `GJS Reg Date`
5. Save as `data/Sample_billing_data_45.ods`.

Import:

```bash
python3 -m service_mate import-billing --db runtime/billing-45.sqlite --ods data/Sample_billing_data_45.ods --period 2026-11 --due-date 2026-11-25 --previous-reading-date 2026-10-20 --present-reading-date 2026-11-20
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
python3 -m service_mate chat --db runtime/fixture.sqlite --customer C001 --date 2026-11-20 --model qwen3:4b
```

Example input:

```text
Show my latest bill
Outage in North
Any power outage?
North
Submit reading 1235
yes
no
/cancel
/help
/exit
```

Chat options:

```bash
python3 -m service_mate chat --db runtime/fixture.sqlite --customer C001 --date 2026-11-20 --model qwen3:4b --prompt v1
python3 -m service_mate chat --db runtime/fixture.sqlite --customer C001 --date 2026-11-20 --model qwen3:4b --prompt v2 --few-shot
python3 -m service_mate chat --db runtime/fixture.sqlite --customer C001 --date 2026-11-20 --model qwen3:4b --temperature 0.0 --seed 34
python3 -m service_mate chat --db runtime/fixture.sqlite --customer C001 --date 2026-11-20 --model qwen3:4b --mode react
python3 -m service_mate chat --db runtime/fixture.sqlite --customer C001 --date 2026-11-20 --model qwen3:4b --mode baseline
python3 -m service_mate chat --db runtime/fixture.sqlite --customer C001 --date 2026-11-20
```

Terminal model selection appears when `--model` is omitted.

## JSONL chat

```bash
printf '%s\n' '{"text":"Show my latest bill"}' '{"text":"Outage in North"}' '{"text":"/exit"}' | python3 -m service_mate chat --db runtime/fixture.sqlite --customer C001 --date 2026-11-20 --model qwen3:4b --io jsonl
```

Write JSONL audit events to another location:

```bash
printf '%s\n' '{"text":"Show my latest bill"}' '{"text":"/exit"}' | python3 -m service_mate chat --db runtime/fixture.sqlite --customer C001 --date 2026-11-20 --model qwen3:4b --io jsonl --log evidence/final-run/chat.jsonl
```

## Meter-reading confirmation flow

Example:

```text
You> Submit reading 1235
ServiceMate> Submit meter reading 1235 kWh for meter M001 on 2026-11-20? Reply exactly yes or no.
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

## Audit logs

Default chat audit log:

```text
runtime/chat.jsonl
```

Custom log:

```bash
python3 -m service_mate chat --db runtime/fixture.sqlite --customer C001 --date 2026-11-20 --model qwen3:4b --log evidence/final-run/audit.jsonl
```

Raw customer text and raw model text are not recorded as personal audit fields.

## Architecture diagram

Files:

- `docs/architecture.svg`
- `docs/architecture.dot`
- `docs/architecture.md`

Regenerate SVG:

```bash
command -v dot
dot -Tsvg docs/architecture.dot -o docs/architecture.svg
```

## SQLite inspection

Use Python without the SQLite CLI:

```bash
python3 - <<'PY'
import sqlite3

connection = sqlite3.connect('runtime/fixture.sqlite')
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
sqlite3 runtime/fixture.sqlite '.tables'
sqlite3 runtime/fixture.sqlite 'SELECT * FROM customers;'
sqlite3 runtime/fixture.sqlite 'SELECT * FROM meters;'
sqlite3 runtime/fixture.sqlite 'SELECT * FROM readings;'
sqlite3 runtime/fixture.sqlite 'SELECT * FROM reading_operations;'
sqlite3 runtime/fixture.sqlite 'SELECT * FROM service_episodes;'
sqlite3 runtime/fixture.sqlite 'PRAGMA foreign_key_check;'
sqlite3 runtime/fixture.sqlite 'PRAGMA user_version;'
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
python3 -m service_mate init --db evidence/final-run/fixture.sqlite
python3 -m service_mate bill --db evidence/final-run/fixture.sqlite --customer C001 --date 2026-11-20 --json > evidence/final-run/bill.txt
python3 -m service_mate outage --db evidence/final-run/fixture.sqlite --area North --date 2026-11-20 --json > evidence/final-run/outage.txt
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
python3 -m service_mate init --db runtime/demo.sqlite
python3 -m service_mate bill --db runtime/demo.sqlite --customer C001 --date 2026-11-20 --json
python3 -m service_mate outage --db runtime/demo.sqlite --area North --date 2026-11-20 --json
python3 -m service_mate chat --db runtime/demo.sqlite --customer C001 --date 2026-11-20 --model qwen3:4b
```
