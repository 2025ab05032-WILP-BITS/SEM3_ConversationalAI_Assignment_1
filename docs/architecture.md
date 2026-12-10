# ServiceMate architecture

The user-facing Streamlit chat and JSONL or terminal CLI enter the same turn engine. The Developer pages provide guided requests, fault controls and evidence. The paths in the diagram reference the implementation. V5 and Qwen2.5:3b are the current application defaults. The CLI also exposes the model, prompt and optional token-count cache as settings.

```mermaid
flowchart TB
    subgraph channels["Channels"]
        cli["Terminal / JSONL<br/>service_mate/chat.py::run_chat()<br/>service_mate/chat.py::_loop()"]
        ui["Streamlit<br/>app.py::prepare_workspace()<br/>ui/user.py / ui/developer.py<br/>ui/chat.py / ui/my_service.py<br/>ui/bill_review.py / ui/evidence.py"]
        customer["Streamlit session<br/>ui/backend.py::CustomerSession.turn()<br/>ui/backend.py::UserConversation.turn()"]
        ui --> customer
    end
    subgraph conversation["Conversation and orchestration"]
        agent["Turn and routing<br/>service_mate/agent.py::Agent.turn()<br/>service_mate/agent.py::Agent._handle()"]
        planner["Interpret and execute<br/>service_mate/agent.py::Agent._interpret()<br/>service_mate/agent.py::Agent._execute()<br/>service_mate/agent.py::Agent._step()"]
        model["Ollama HTTP / qwen2.5:3b<br/>service_mate/llm.py::OllamaInterpreter.complete_with_context()<br/>service_mate/llm.py::trim_prompt_parts()<br/>prompts/system_v5.txt / prompts/react_observe_v1.txt"]
        validation["Validation<br/>service_mate/intents.py::parse_plan()<br/>service_mate/tool_specs.py::validate_tool_args()"]
        observe["Observe and adapt on deviation<br/>service_mate/agent.py::Agent._adapt()<br/>service_mate/react.py::validate_adaptation()<br/>6 actions / 3 re-plan calls / turn deadline"]
        replies["Template response<br/>service_mate/replies.py::display()"]
    end
    subgraph domain["State and domain"]
        state["Pending plan, observations and clarification<br/>service_mate/agent.py::Agent.state_snapshot()"]
        tools["Scoped tools and confirmed writes<br/>service_mate/tools.py::get_bill()<br/>service_mate/tools.py::get_outage()<br/>service_mate/tools.py::prepare_reading()<br/>service_mate/tools.py::submit_reading()<br/>service_mate/tools.py::get_reading_receipt()<br/>service_mate/bill_review.py::BillReviewFlow.respond()"]
        reliability["Per-tool failure handling<br/>service_mate/reliability.py::ReliabilityController.call()<br/>service_mate/reliability.py::FailureSimulator<br/>150 ms retry / 3 failures / 31 s cooldown / 1 probe"]
        memory["Session slots and ranked owned history<br/>service_mate/memory.py::MemoryStore.short_history()<br/>service_mate/memory.py::MemoryStore.retrieve()"]
        db["SQLite · service_mate/db.py<br/>References and billing, operations and episodes<br/>Circuits, conversation slots, preferences"]
        ingest["Fixture import<br/>service_mate/billing_import.py::import_billing()"]
    end
    audit["Privacy-safe JSONL<br/>service_mate/audit.py::AuditLog.emit()<br/>llm_call, tool events, react_step, state_snapshot"]
    cli --> agent
    customer --> agent
    agent --> planner
    agent --> state
    agent --> memory
    agent --> replies
    planner --> model
    model --> validation
    validation --> planner
    planner --> tools
    tools --> reliability
    reliability --> db
    reliability --> observe
    observe -->|Deviation| model
    observe -->|Checked adaptation| planner
    planner --> replies
    state -->|Operation state| db
    memory --> db
    ingest --> db
    agent --> audit
    model --> audit
    reliability --> audit
```

The [Graphviz source](architecture.dot) mirrors the diagram. Mermaid is the current rendering for this checkout.

## Turn handling and state

