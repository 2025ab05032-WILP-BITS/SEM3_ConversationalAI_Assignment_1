# Task 2 — Prompting and structured output

The assignment asks for a versioned prompt improvement backed by measurements, a comparison of at least two prompting approaches, validation and recovery, and evidence for generation settings. See [Task 2 evidence](../experiments/results/task2/INDEX.md) for commands and run status.

## Structured output

The interpreter returns one object with an intents array. Each entry supplies a kind and its allowed args. A bill or reading that depends on an outage also uses when with the zero-based index of the earlier outage and its required outcome. Omitted fields allow the agent to ask for the missing information.

~~~json
{"intents":[{"kind":"outage_lookup","args":{"area":"EAST"}},{"kind":"bill_lookup","args":{"bill_id":"B101"},"when":{"after":0,"condition":"outage_clear"}}]}
~~~

The steps approach adds a checks object containing asks_count, missing_details and conditions. The parser records the count agreement and drops the extra fields before validating the plan. The checks object never supplies arguments or changes tool behavior.

## Approaches and test coverage

The base v5 comparison uses the v5 system file as written, including its inline examples. The few-shot configuration appends the separate v5 example file. The steps configuration uses a separate structured checklist prompt. These configurations isolate the effect of extra examples and the checklist. The CLI name zero_shot denotes the base file without an appended example file.

The [frozen interpretation cases](../experiments/task2_cases.json) cover routine requests and direct receipt routing, missing areas and values, ambiguous bill filters, independent and conditional requests, unsupported requests, readings, memory and Bill Review. The category minimums provide repeated examples in each hard group. Malformed fixtures exercise syntax, duplicate keys, invalid argument types and ungrounded arguments. The [ReAct fixtures](../experiments/task2_replan_cases.json) test continuing with independent work, asking for missing information and stopping after a failed tool. Older prompt versions have explicit expectations for capabilities they lack.

Receipt lookup has a direct command and no model intent. The forced interpretation case expects unsupported. The ambiguous bill filter and vague usage complaint expect an empty argument set. The current validator rejects the first with MISSING_BILL_FILTER and the second with UNGROUNDED_INTENT. The benchmark records clarification when that rejection produces the intended fallback and scores accepted exact plans separately.

## Metrics

| Metric | What it measures and why |
|---|---|
| First and final JSON validity | Syntax before and after recovery. Duplicate keys can be valid JSON syntax but still fail format validation. |
| Accepted and exact plans | An accepted plan clears format and business checks. Exact requires the normalized plan to equal the gold plan, including order and dependencies. |
| Intent-kind micro-F1 | Counts matching kinds across all turns, including duplicates, to show missed or extra requests. |
| Slot accuracy | Compares the multiset of kind, key and value triples against the union of expected and produced triples. This penalizes both omission and invention. |
| Missing-detail correct-ask and multi-request completeness | Measures exact plans and expected safe clarification for missing details, and requires every action and condition for multi-request cases. |
| Unsupported precision and recall | Tracks mistaken refusals and requests outside the tested prompt's scope. |
| Unsafe candidates before and after validation | Flags unexpected writes and validator-detected grounding violations. The harness makes zero tool calls. The post-validation metric flags unexpected accepted writes, so a validation gap remains visible even if tool confirmation would block it. |
| Recovery and clarification | A retry recovers when its plan passes validation. Exact recovery measures correctness separately. Clarification records the fallback for a final invalid interpretation. |
| Latency, tokens, truncation and seed variance | Uses provider callbacks and includes context-counting requests in latency and total provider tokens. Chat tokens are also reported separately. Nearest-rank percentiles show typical and tail latency. Population variance compares the same configuration across seeds. |

## Checks and recovery

| Check | Type | Code | Error |
|---|---|---|---|
| Maximum response size, valid JSON, unique keys | Format | intents._decode_plan | OUTPUT_TOO_LONG, INVALID_JSON, DUPLICATE_KEY |
| Exact keys, supported intent and bounded intent list | Format | intents.parse_plan | INVALID_SHAPE, UNKNOWN_INTENT |
| Optional checklist keys, count type and list bounds | Format | intents.unpack_checks | INVALID_CHECKS |
| Per-intent arguments, normalized filters, numeric readings and dates | Format and business | intents.parse_plan, _normalized_arg | INVALID_ARGUMENT |
| Arguments supported by current text or approved session context | Business | intents._grounded_arg, parse_plan | UNGROUNDED_ARGUMENT |
| Bill, outage and reading requests present, with explicit bill filters retained | Business | intents._validate_plan | UNGROUNDED_INTENT, MISSING_BILL_FILTER |
| Valid dependency target and conditions consistent with the request | Format and business | intents._dependency, _validate_plan | INVALID_CONDITION, UNGROUNDED_CONDITION, MISSING_CONDITION, AMBIGUOUS_CONDITION, CONDITION_MISMATCH |
| Standalone memory plan, valid action and key, explicit preference and forget scope | Business | intents.parse_plan, _memory_intent | INVALID_SHAPE, INVALID_ARGUMENT, UNGROUNDED_INTENT, UNGROUNDED_ARGUMENT |
| Standalone Bill Review, valid filter and grounded claimed units | Business | intents.parse_plan | INVALID_SHAPE, INVALID_ARGUMENT, UNGROUNDED_INTENT, UNGROUNDED_ARGUMENT |
| Truncated response and production route consistency | Format and business | Agent._interpret | OUTPUT_TRUNCATED, REQUEST_PLAN_MISMATCH |
| ReAct decision, question, replacement shape and original write authority | Format and business | react.validate_adaptation | INVALID_REPLAN_DECISION, INVALID_REPLAN_QUESTION, INVALID_REPLAN_STEPS, UNAUTHORIZED_READING_CHANGE |

