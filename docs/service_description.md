# What ServiceMate does

ServiceMate is a conversational service desk for residential customers of a fictional electricity distributor. The application and experiments use synthetic accounts. Customers can use the Streamlit chat or the terminal and JSONL interfaces. V34 combines electricity service with simulated unreliable backends.

| Main job | What the customer gets |
|---|---|
| Look up a bill | The selected or latest owned bill, with recorded totals, usage information where available, due date and status. |
| Check an outage | An active or clear result for the specified service area, or a question when the area is missing. |
| Submit a meter reading | A proposed reading that shows the meter, value and date. A standalone confirmation authorizes the write, and a committed reading receives a receipt. |

Additional workflows look up reading receipts, open and track Bill Review requests, and recall or manage consented preferences and service history.

## Service boundaries

| Service rule | Enforcement |
|---|---|
| Claim a write only after it commits or an owned receipt verifies it. Treat an unresolved timeout as uncertain. | [Reading transaction and receipt](../service_mate/tools.py) · [Commit-timeout test](../tests/test_task3_reliability.py) |
| Require explicit confirmation before submitting a proposed reading or Bill Review, or saving a preference. A follow-up can resume an already approved reading. | [Reading and preference gates](../service_mate/agent.py) · [Bill Review confirmation](../service_mate/bill_review.py) · [Consent tests](../tests/test_task4_memory.py) |
| Scope bill records, receipts, preferences, reviews and changes to the active customer. Outage status is public for a named service area. | [Tool ownership checks](../service_mate/tools.py) · [Account-boundary tests](../tests/test_phase2.py) · [Bill Review ownership test](../tests/test_task6_bill_review.py) |
| Report tool failure, an open circuit or an unknown condition without inventing a bill, outage or write result. | [Backend failure handling](../service_mate/reliability.py) · [Response templates](../service_mate/replies.py) · [V34 tests](../tests/test_task6_v34.py) |
| Keep payment processing and legal advice outside the service. Model plans have a fixed domain intent set, and the application renders replies from its own results. | [Intent allowlist](../service_mate/intents.py) · [Out-of-scope and payment cases](../data/test_plan_cases.json) |
| Keep raw customer text, raw model output, raw customer IDs and preference values out of the audit log. | [Audit schema](log_schema.md) · [Audit privacy tests](../tests/test_audit_metrics.py) · [Memory privacy tests](../tests/test_task4_state_privacy.py) |

See [the architecture](architecture.md) and [execution patterns](patterns.md) for the implementation paths.
