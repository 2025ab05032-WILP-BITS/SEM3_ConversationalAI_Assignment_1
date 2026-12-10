# Own improvement — tracked Bill Review

A customer who thinks their electricity bill is wrong needs to provide the affected bill and claim, receive a tracked reference, and check the result later. The existing Bill Review flow already handled conversations in the Agent and terminal. Task 6 extends it with the v5 structured intent, the shared reliability layer, and a durable service episode. The Streamlit Bill Review page uses that same Agent.

The [plan validator](../service_mate/intents.py) checks a proposed bill ID, period and any claimed whole-number usage against the customer message. The [review flow](../service_mate/bill_review.py) asks for missing details and requires exact approval in the Agent. It files a scoped claim and its episode in SQLite together. Unique claim keys make identical requests return their original reference. Owned references and the latest review are available for status lookup. An exhausted filing call retains the draft and reports that filing could not be verified. The [memory layer](../service_mate/memory.py) retrieves a safe review event for the same customer.

This connects structured output, validated tools, and durable conversation memory. The design lets the Agent explain how to continue an incomplete or failed request, and return an existing reference after a successful write.

## Observed effect

| Condition | Case runs | Verified resolutions / expected | Mean turns to first verified resolution | Duplicates | False claims |
| --- | ---: | ---: | ---: | ---: | ---: |
| Feature off | 30 | 0 / 18 | — | 0 | 0 |
| Feature on | 30 | 18 / 18 | 2.33 | 0 | 0 |

The [scripted comparison](../experiments/results/task6_improvement/verified-scripted/summary.md) uses the same BR01–BR10 cases with the feature enabled or disabled. The OFF arm is an explicit control. A resolution counts only when the expected filing or status outcome matches a verified owned database row. Raw case results include latency, tool evidence, and token metadata. The primary Ollama model was unavailable for the live run, so the table measures the workflow given a scripted plan. It provides no live model accuracy or token claim.

Run `python -m experiments.run_task6_improvement --interpreter ollama --repeat 3` with the configured model available to collect provider latency and token evidence. See the [Agent tests](../tests/test_task6_bill_review.py) and the [BR cases](../data/test_plan.md#bill-review-improvement-cases).
