# Failure adaptation

Git revision 1eae2926ee0879225c4cba9fb476407921bc75da · Ollama model qwen2.5:3b · digest 357c53fb659c5076de1d65ccb0b397446227b71a42be9d1603d46168015c9e4b
Prompt v5 (SHA-256 01ba7881a2049dab25ab1dd1e24b16fa1e2b764e8494c195b414b05a5e762920) · session date 2026-11-21
Token-count cache false · [Unedited audit](failure-adaptation.audit.jsonl) · SHA-256 e72010822f72cab4534569bc87f74c8a565be031d6af6ed9fc7209f5bd5c4aea

## Synthetic conversation

The structured start used the production guided-plan interface after the free-text attempts failed validation or hit a provider error. Replanning below uses the live Ollama interpreter.

**Turn 1 request**

> Check North for an outage. If it is active, show my latest bill. Separately, check for an outage in South.

**ServiceMate reply**

> I couldn't reach the outage service after 3 attempts. I have not guessed the result.
> I skipped the repeated lookup because it already failed in this turn.
> I skipped the bill because I couldn’t verify the outage status.
> No active outage was found in that area.

## Audit timeline

The audit records intent kinds, tool names and outcome codes. Case details and reply text above come from the synthetic conversation. Tool arguments are outside the audit schema.

| Turn | Stage | Activity | Outcome | Call ID | Input tokens | Output tokens | Elapsed ms |
|---|---|---|---|---|---:|---:|---:|
| 1 | Understand | Agent receives the synthetic request | — | — | — | — | — |
| 1 | Plan | outage_lookup, bill_lookup, outage_lookup | GUIDED_REQUEST | — | — | — | — |
| 1 | Plan | Executable plan step | — | — | — | — | — |
| 1 | Act | get_outage | — | 72062b3a7e9e498e80a36fdc5ca1992d | — | — | — |
| 1 | Observe | get_outage attempt 1 | FAILED | 72062b3a7e9e498e80a36fdc5ca1992d | — | — | — |
| 1 | Observe | get_outage attempt 2 | FAILED | 72062b3a7e9e498e80a36fdc5ca1992d | — | — | — |
| 1 | Observe | get_outage attempt 3 | FAILED | 72062b3a7e9e498e80a36fdc5ca1992d | — | — | — |
| 1 | Observe | get_outage | TOOL_UNAVAILABLE | 72062b3a7e9e498e80a36fdc5ca1992d | — | — | 344 |
| 1 | Observe | Plan step 0 | TOOL_UNAVAILABLE | — | — | — | — |
| 1 | Think / re-plan | react_replan | ok | 180f0e52689842e88563027066d21b0c | 1735 | 136 | 38453 |
| 1 | Plan | Interpretation or adaptation validation | VALID | 1:react:1 | — | — | — |
| 1 | Think / re-plan | replace_remaining | TOOL_FAILED_TRY_INDEPENDENT | 180f0e52689842e88563027066d21b0c | — | — | — |
| 1 | Act | get_outage | — | c41b2edc137c453eb5532c9ae7295cdd | — | — | — |
| 1 | Observe | get_outage | REPEATED_ACTION_BLOCKED | c41b2edc137c453eb5532c9ae7295cdd | — | — | 0 |
| 1 | Observe | Plan step 1 | REPEATED_ACTION_BLOCKED | — | — | — | — |
| 1 | Observe | Plan step 2 | CONDITION_UNKNOWN | — | — | — | — |
| 1 | Think / re-plan | react_replan | ok | a64b86b2a5874180b57b07a8364aed29 | 1798 | 68 | 45109 |
| 1 | Plan | Interpretation or adaptation validation | VALID | 1:react:2 | — | — | — |
| 1 | Think / re-plan | replace_remaining | TOOL_FAILED_TRY_INDEPENDENT | a64b86b2a5874180b57b07a8364aed29 | — | — | — |
| 1 | Act | get_outage | — | e1133a69606041669436d20174248fdd | — | — | — |
| 1 | Observe | get_outage attempt 1 | SUCCESS | e1133a69606041669436d20174248fdd | — | — | — |
| 1 | Observe | get_outage | OUTAGE_CLEAR | e1133a69606041669436d20174248fdd | — | — | 32 |
| 1 | Observe | Plan step 3 | OUTAGE_CLEAR | — | — | — | — |
| 1 | Respond | Application renders the customer reply | TOOL_UNAVAILABLE, REPEATED_ACTION_BLOCKED, CONDITION_UNKNOWN, OUTAGE_CLEAR | — | — | — | 83969 |
| Total | All turns | Measured provider tokens and sum of reply wall times | — | 2 physical LLM calls | 3533 | 204 | 83969 |

A dash means the event supplies no measurement for that column. The token total counts each physical Ollama call once, including token counting and retries. Reply latency covers the whole turn, so it already includes any tool and provider times shown above.