- The turn engine checks pending confirmations, explicit preferences, receipt requests and guided plans before free-text interpretation. The model client assembles the protected rules and current turn with scoped optional history. The parser validates JSON, grounded arguments and dependencies. Tool dispatch applies the tool schema and ownership checks. The reply module renders authoritative outcomes.
- In ReAct mode, the executor advances through the checked actions, records outcomes and asks the model for an adapted plan only after designated deviations. A replacement is validated against the request and the original write authority. The action cap is six, the re-plan cap is three, and each turn has a 120-second deadline. [ReAct controller](../service_mate/react.py) · [Turn execution](../service_mate/agent.py)
- In-process state includes the pending plan and its next action, observations, clarification flags, the review draft and turn counters. Streamlit carries its state in the active browser session. SQLite preserves owned pending or approved reading operations, committed readings and receipts, filed reviews and episodes, scoped history and consented preferences, and the tool circuits. On a fresh CLI process the agent reloads a valid pending reading and can reconcile a committed receipt. A fresh CLI chat uses a new session ID, and the in-process plan cursor and bill-review draft have session lifetimes. [Agent state](../service_mate/agent.py) · [Restart evidence](../experiments/results/task6_v34/verified/fixed/audit/F07.jsonl)
- The short-term default retains six turns for the current customer and session using recency. Stored slots carry intent kinds, outcomes and applicable identifiers or area. Ranked long-term retrieval filters to the customer and session date, then balances relevance, recency and importance under item and token limits. It includes approved preferences and dated service history. The prompt trimmer further fits the context to the local model budget. [Memory policies](../docs/state_and_memory.md) · [Retrieval code](../service_mate/memory.py)
- Reference tables include areas, customers, meters and outages. Billing uses bills, the billing ledger and import snapshots. Operations and history use readings, reading operations, service requests and service episodes. Circuits use the per-tool table. Conversation slots and preferences are separately scoped. [Schema](../service_mate/db.py) · [Billing tables](../service_mate/billing_schema.py)

## Design choices and alternatives

| Choice | Alternative considered | Reason and evidence |
|---|---|---|
| Validated JSON intent plans | Free-text parsing or provider-native tool calls | One provider-independent format supports domain checks and comparable prompt experiments. [Prompting experiments](task2_prompting.md) |
| Repository-owned ReAct control | An agent framework such as LangChain | The loop exposes dependencies, failure behavior and action caps directly in the implementation. [Tool and replanning design](tools.md) |
| Re-plan on deviations | An LLM call after every tool result | A checked condition can advance the plan locally, and failures supply an observed reason for re-planning. [Lifecycle evidence](../evidence/lifecycle/README.md) |
| Template replies | Model-written service outcomes | The response reflects the observed result, including unavailable tools or uncertain writes. [Reply code](../service_mate/replies.py) · [Failure evidence](v34_reliability.md) |
| SQLite | JSON flat files or in-memory state | Transactions, ownership constraints and durable operation IDs support restart and idempotent writes. [Restart audit](../experiments/results/task6_v34/verified/fixed/audit/F07.jsonl) |
| Local Ollama | Hosted inference | Inference stays local and the provider returns call-level timing and token counts. The separate cost study projects hosted equivalents. [Model and cost study](task5_models_cost.md) |
| Per-tool circuits | A global circuit | Failures block the affected tool while independent tools can proceed. After cooldown one probe can claim the circuit. [V34 evaluation](v34_reliability.md) |
| Explicit confirmation | Model-inferred consent | Authority stays in a scoped pending operation and the user grants it through a standalone confirmation. Resume reuses persisted authority. [Reading safety tests](../tests/test_task3_reliability.py) |
| Stored slots | Full user transcripts | Scoped identifiers and outcome codes support follow-ups with bounded context and keep raw message text out of durable memory. [Retention and privacy](state_and_memory.md) |
| Recent session window and ranked long-term history | Full history, alternate session ordering, or date-only long-term retrieval | Recency keeps active slots predictable. Separately ranked history brings relevant older events into a limited budget. [Memory comparisons](state_and_memory.md) |

## Lifecycle evidence

The [lifecycle index](../evidence/lifecycle/README.md) links the real CLI runs and adjacent audits. The [pattern catalog](patterns.md) maps requests to the execution paths.
