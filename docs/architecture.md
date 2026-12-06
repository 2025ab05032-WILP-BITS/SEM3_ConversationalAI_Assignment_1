# ServiceMate Architecture — V34 Scaffold

## Scope

ServiceMate is an electricity customer-service assistant for the V34 variant. The implementation is a Python/SQLite application with a local Ollama model adapter. It provides bill and outage lookups and is intended to add confirmed meter-reading writes and durable memory.

## Component view

```mermaid
flowchart TD
    UI[Terminal or JSONL chat - chat.py] --> CM[Conversation manager - Agent]
    CM --> STATE[Conversation state - Agent.pending]
    CM --> LLM[Structured interpreter - llm.py]
    LLM --> VALID[Plan parser and business checks - intents.py]
    VALID --> LOOP[ReAct/workflow controller - Agent]
    LOOP --> READ[Read tools - tools.py]
    LOOP --> WRITE[Confirmed write tools - tools.py / future work]
    READ --> DB[(SQLite - db.py)]
    WRITE --> DB
    LOOP --> REPLY[Reply rendering - replies.py]
    CM --> AUDIT[JSONL audit log - audit.py]
    CM --> MEM[Short/long-term memory - future SQLite tables]
    MEM --> DB
```

## Existing components

- `service_mate/__main__.py`: command-line entry point.
- `service_mate/chat.py`: terminal and JSONL chat loop.
- `service_mate/agent.py`: turn handling, plan execution and tool observations.
- `service_mate/intents.py`: structured intent parsing and validation.
- `service_mate/llm.py`: Ollama model discovery and chat-completion adapter.
- `service_mate/tools.py`: `get_bill` and `get_outage` read tools.
- `service_mate/db.py`: schema setup, seed loading and read/write SQLite connections.
- `service_mate/audit.py`: privacy-conscious JSONL audit events.
- `service_mate/billing_import.py`: atomic ODS billing import.
- `data/test_plan.md`: fixed regression scenarios.

## Execution flows

### Simple lookup

```text
user text → chat.py → Agent.turn → OllamaInterpreter → parse_plan
→ get_bill or get_outage → outcome observation → reply → audit log
```

### Conditional lookup

```text
plan: outage lookup, then dependent bill lookup
→ execute outage lookup
→ store OUTAGE_ACTIVE or OUTAGE_CLEAR observation
→ evaluate condition
→ execute or skip bill lookup
→ combine observations in the reply
```

### Planned confirmed write

```text
reading request → validate meter/date/delta
→ prepare pending operation → require exact approval
→ revalidate on approval → commit once → reconcile receipt
→ return success or honest failure
```

The write flow is not yet implemented and must be added by extending the existing `Agent`, SQLite schema and tool modules rather than introducing a separate application framework.

## Design choices

- Keep conversation state outside the model in Python and SQLite.
- Use structured JSON plans and repair rejected model output before tool execution.
- Keep read tools scoped to the customer and read-only database connection.
- Append audit events rather than logging raw customer or model text.
- Keep the existing CLI and chat interfaces as the shared execution entry points.

## Alternatives rejected for this scaffold

- A general agent framework is unnecessary while the request plans and safety rules remain domain-specific.
- Raw free-text model output will not call tools directly.
- Customer preferences and pending writes must not exist only in the process memory.
- A full web UI is deferred until the read/write CLI and test evidence are stable.
