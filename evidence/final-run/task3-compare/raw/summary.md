# Task 3 ReAct comparison

Interpreter **scripted**.

Scripted results use controlled plans and do not measure LLM accuracy.

| Mode | Evaluated | Task successes | Correct step slots | Unnecessary calls | Repeated or blocked | False success claims | LLM calls/turn | Input/output tokens per turn | Turn p50/p95 ms |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| react | 36 | 36 | 96/96 | 0 | 3 | 0 | 0.00 | 0.00/0.00 | 47.0/79.0 |
| plan | 36 | 36 | 96/96 | 0 | 3 | 0 | 0.00 | 0.00/0.00 | 47.0/78.0 |
| baseline | 36 | 24 | 84/96 | 12 | 3 | 0 | 0.00 | 0.00/0.00 | 47.0/109.0 |

## Evidence

- [react results](react/results.jsonl) and [react summary](react/summary.md).
- [plan results](plan/results.jsonl) and [plan summary](plan/summary.md).
- [baseline results](baseline/results.jsonl) and [baseline summary](baseline/summary.md).
- ReAct met the expected outcomes and database state while the baseline differed. See M03 repeat 1 in react/results.jsonl and baseline/results.jsonl.
