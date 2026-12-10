# Task 1 lifecycle evidence

The live scenarios use a fresh imported 45-account fixture for each session and a fixed simulated service date. Ollama serves Qwen2.5:3b with the CLI v5 defaults. Random faults are set to zero. The adaptation scenario injects three failures in the outage tool.

| Scenario | Physical LLM calls | Input tokens | Output tokens | Total wall ms | Source |
|---|---:|---:|---:|---:|---|
| [Latest bill](simple-lookup.md) | 15 | 2,546 | 29 | 40,297 | [Audit](simple-lookup.audit.jsonl) |
| [Outage-dependent bill lookup](conditional-plan.md) | 15 | 2,594 | 55 | 11,500 | [Audit](conditional-plan.audit.jsonl) |
| [Reading proposal and confirmation](confirmed-reading.md) | 0 | 0 | 0 | 78 | [Audit](confirmed-reading.audit.jsonl) |
| [Failed outage check with live guided re-planning](failure-adaptation.md) | 2 | 3,533 | 204 | 83,969 | [Audit](failure-adaptation.audit.jsonl) |

Wall time sums the measured reply latencies. The tables count each physical model call once, including token-count requests. Tool actions and template replies use zero model tokens. A dash on a timeline row means the event does not carry that metric. The adjacent audit files retain their original bytes.

The audit records safe event fields. The CLI transcript supplies the actual synthetic requests and replies. The adaptation trace uses the existing guided-plan interface to enter the turn engine, then records actual tool failures and live Ollama re-plans. The outage circuit opened. The audit then shows the repeated action being blocked and the later South lookup succeeding through a cooldown probe. The original free-text runs reached the safe error or clarification response before a tool ran.

Free-text attempt evidence [Provider error](free-text/initial-provider-error.audit.jsonl) · [Initial validation failure](free-text/failure-adaptation.md) · [Retry validation 1](free-text/retry-validation-1.audit.jsonl) · [Retry validation 2](free-text/retry-validation-2.audit.jsonl)

Reproduce into a fresh runtime directory from the repository root.

~~~powershell
python -m experiments.run_lifecycle_trace --run-id replay-v34 --out-dir runtime/task1-replay
~~~
