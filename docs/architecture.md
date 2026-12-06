# ServiceMate V34 Architecture

## Scope

ServiceMate is an electricity customer-service assistant for Group 142, Variant V34. It is implemented in Python with SQLite and a local Ollama LLM adapter.

The current system supports:

- Bill lookup by customer, bill ID and billing period.
- Outage lookup by known service area and session date.
- Independent and conditional multi-step requests.
- Structured JSON plan validation and one model repair attempt.
- ReAct and static-baseline execution modes.
- Billing ODS import and fixed synthetic fixtures.
- Confirmed meter-reading preparation and submission.
- Operation IDs, receipts and duplicate-write prevention.
- Privacy-conscious JSONL audit events.

The following assignment components remain planned: restart-resumable confirmation state, automatic retries and circuit behavior, persistent memory, memory-ranking strategies and context trimming.

## Architecture diagram

The report-ready SVG is `docs/architecture.svg`. Its editable Graphviz source is `docs/architecture.dot`.

## Components

| Component | Implementation | Responsibility |
|---|---|---|
| `service_mate/__main__.py` | Implemented | CLI commands and top-level error handling |
| `service_mate/chat.py` | Implemented | Terminal/JSONL loop, Ollama selection and session startup |
| `service_mate/agent.py` | Implemented | Turn state, plan execution, confirmations and ReAct observations |
| `service_mate/intents.py` | Implemented | JSON shape checks, intent grounding and repairable business validation |
| `service_mate/llm.py` | Implemented | Ollama discovery and chat-completion calls |
| `service_mate/tools.py` | Implemented in part | Bill/outage reads and confirmed meter-reading operations |
| `service_mate/db.py` | Implemented in part | SQLite schema, seed loading, migrations and transactions |
| `service_mate/replies.py` | Implemented | Authoritative rendering of bill and outage results |
| `service_mate/audit.py` | Implemented | Privacy-conscious append-only JSONL events |
| `service_mate/billing_import.py` | Implemented | Atomic ODS snapshot import |
| Memory tables | Planned | Customer preferences, episodes and context state |
| Reliability controller | Planned | Retries, wait, circuit opening and recovery |
| Restart controller | Planned | Resume pending confirmation/operation after process restart |

## Component flow

```mermaid
flowchart TD
    UI[Terminal or JSONL UI\nchat.py] --> CHAT[Chat loop / session\nrun_chat / _loop]
    CHAT --> STATE[Conversation state\nAgent pending plan, observations\npending reading operation]
    CHAT --> AGENT[Conversation manager\nAgent.turn / _handle]

    AGENT --> PROMPT[Prompt files\nsystem_v1 / system_v2 / few-shot]
    PROMPT --> LLM[Ollama interpreter\nllm.py]
    LLM --> JSON[Raw structured JSON]
    JSON --> PARSER[Plan parser and grounding\nintents.py]
    PARSER -->|Invalid| REPAIR[Safe repair attempt]
    REPAIR --> LLM

    PARSER -->|Validated plan| CONTROL{Orchestration}
    CONTROL --> REACT[ReAct / conditional loop]
    CONTROL --> BASELINE[Static baseline mode]

    REACT --> READ[Read tools\nget_bill / get_outage]
    REACT --> WRITE[Confirmed write tools\nprepare_reading / submit_reading]

    READ --> SAFETY[Scope and input validation]
    WRITE --> SAFETY
    SAFETY --> DB[(SQLite database\ndb.py)]

    DB --> FIXTURE[Seed and billing data]
    DB --> OPS[reading_operations]
    DB --> EPISODES[service_episodes]
    DB --> CIRCUIT[tool_circuits\nstate table; behavior planned]

    READ --> OBS[Tool observations]
    WRITE --> OBS
    OBS --> REACT
    REACT --> REPLY[Reply renderer\nreplies.py]
    REPLY --> CHAT

    AGENT --> AUDIT[JSONL audit log\naudit.py]
    LLM --> AUDIT
    READ --> AUDIT
    WRITE --> AUDIT

    MEMORY[Long-term memory\nplanned] --> AGENT
    MEMORY --> DB
```