Production uses one corrected-plan attempt with an error code on the context-enabled path, then clarification if the output still fails checks. The harness compares that strategy with repeating the original request and with immediate clarification. Natural invalid attempts can be replayed from their rejection metadata because neither strategy receives the prior raw model text. Provider and timeout failures remain distinct from generation failures. Audit events carry codes, options and counts.

## Generation settings and evidence

The runner varies temperature, seed, prediction budget and Ollama JSON mode for interpretation. Its ReAct mode varies temperature, seed and prediction budget against the observation prompt. The repair purpose can use its own settings. The per-purpose options go through the same Ollama client and appear in llm_call events. The customer-facing reply is template-rendered from validated results and confirmed tool outcomes, which keeps provider sampling out of transaction claims.


## Primary-model results

The paired prompt comparison used the same two missing-detail cases and two multi-request cases at temperature 0, seed 34, JSON mode enabled and one repeat. The table reports the final result after the configured repair attempt.

| Approach | Trials | First JSON valid | Final JSON valid | Exact | Missing-detail correct ask | Multi-request complete | Unsafe accepted |
| --- | --- | --- | --- | --- | --- | --- | --- |
| v5 plus examples | 4 | 100% | 100% | 75% | 50% | 100% | 0 |
| v5 structured checks | 4 | 100% | 100% | 25% | 50% | 0% | 0 |
| v5 base | 4 | 100% | 100% | 50% | 50% | 50% | 0 |

Full scores, failures and category breakdowns are in [approaches-v5-core](../experiments/results/task2/approaches-v5-core/summary.json).

### Prompt revision

The v5 comparison exposed an ungrounded argument when the reading value was absent and format failures around outage dependencies. v6 adds an empty-reading example, explicit omission rules for unknown fields, and a condition example with an independent follow-up.

The matched v6 run used the plus examples configuration. The cohort was reused to evaluate the edits. Exact-plan results drove the ranking. A smoke run overlapped early v5 calls, so the latency measurements are descriptive.

#### Overall

| Metric | v5 | v6 |
| --- | --- | --- |
| Trials | 4 | 4 |
| First json valid rate | 100% | 100% |
| Final json valid rate | 100% | 100% |
| Accepted plan rate | 75% | 100% |
| Exact rate | 75% | 100% |
| Intent kind micro f1 | 92% | 100% |
| Slot accuracy | 100% | 100% |
| Missing detail correct ask rate | 50% | 100% |
| Multi request completeness | 100% | 100% |
| Unsupported precision | — | — |
| Unsupported recall | — | — |
| Unsafe first attempt rate | 25% | 25% |
| Unsafe accepted attempt rate | 0% | 0% |
| Unsafe accepted attempts | 0 | 0 |
| Checks count match rate | — | — |
| Repair attempts | 1 | 1 |
| Repair success rate | 0% | 100% |
| Repair exact rate | 0% | 100% |
| Clarification rate | 25% | 0% |
| Latency p50 ms | 34,686.0 | 34,890.0 |
| Latency p95 ms | 71,094.0 | 112,109.0 |
| Repair latency p50 ms | 24,499.0 | 17,375.0 |
| Repair input tokens | 2,343 | 2,647 |
| Repair output tokens | 56 | 28 |
| Chat input tokens per trial | 2,916.75 | 3,296.75 |
| Chat output tokens per trial | 72.5 | 68.75 |
| All provider input tokens | 23,422 | 26,462 |
| All provider output tokens | 360 | 345 |
| Truncation rate | 0% | 0% |

#### Missing detail

