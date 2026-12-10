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

The primary model qwen2.5:3b was unavailable during preparation. The approach comparison, prompt improvement and generation-setting choices are pending a real run. The archived results do not support changing the current production defaults.