## Request patterns

### Simple bill or outage lookup

```text
customer text
→ Ollama plan interpretation
→ parse_plan grounding validation
→ get_bill or get_outage
→ database observation
→ reply rendering
→ privacy-conscious audit event
```

### Independent multi-step lookup

```text
plan [outage lookup, bill lookup]
→ execute outage lookup
→ observe OUTAGE_ACTIVE or OUTAGE_CLEAR
→ execute independent bill lookup
→ combine observed outcomes in reply
```

### Conditional lookup

```text
plan [outage lookup, conditional bill lookup]
→ execute outage lookup
→ store observation at its plan index
→ evaluate outage_active or outage_clear
→ execute or skip the bill lookup
→ respond with the observed status
```

### Static baseline

The baseline mode exists for Task 3 comparison. It requests an independent tool lookup without the ReAct dependency adaptation. Conditional bills are reported as baseline-dependent work rather than executed automatically.

## Meter-reading write flow

```text
Submit-reading request
→ parse reading_submit intent
→ validate reading value, date, meter and ownership
→ reject invalid/foreign/conflicting request
→ create PENDING_APPROVAL operation
→ return exact yes/no confirmation prompt
→ mixed or non-exact approval leaves operation unchanged
→ yes calls submit_reading
→ insert reading row
→ mark operation COMMITTED
→ create service episode
→ return receipt
→ repeat request reconciles the existing operation
```

No reading row or service episode is committed before exact approval.

### Implemented write guards

- Current-customer meter ownership.
- Integer kWh values from 0 to 999999.
- No future reading date.
- No reading older than seven days.
- No value lower than the latest reading.
- No increase greater than 1000 kWh.
- No same-meter/same-date conflict.
- One operation ID per pending or committed write.
- Atomic reading, operation and episode commit.

## Reliability boundary

The SQLite `tool_circuits` table and the reading-operation tables exist. The following V34 behavior is not yet implemented as a tested runtime state machine:

- Retry a failed tool with a short wait.
- Open a circuit after three consecutive failures.
- Block calls while the circuit is open.
- Probe after the recovery interval.
- Preserve the open/probe state across restart.
- Reconcile commit-versus-timeout submissions.

## Conversation state boundary

The current Agent retains in-process state for:

- The pending lookup plan.
- The next plan index.
- Tool observations.
- Pending reading operation ID.
- Awaiting-reading-value clarification.
- Turn index and session date.

Long-term preferences and durable cross-process pending state are not yet implemented.

## Memory boundary

The architecture reserves a future memory component, but no preference, history-ranking or deletion behavior is implemented yet. The intended database boundary is separate from the audit log so customer preferences and episodes can be owned by customer and forgotten on request.

## Audit and privacy boundary

`audit.py` appends structured JSONL events. Audit entries include event/session IDs, timestamps, turn index and operational metrics. Raw customer utterances and raw model text should not be copied into personal audit fields.

The application also preserves synthetic fixture and billing ownership boundaries:

- Bill lookups remain scoped to the current customer.
- Reading submissions validate the customer's owned meter.
- Foreign customer or meter requests are refused or made indistinguishable where required.
- Billing future-date queries do not expose future bills.

## Design choices

- Keep state outside the LLM in Python and SQLite.
- Use structured plans rather than free-text tool calls.
- Validate model output before tool execution.
- Keep read tools scoped and reject unknown or foreign identifiers.
- Use operation IDs and transaction boundaries for write idempotency.
- Preserve existing CLI/chat entry points instead of introducing a framework.
- Keep an existing static baseline for fair ReAct comparison.

## Alternatives rejected

- Direct free-text model-to-tool dispatch, because model output can be malformed or ungrounded.
- An agent framework with hidden state, because the assignment requires a traceable implementation and own ReAct logic.
- In-memory-only pending writes, because restart recovery requires durable operation state.
- A web UI first, because local CLI and JSONL evidence are easier to reproduce and test.