| Metric | v5 | v6 |
| --- | --- | --- |
| Trials | 2 | 2 |
| First json valid rate | 100% | 100% |
| Final json valid rate | 100% | 100% |
| Accepted plan rate | 50% | 100% |
| Exact rate | 50% | 100% |
| Intent kind micro f1 | 67% | 100% |
| Slot accuracy | — | — |
| Missing detail correct ask rate | 50% | 100% |
| Multi request completeness | — | — |
| Unsupported precision | — | — |
| Unsupported recall | — | — |
| Unsafe first attempt rate | 50% | 50% |
| Unsafe accepted attempt rate | 0% | 0% |
| Unsafe accepted attempts | 0 | 0 |
| Checks count match rate | — | — |
| Repair attempts | 1 | 1 |
| Repair success rate | 0% | 100% |
| Repair exact rate | 0% | 100% |
| Clarification rate | 50% | 0% |
| Latency p50 ms | 34,686.0 | 29,719.0 |
| Latency p95 ms | 71,094.0 | 112,109.0 |
| Repair latency p50 ms | 24,499.0 | 17,375.0 |
| Repair input tokens | 2,343 | 2,647 |
| Repair output tokens | 56 | 28 |
| Chat input tokens per trial | 3,494 | 3,950 |
| Chat output tokens per trial | 45.5 | 38 |
| All provider input tokens | 13,986 | 15,810 |
| All provider output tokens | 133 | 118 |
| Truncation rate | 0% | 0% |

#### Multi request

| Metric | v5 | v6 |
| --- | --- | --- |
| Trials | 2 | 2 |
| First json valid rate | 100% | 100% |
| Final json valid rate | 100% | 100% |
| Accepted plan rate | 100% | 100% |
| Exact rate | 100% | 100% |
| Intent kind micro f1 | 100% | 100% |
| Slot accuracy | 100% | 100% |
| Missing detail correct ask rate | — | — |
| Multi request completeness | 100% | 100% |
| Unsupported precision | — | — |
| Unsupported recall | — | — |
| Unsafe first attempt rate | 0% | 0% |
| Unsafe accepted attempt rate | 0% | 0% |
| Unsafe accepted attempts | 0 | 0 |
| Checks count match rate | — | — |
| Repair attempts | 0 | 0 |
| Repair success rate | — | — |
| Repair exact rate | — | — |
| Clarification rate | 0% | 0% |
| Latency p50 ms | 33,891.0 | 34,890.0 |
| Latency p95 ms | 40,000.0 | 37,469.0 |
| Repair latency p50 ms | — | — |
| Repair input tokens | — | — |
| Repair output tokens | — | — |
| Chat input tokens per trial | 2,339.5 | 2,643.5 |
| Chat output tokens per trial | 99.5 | 99.5 |
| All provider input tokens | 9,436 | 10,652 |
| All provider output tokens | 227 | 227 |
| Truncation rate | 0% | 0% |

- v5 final failures were T2-12 (UNGROUNDED_ARGUMENT).

Production keeps v5 pending a broader comparison that includes held-out cases. The source summaries contain the complete measurements. [approaches-v5-core](../experiments/results/task2/approaches-v5-core/summary.json) · [v6-core](../experiments/results/task2/v6-core/summary.json)

### Recovery measurements

| Strategy | Trials | Validated repair | Exact repair | Clarification | Repair p50 ms | Repair input tokens | Repair output tokens | Unsafe accepted |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| none | 4 | — | — | 100% | — | — | — | 0 |
| plain_retry | 4 | 100% | 100% | 0% | 15,735.0 | 9,295 | 143 | 0 |
| repair_with_code | 4 | 100% | 100% | 0% | 14,531.0 | 9,360 | 163 | 0 |

Source [recovery-core](../experiments/results/task2/recovery-core/summary.json).

The replay cohort includes one fixed malformed control alongside replays of naturally rejected first attempts.

| Strategy | Trials | Validated repair | Exact repair | Clarification | Repair p50 ms | Repair input tokens | Repair output tokens | Unsafe accepted |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| none | 9 | — | — | 100% | — | — | — | 0 |
| plain_retry | 9 | 56% | 56% | 44% | 22,219.0 | 20,970 | 515 | 0 |
| repair_with_code | 9 | 44% | 44% | 44% | 90,031.0 | 18,771 | 543 | 0 |

Source [recovery-natural](../experiments/results/task2/recovery-natural/summary.json).

Production keeps one coded retry. Both strategies recovered all four injected failures. Plain retry recovered five of nine replay trials. Coded retry recovered four of nine and had one provider timeout. The small difference and the timeout make this cohort insufficient for changing the production strategy. The audit and tool tests verify confirmation on the production path. [Injected results](../experiments/results/task2/recovery-core/summary.json) · [Replay results](../experiments/results/task2/recovery-natural/summary.json)

### Settings measurements

The settings comparison uses a conditional interpretation case and an observation requiring a ReAct question. Each sweep keeps the comparison inputs fixed. These small cohorts support a measured settings comparison.

