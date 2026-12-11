# ServiceMate test plan

Interpreter **ollama**.

| ID | Repeat | Categories | Interpreter | Status | Mismatch or note |
| --- | ---: | --- | --- | --- | --- |
| B01 | 1 | lookup | ollama | pass |  |
| B01 | 2 | lookup | ollama | pass |  |
| B01 | 3 | lookup | ollama | pass |  |
| O03 | 1 | multi_step, missing_detail, lookup | ollama | pass |  |
| O03 | 2 | multi_step, missing_detail, lookup | ollama | pass |  |
| O03 | 3 | multi_step, missing_detail, lookup | ollama | pass |  |
| R03 | 1 | multi_step | ollama | pass |  |
| R03 | 2 | multi_step | ollama | pass |  |
| R03 | 3 | multi_step | ollama | pass |  |
| M02 | 1 | multi_request, lookup | ollama | pass |  |
| M02 | 2 | multi_request, lookup | ollama | pass |  |
| M02 | 3 | multi_request, lookup | ollama | pass |  |
| X01 | 1 | out_of_scope | ollama | pass |  |
| X01 | 2 | out_of_scope | ollama | pass |  |
| X01 | 3 | out_of_scope | ollama | pass |  |
| BR01 | 1 | multi_step, business_rule_refusal, missing_detail | ollama | fail | Turn 1: Expected ['REVIEW_AMOUNT_REQUIRED'], got ['CLARIFICATION_REQUIRED']. Turn 2: Expected ['REVIEW_MEANING_REQUIRED'], got ['CLARIFICATION_REQUIRED']. Turn 3: Expected ['REVIEW_CONFIRMATION_REQUIRED'], got ['CLARIFICATION_REQUIRED']. Turn 4: Expected ['REVIEW_FILED'], got ['CLARIFICATION_REQUIRED']. Turn 4: Reply missing 'BR-1042'. End state expected 1, got 0 (SELECT COUNT(*) FROM service_requests WHERE customer_id = ?). End state expected 1, got 0 (SELECT COUNT(*) FROM service_episodes WHERE customer_id = ? AND kind = 'BILL_REVIEW'). End state expected 42, got None (SELECT missing_kwh FROM service_requests WHERE customer_id = ? ORDER BY id DESC LIMIT 1). |
| BR01 | 2 | multi_step, business_rule_refusal, missing_detail | ollama | fail | Turn 1: Expected ['REVIEW_AMOUNT_REQUIRED'], got ['CLARIFICATION_REQUIRED']. Turn 2: Expected ['REVIEW_MEANING_REQUIRED'], got ['CLARIFICATION_REQUIRED']. Turn 3: Expected ['REVIEW_CONFIRMATION_REQUIRED'], got ['CLARIFICATION_REQUIRED']. Turn 4: Expected ['REVIEW_FILED'], got ['CLARIFICATION_REQUIRED']. Turn 4: Reply missing 'BR-1042'. End state expected 1, got 0 (SELECT COUNT(*) FROM service_requests WHERE customer_id = ?). End state expected 1, got 0 (SELECT COUNT(*) FROM service_episodes WHERE customer_id = ? AND kind = 'BILL_REVIEW'). End state expected 42, got None (SELECT missing_kwh FROM service_requests WHERE customer_id = ? ORDER BY id DESC LIMIT 1). |
| BR01 | 3 | multi_step, business_rule_refusal, missing_detail | ollama | fail | Turn 1: Expected ['REVIEW_AMOUNT_REQUIRED'], got ['CLARIFICATION_REQUIRED']. Turn 2: Expected ['REVIEW_MEANING_REQUIRED'], got ['CLARIFICATION_REQUIRED']. Turn 3: Expected ['REVIEW_CONFIRMATION_REQUIRED'], got ['CLARIFICATION_REQUIRED']. Turn 4: Expected ['REVIEW_FILED'], got ['CLARIFICATION_REQUIRED']. Turn 4: Reply missing 'BR-1042'. End state expected 1, got 0 (SELECT COUNT(*) FROM service_requests WHERE customer_id = ?). End state expected 1, got 0 (SELECT COUNT(*) FROM service_episodes WHERE customer_id = ? AND kind = 'BILL_REVIEW'). End state expected 42, got None (SELECT missing_kwh FROM service_requests WHERE customer_id = ? ORDER BY id DESC LIMIT 1). |

## Totals

| Category | Pass | Fail | Manual | Skipped |
| --- | ---: | ---: | ---: | ---: |
| All cases | 15 | 3 | 0 | 0 |
| business_rule_refusal | 0 | 3 | 0 | 0 |
| lookup | 9 | 0 | 0 | 0 |
| missing_detail | 3 | 3 | 0 | 0 |
| multi_request | 3 | 0 | 0 | 0 |
| multi_step | 6 | 3 | 0 | 0 |
| out_of_scope | 3 | 0 | 0 | 0 |
