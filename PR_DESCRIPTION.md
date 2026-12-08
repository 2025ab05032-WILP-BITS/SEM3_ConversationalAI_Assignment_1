# PR: Complete Task 3 reliability and meter-reading foundation

## Summary

This pull request adds and updates the ServiceMate V34 implementation and documentation for:

- Task 1 architecture documentation
- Task 3 reading tools and confirmation flow
- Persisted retry and circuit state
- Restart recovery for pending/approved reading operations
- Owned reading receipt lookup
- Duplicate-safe SQLite operations
- Writable chat-session support
- Updated architecture diagrams
- Separate local setup and command documentation

The existing bill lookup, outage lookup, billing import and ReAct behavior remain intact.

## Reliability changes

Added `service_mate/reliability.py` with:

- 150 ms retry delay.
- Maximum of three physical attempts per tool sequence.
- Three consecutive failures opening the persisted circuit.
- Immediate zero-attempt blocking while the circuit remains open.
- 31-second recovery interval.
- Single-attempt probing after circuit expiry.
- Successful probe closes the circuit.
- Failed probe reopens the circuit.
- Reset on successful tool execution.

The controller stores circuit state in `tool_circuits` so process restarts preserve open-circuit state.

## Restart and receipt changes

- Confirmed approval is written to SQLite before submission retries.
- Agent initialization reloads the newest pending or approved reading operation for the customer.
- Committed operations are reconciled through `submit_reading` and can return the existing receipt.
- Added `get_reading_receipt` with exact customer ownership checks.
- Receipt IDs are validated and looked up without account-code normalization.

## Meter-reading changes

### Structured intent support

Added `reading_submit` support in `service_mate/intents.py` with grounding and validation for:

- `reading_kwh`
- `reading_date`
- `meter_id`

### Tool implementation

Added meter-reading operations in `service_mate/tools.py`:

- `prepare_reading`
- `submit_reading`
- `get_reading_receipt`
- `cancel_reading`
- `PendingReading`
- `ReadingReceipt`

### Confirmation flow

The Agent now:

- Creates a pending operation instead of writing immediately.
- Persists exact approval before submission retries.
- Requires exact `yes` or `no` approval.
- Rejects mixed approval messages such as `yes, but use 1240`.
- Cancels pending readings after `no` or `/cancel`.
- Returns a receipt after successful submission.
- Clarifies a missing kWh value in a follow-up turn.

### Safety checks

Before preparation:

- The reading meter must belong to the current customer.
- The kWh value must be an integer between 0 and 999999.
- The reading date cannot be in the future.
- The reading date cannot be more than seven days old.
- The reading cannot be lower than the previous reading.
- The reading cannot increase by more than 1000 kWh.
- Existing operations or readings cannot conflict with the same meter/date.

### Duplicate protection

The submission flow uses an operation ID and a database transaction to:

- Write the reading once.
- Mark the operation as `COMMITTED`.
- Create one meter-reading service episode.
- Reconcile an existing committed operation instead of duplicating the row.

## Outcome types

Added meter-reading outcomes to `service_mate/contracts.py`:

- `READING_CONFIRMATION_REQUIRED`
- `READING_SUBMITTED`
- `READING_CANCELED`
- `READING_INVALID`
- `READING_SCOPE_REFUSED`
- `READING_CONFLICT`
- `READING_RECEIPT_FOUND`
- `READING_RECEIPT_NOT_FOUND`

## SQLite changes

Runtime tables used by Task 3:

- `reading_operations`
- `service_episodes`
- `tool_circuits`

`reading_operations` stores pending, approved, committed and canceled operations.

`service_episodes` stores successful meter-reading episodes.

`tool_circuits` stores persisted open/closed circuit state, failure streak and open timestamp.

## Chat changes

Updated `service_mate/chat.py` to open chat sessions through the writable database context, allowing confirmed reading operations to persist while bill and outage lookups remain read-only tools.

## Test changes

Updated `tests/test_phase2.py` for confirmed reading behavior.

Added `tests/test_task3_reliability.py` with focused coverage for:

- Pending operation recovery through a newly opened database connection.
- Owner-only receipt lookup.
- Circuit opening after a three-attempt failure sequence.
- Immediate blocking while the circuit is open.
- Successful retry resetting the circuit.
- Circuit probe success after 31 seconds.

## Documentation and evidence scaffolding

Added or updated:

- `COMPLETE_GUIDE.md`
- `PR_DESCRIPTION.md`
- `.env.example`
- `experiments/README.md`
- `evidence/README.md`
- `docs/architecture.md`
- `docs/architecture.dot`
- `docs/architecture.svg`

The existing `README.md` was not replaced.

## Validation

Focused Task 3 tests:

```bash
python3 -m unittest discover -s tests -p 'test_task3_reliability.py' -v
```

Result:

```text
Ran 5 tests
OK
```

Full test suite:

```bash
python3 -m unittest discover -s tests -p 'test*.py'
```

Result:

```text
Ran 39 tests
OK
```

Also validated locally:

- Fixture database initialization.
- C001 latest-bill lookup.
- North-outage lookup.
- Structured JSON output.
- Architecture SVG generation.

## Remaining assignment work

Task 3 now has reliability, restart and receipt foundations, but full assignment evidence may still require:

- Controlled failure injection through the chat and Agent test harness.
- Complete R/M/F/S/I scenario coverage.
- Commit-then-timeout integration tests at the Agent boundary.
- Full independent/dependent outage-bill circuit scenarios.
- ReAct versus baseline metrics.
- Restart tests using separate Agent/process instances.
- Prompt, memory, model, cost and report work in later tasks.