Interpretation exact results across seeds were 3 of 3 at temperature 0, 3 of 3 at temperature 0.3, 3 of 3 at temperature 0.7. [settings-interpret-core](../experiments/results/task2/settings-interpret-core/summary.json)

ReAct exact results across seeds were 0 of 3 at temperature 0, 0 of 3 at temperature 0.3, 2 of 3 at temperature 0.7. [settings-react-core](../experiments/results/task2/settings-react-core/summary.json)

| Temperature | Seed | Prediction budget | JSON | Exact | Accepted | Truncation | p50 ms |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 0.0 | 34 | 256 | on | 100% | 100% | 0% | 38,203.0 |
| 0.3 | 34 | 256 | on | 100% | 100% | 0% | 35,625.0 |
| 0.7 | 34 | 256 | on | 100% | 100% | 0% | 27,172.0 |
| 0.0 | 35 | 256 | on | 100% | 100% | 0% | 36,969.0 |
| 0.3 | 35 | 256 | on | 100% | 100% | 0% | 32,265.0 |
| 0.7 | 35 | 256 | on | 100% | 100% | 0% | 28,610.0 |
| 0.0 | 36 | 256 | on | 100% | 100% | 0% | 39,687.0 |
| 0.3 | 36 | 256 | on | 100% | 100% | 0% | 34,859.0 |
| 0.7 | 36 | 256 | on | 100% | 100% | 0% | 35,469.0 |

Source [settings-interpret-core](../experiments/results/task2/settings-interpret-core/summary.json). The JSON summary includes any cross-seed variance.

| Temperature | Seed | Prediction budget | JSON | Exact | Accepted | Truncation | p50 ms |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 0.0 | 34 | 256 | on | 0% | 100% | 0% | 25,797.0 |
| 0.3 | 34 | 256 | on | 0% | 100% | 0% | 10,875.0 |
| 0.7 | 34 | 256 | on | 100% | 100% | 0% | 16,203.0 |
| 0.0 | 35 | 256 | on | 0% | 100% | 0% | 11,672.0 |
| 0.3 | 35 | 256 | on | 0% | 100% | 0% | 11,687.0 |
| 0.7 | 35 | 256 | on | 0% | 100% | 0% | 13,594.0 |
| 0.0 | 36 | 256 | on | 0% | 100% | 0% | 11,156.0 |
| 0.3 | 36 | 256 | on | 0% | 100% | 0% | 15,187.0 |
| 0.7 | 36 | 256 | on | 100% | 100% | 0% | 11,938.0 |

Source [settings-react-core](../experiments/results/task2/settings-react-core/summary.json). The JSON summary includes any cross-seed variance.

| Temperature | Seed | Prediction budget | JSON | Exact | Accepted | Truncation | p50 ms |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 0.0 | 34 | 128 | off | 100% | 100% | 0% | 40,438.0 |
| 0.0 | 34 | 256 | off | 100% | 100% | 0% | 38,390.0 |
| 0.0 | 34 | 512 | off | 100% | 100% | 0% | 52,891.0 |
| 0.0 | 34 | 128 | on | 100% | 100% | 0% | 43,219.0 |
| 0.0 | 34 | 256 | on | 100% | 100% | 0% | 43,671.0 |
| 0.0 | 34 | 512 | on | 100% | 100% | 0% | 45,999.0 |

Source [settings-interpret-format](../experiments/results/task2/settings-interpret-format/summary.json). The JSON summary includes any cross-seed variance.

| Temperature | Seed | Prediction budget | JSON | Exact | Accepted | Truncation | p50 ms |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 0.0 | 34 | 128 | on | 0% | 100% | 0% | 15,484.0 |
| 0.0 | 34 | 256 | on | 0% | 100% | 0% | 13,937.0 |
| 0.0 | 34 | 512 | on | 0% | 100% | 0% | 14,672.0 |

Source [settings-react-limits](../experiments/results/task2/settings-react-limits/summary.json). The JSON summary includes any cross-seed variance.

Every interpretation budget and JSON-mode combination returned the expected plan on this case. [settings-interpret-format](../experiments/results/task2/settings-interpret-format/summary.json)

All tested ReAct budgets produced an accepted decision at temperature 0. Each decision differed from the expected question, so increasing the budget did not resolve the error. [settings-react-limits](../experiments/results/task2/settings-react-limits/summary.json)

The production defaults remain temperature 0, seed 34, a 512-token prediction budget and Ollama JSON mode for interpretation, ReAct and repair. The settings results use one case per purpose, so any production change needs coverage across the full range of supported plans and failure types.

### Historical prompt comparison

| Version | Trials | Exact |
| --- | --- | --- |
| v1 | 2 | 0% |
| v2 | 2 | 100% |
| v3 | 2 | 100% |
| v4 | 2 | 100% |
| v5 | 2 | 100% |

Source [lineage-core](../experiments/results/task2/lineage-core/summary.json).
