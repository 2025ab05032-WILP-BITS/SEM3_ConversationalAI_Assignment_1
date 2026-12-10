# ServiceMate audit log schema

Each JSONL event has `schema_version`, `event_id` (session ID plus event sequence), `ts_utc` (UTC timestamp), `session_id` (opaque identifier), `event` (type), and `turn_index` (one-based index, or null for session-level events). IDs used to join events are scoped to the audit file and session. Audit records carry codes, settings and counts. Customer text, model text, customer names, raw customer IDs and preference values are excluded.

| Event | Fields in addition to the common fields |
| --- | --- |
| `session_started` | `customer_ref` is the first 12 hex digits of SHA-256 over `servicemate:` plus the normalized customer ID. `session_date` is the simulated YYYY-MM-DD date. Depending on the entry point, configuration fields are `source`, `interpreter`, `mode`, `model`, `prompt` (version), `prompt_sha256`, `few_shot`, `temperature`, `seed`, `failure_rate`, `failure_seed`, and `failure_scripts`. |
| `failure_policy_changed` | `failure_rate` and `failure_seed` identify a change to the UI's fault simulation policy. |
| `session_ended` | Ends a process or interactive session. The common turn index identifies the last turn. |
| `turn_start` | Marks the start of an agent turn. `source` is optional. |
| `model_start` | `call_id` pairs with `model_end`. `attempt` counts interpretation attempts, `input_chars` is the input length, and optional `purpose` identifies conversation routing. |
| `model_end` | `call_id`, `status` (validation or provider code), `input_tokens`, `output_tokens`, and `latency_ms` for the interpretation attempt. Provider timing fields in nanoseconds are `total_duration_ns`, `load_duration_ns`, `prompt_eval_duration_ns`, and `eval_duration_ns`. Optional `prompt_parts` contains component token counts and `trimmed_parts` lists eviction counts and original turn or tool-output indices. |
| `llm_call` | `call_id` identifies one physical generation HTTP request. `parent_call_id` links to the model attempt. `purpose` is `interpret` (including routing), `repair`, `token_count`, or `react_replan`. `model`, `prompt_version`, and `prompt_sha256` identify the model and rules. `temperature`, `seed`, `num_ctx`, and `num_predict` reflect options sent to the provider. The format_json field records whether chat used Ollama JSON mode. `input_tokens` and `output_tokens` are provider counts. Provider durations use the same nanosecond fields as `model_end`. `latency_ms` is elapsed wall time, `status` is `ok` or a provider error code, and `done_reason` is a recognized provider reason. Unreported metrics and unspecified options are null. |
| `decision` | `code` describes a routing or action decision. Optional `action_index` identifies the plan step and `intents` lists intent kinds. `grounding` names text, history or preference sources. `MEMORY_SCRUBBED` carries the affected row count. |
| `tool_start` | `tool` and `call_id` identify a logical invocation. Legacy review events may omit the ID. |
| `tool_attempt` | `tool`, `call_id`, `attempt` (one-based within the invocation), `status` (`SUCCESS`, `FAILED`, `RECOVERED`, or `RECONCILIATION_FAILED`), `probe` (circuit probe), `fault` (simulated fault, if any), and `error` (exception type, if any). |
| `tool_end` | `tool`, `call_id`, `code` (business or service result), `attempts`, `latency_ms`, and `model_tokens` (zero). `repeated_action` marks a retry of a previously failed logical action within the turn. Direct calls include `status`; legacy review events may provide only `tool` and `code`. A blocked invocation has zero attempts, code `CIRCUIT_OPEN`, and `retry_after_seconds`. Authoritative local checks set `backend` to false. |
| `circuit_opened` | `tool` and `call_id` identify the invocation that opened or reopened the circuit. |
| `react_step` | `step` is the zero-based plan index, and `phase` is plan, act, observe, think, or respond. `tool`, `outcome_code`, `decision`, `reason_code`, and `llm_call_ids` describe the action or decision. Observation events also record `attempts` and `circuit_state`. |
| `reading_reconciliation` | `code` is the receipt lookup outcome used to reconcile a timed-out write. |
| `state_snapshot` | `pending_intents`, `next_index`, and `observations` describe the pending plan. `pending_reading`, `reading_state`, and `awaiting_reading_value` describe the reading workflow. `pending_preference` and `preference_key` describe a same-session proposal. `session_date`, `tool_actions`, `replan_calls`, and `circuits` give date and execution metadata. |
| `reply` | `outcome_codes` are the ordered codes surfaced by the turn, and `latency_ms` is elapsed wall time when available. |

## Metrics

Run `python -m experiments.log_metrics runtime/chat.jsonl --out runtime/chat-metrics.json`.

- Group `llm_call` rows by file, session and turn. Count calls by purpose and sum observed input and output tokens. Missing token readings are counted separately. The parent `model_end` may contain the same token counts as its chat request.
- Compute nearest-rank p50 and p95 from `reply.latency_ms` for completed turns and `llm_call.latency_ms` for physical model requests. Empty samples produce null percentiles.
- Count physical `tool_attempt` rows per tool, then add any remaining attempts from each `tool_end`. Legacy review ends represent one attempt each. Count non-successful `tool_attempt` statuses, including a timeout recovered from the ledger, and direct failures from `tool_end`. Count later attempts as retries, `circuit_opened` events as openings, and `CIRCUIT_OPEN` results as blocked invocations.
- Count each entry in `reply.outcome_codes` once per occurrence.
