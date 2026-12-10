# ServiceMate conversation state and memory

## State owned by the application

An Agent holds the active plan, next intent, tool observation codes, an outstanding numeric question, re-plan counters, and the current preference proposal in Python. Streamlit carries the pending plan and proposal through rerenders for the same session. A preference proposal expires with that process or browser conversation. A new session must ask for consent again.

SQLite holds scoped conversation turns, approved preferences, reading operations, service episodes, and circuit state. Reading approvals, committed receipts, approved preferences, and durable service history survive restart. Short-term slots are scoped to both customer and session. The application validates model suggestions and applies approvals and transactions directly to the durable data. The model reads a bounded projection of that state.

The [scripted state trace](../experiments/results/task4/state_trace.md) derives each transition from the corresponding unedited JSONL. Audit snapshots carry intent kinds, codes, flags, preference keys, counters, and circuit states.

## Short-term memory and grounding

The default uses the latest six turns. In the committed [short-term comparison](../experiments/results/task4/stm/verified/summary.md), six was the smallest tested recency window that matched full history on the deterministic follow-ups in both fixtures. The shorter P04 windows lost the first service. The relevance policy reserves one recent turn before choosing intent matches so the latest interaction remains visible. The summary policy adds counts of evicted service types without reconstructing missing details.

A validated plan can use a past bill ID or billing period from the retained slots for that customer and session. An area can come from those slots or the caller's approved preferred area, and it must be in the known area set. Explicit areas in the current request take precedence. The validator records the source as `text`, `history`, or `preference` and emits the source code without the value. Meter readings, dates, meter IDs and authorization retain their original validation and consent rules.

## Durable retrieval

Approved outage area and reply style are personal settings. Service turns retain small typed slots, and committed reading episodes retain a receipt in the ledger. The context representation of an episode carries its date, kind, result code, and receipt-availability flag. Unresolved failure outcomes stay in the scoped operational history. Reads from these stores always use the current customer, and dated retrieval excludes future entries.

The ranker weighs relevance at 0.55, recency at 0.30 with a seven-day half-life, and importance at 0.15. Relevance has the largest weight so a matching preference can outrank unrelated recent episodes. Recency distinguishes events of the same kind, and the importance term gives a saved write or failure more weight than a lookup. The model context receives at most six retrieved entries under a separate estimated budget. The [retrieval comparison](../experiments/results/task4/ltm/verified/summary.md) compares this ranker with date-only recency and legacy per-store insertion ordinal ordering. These comparisons reflect synthetic ground truth and the current fixture.

Replacing an approved value updates it in place, removes superseded matching area slots, and advances the account's privacy revision. Confirmed forget deletes the setting and scrubs matching area values from historical slots in the same transaction. Streamlit drops cached personal context when an account's privacy revision changes. Operational records retain dates, service codes and confirmed readings. See [Privacy](privacy.md).

## Prompt budget

The existing 8,192-token context and 512-token reply reserve are provisional pending live latency and token-count measurements. CLI and Streamlit expose both values. The interpreter deducts system rules and a chat framing allowance before trimming the optional context. Priority trimming evicts older tool outputs first, then oldest history, then the lowest-ranked long-term entries. The latest tool outcomes are optional if more space is still required. The current request, system rules, and retrieved preferences stay protected.

The [budget comparison](../experiments/results/task4/budget/verified/summary.md) distinguishes estimated clipping from actual provider readings. [Live budget split](../experiments/results/task4/budget_split.md) reports the availability of measured prompt-part counts. Run the commands in [experiments](../experiments/README.md#task-4-state-memory-and-budget) to regenerate both.
