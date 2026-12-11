# Failure adaptation

Git revision d4ec9d1d12eebee78fdd7226a9fdc8cc47b911c1 · Ollama model qwen2.5:3b · digest 357c53fb659c5076de1d65ccb0b397446227b71a42be9d1603d46168015c9e4b
Prompt v5 (SHA-256 01ba7881a2049dab25ab1dd1e24b16fa1e2b764e8494c195b414b05a5e762920) · session date 2026-11-21
Token-count cache false · [Unedited audit](failure-adaptation.audit.jsonl) · SHA-256 7aa38f685fe32158cf0e06cadd7b2321b341b34cbda4d6b572e07a678f5fd3e8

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
| 1 | Act | get_outage | — | 971e409c0703469aa5558f8d2ec2eb27 | — | — | — |
| 1 | Observe | get_outage attempt 1 | FAILED | 971e409c0703469aa5558f8d2ec2eb27 | — | — | — |
| 1 | Observe | get_outage attempt 2 | FAILED | 971e409c0703469aa5558f8d2ec2eb27 | — | — | — |
| 1 | Observe | get_outage attempt 3 | FAILED | 971e409c0703469aa5558f8d2ec2eb27 | — | — | — |
| 1 | Observe | get_outage | TOOL_UNAVAILABLE | 971e409c0703469aa5558f8d2ec2eb27 | — | — | 328 |
| 1 | Observe | Plan step 0 | TOOL_UNAVAILABLE | — | — | — | — |
| 1 | Think / re-plan | react_replan | ok | 16622dda8d3341869f90d4405ded3ba6 | 1735 | 136 | 49031 |
| 1 | Plan | Interpretation or adaptation validation | VALID | 1:react:1 | — | — | — |
| 1 | Think / re-plan | replace_remaining | TOOL_FAILED_TRY_INDEPENDENT | 16622dda8d3341869f90d4405ded3ba6 | — | — | — |
| 1 | Act | get_outage | — | 6542b0764cca4af8ae324f4b6d07a22a | — | — | — |
| 1 | Observe | get_outage | REPEATED_ACTION_BLOCKED | 6542b0764cca4af8ae324f4b6d07a22a | — | — | 0 |
| 1 | Observe | Plan step 1 | REPEATED_ACTION_BLOCKED | — | — | — | — |
| 1 | Observe | Plan step 2 | CONDITION_UNKNOWN | — | — | — | — |
| 1 | Think / re-plan | react_replan | ok | 5e740cd668634d2ebfc8849266427cc6 | 1798 | 68 | 29000 |
| 1 | Plan | Interpretation or adaptation validation | VALID | 1:react:2 | — | — | — |
| 1 | Think / re-plan | replace_remaining | TOOL_FAILED_TRY_INDEPENDENT | 5e740cd668634d2ebfc8849266427cc6 | — | — | — |
| 1 | Act | get_outage | — | f4405dd0174f41c884f26f6991b9b72a | — | — | — |
| 1 | Observe | get_outage attempt 1 | SUCCESS | f4405dd0174f41c884f26f6991b9b72a | — | — | — |
| 1 | Observe | get_outage | OUTAGE_CLEAR | f4405dd0174f41c884f26f6991b9b72a | — | — | 31 |
| 1 | Observe | Plan step 3 | OUTAGE_CLEAR | — | — | — | — |
| 1 | Respond | Application renders the customer reply | TOOL_UNAVAILABLE, REPEATED_ACTION_BLOCKED, CONDITION_UNKNOWN, OUTAGE_CLEAR | — | — | — | 78437 |
| Total | All turns | Measured provider tokens and sum of reply wall times | — | 2 physical LLM calls | 3533 | 204 | 78437 |

A dash means the event supplies no measurement for that column. The token total counts each physical Ollama call once, including token counting and retries. Reply latency covers the whole turn, so it already includes any tool and provider times shown above.
