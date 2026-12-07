# Evidence and Logs

This directory is for final-run evidence that supports the report and demo.

## Capture checklist

- Fixed test-plan execution summary
- Unedited JSONL audit logs
- SQLite database snapshots or queries showing final state
- Screenshots or console transcripts for:
  - confirmation before a database change;
  - recovery from backend failure;
  - memory surviving a process restart.
- Prompt and model experiment logs
- ReAct versus baseline comparison output
- Billing import evidence
- Known-failure and lesson-learned evidence

## Privacy rules

Do not copy personal preferences or customer text into personal audit fields. Logs must not contain raw model content or customer utterances unless they are synthetic and explicitly included by the test plan.

Use only `C001`, `C002`, `C003`, fictional meter IDs and fictional account IDs in evidence.

## Suggested structure

```text
evidence/
  final-run/
    audit.jsonl
    test-summary.txt
    database-state.txt
  screenshots/
  failures/
  memory-restart/
```
