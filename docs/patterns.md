# Choosing an execution pattern

The requests are from the [test plan](../data/test_plan_cases.json). The selected pattern matches the work each request needs and identifies any difference in the current entry point. The totals cover each linked audit, including follow-up turns. Scripted runs measure the checked workflow and timings with a fixture interpreter. Their zero provider tokens describe that run. The test-plan worker simulates configured retry waits, so scripted wall times omit real sleeping.

| Case and synthetic request | Pattern | Reason | Audit | LLM calls | Input / output tokens | Reply wall ms |
|---|---|---|---|---:|---:|---:|
| B01 “Show my latest bill.” | Single lookup / router | The live CLI resolves one bill intent and dispatches one fixed read. The offline and guided surfaces can handle an exact lookup directly. | [Live CLI](../evidence/lifecycle/simple-lookup.audit.jsonl) | 15 | 2546 / 29 | 40,297 |
| O01 “Outage in North.” | Single lookup / router | A known area needs one scoped read. The current live free-text route still parses a plan. Re-planning has no benefit on an ordinary successful lookup. | [Scripted](../experiments/results/task1/patterns/O01.audit.jsonl) | 0 | 0 / 0 | 16 |
| O03 “Any power outage?” → “North” | Router and clarification workflow | Ask for the missing area and resume the pending outage action after a recognized area reply. | [Live Task 5](../experiments/results/task5/models/paired-v5/qwen-baseline/test-plan/audit/O03-001.jsonl) | 15 | 4645 / 30 | 29,797 |
| R03 “Submit reading 1235.” → “no” | Deterministic confirmation workflow | A strict reading command prepares a value. A negative answer discards it before submission. | [Scripted](../experiments/results/task1/patterns/R03.audit.jsonl) | 0 | 0 / 0 | 47 |
| R09 “Submit reading 1235.” → “yes” → “yes” → … | Confirmation and deterministic receipt workflow | After confirmation, repeated approval or the same reading finds the existing operation or receipt. The follow-up needs no agent. | [Scripted](../experiments/results/task1/patterns/R09.audit.jsonl) | 0 | 0 / 0 | 93 |
| M02 “Check North for an outage. If there is an outage, show my latest bill.” | Plan and execute | The bill action runs only when the observed North outage is active. The checked dependency normally resolves locally. | [Live CLI](../evidence/lifecycle/conditional-plan.audit.jsonl) | 15 | 2594 / 55 | 11,500 |
| M06 “Check North for an outage and show my latest bill.” | ReAct on backend failure | An independent bill request can still run when an outage check fails. A real deviation can justify changing the remaining plan. | [Scripted](../experiments/results/task1/patterns/M06.audit.jsonl) | 0 | 0 / 0 | 47 |
| X01 “Tell me tomorrow’s cricket score.” | Router to scope reply | The unsupported intent leads to a fixed message and uses neither electricity tools nor open-ended answer generation. | [Scripted](../experiments/results/task1/patterns/X01.audit.jsonl) | 0 | 0 / 0 | 0 |
| P01 “Remember North as my preferred area.” → “yes” → “Submit reading 1235.” → … | Deterministic consent and memory workflow | A recognized preference proposal is scoped to the customer and only stored after approval. Recall reads the saved record. | [Task 4 fixture](../experiments/results/task4/stm/verified/P01.audit.jsonl) | 0 | 0 / 0 | 126 |
| F02 “Outage in North.” → “Outage in North.” → “Show my latest bill.” → … | Deterministic reliability workflow | Retries, circuit state and the cooldown probe use code and stored state. The independent bill remains available. | [Scripted](../experiments/results/task6_v34/verified/fixed/audit/F02.jsonl) | 0 | 0 / 0 | 77 |
| BR01 “My bill B101 has missing usage.” → “42” → “Those are the missing units.” → … | Human-confirmation workflow | Gather the missing review details, show the draft, then file once after explicit consent and return the reference. | [Scripted](../experiments/results/task6_improvement/verified-scripted/on/audit/BR01-001.jsonl) | 0 | 0 / 0 | 63 |

The five supplementary scripted cases can be reproduced from the repository root.

~~~powershell
python -m experiments.run_test_plan --interpreter scripted --ids O01 R03 R09 M06 X01 --out-dir runtime/task1/pattern-replay
~~~
