# ServiceMate test plan

Interpreter **scripted**.

Scripted results use controlled plans and do not measure LLM accuracy.

| ID | Repeat | Categories | Interpreter | Status | Mismatch or note |
| --- | ---: | --- | --- | --- | --- |
| BR01 | 1 | multi_step, business_rule_refusal, missing_detail | scripted | fail | Turn 1: Expected ['REVIEW_AMOUNT_REQUIRED'], got ['UNSUPPORTED']. Turn 2: Expected ['REVIEW_MEANING_REQUIRED'], got ['UNSUPPORTED']. Turn 3: Expected ['REVIEW_CONFIRMATION_REQUIRED'], got ['UNSUPPORTED']. Turn 4: Expected ['REVIEW_FILED'], got ['UNSUPPORTED']. Turn 4: Reply missing 'BR-1042'. End state expected 1, got 0 (SELECT COUNT(*) FROM service_requests WHERE customer_id = ?). End state expected 1, got 0 (SELECT COUNT(*) FROM service_episodes WHERE customer_id = ? AND kind = 'BILL_REVIEW'). End state expected 42, got None (SELECT missing_kwh FROM service_requests WHERE customer_id = ? ORDER BY id DESC LIMIT 1). |
| BR02 | 1 | multi_step, business_rule_refusal | scripted | fail | Turn 1: Expected ['REVIEW_CONFIRMATION_REQUIRED'], got ['UNSUPPORTED']. Turn 2: Expected ['REVIEW_FILED'], got ['UNSUPPORTED']. Turn 2: Reply missing 'BR-1042'. End state expected 1, got 0 (SELECT COUNT(*) FROM service_requests WHERE customer_id = ?). End state expected 1, got 0 (SELECT COUNT(*) FROM service_episodes WHERE customer_id = ? AND kind = 'BILL_REVIEW'). End state expected 42, got None (SELECT missing_kwh FROM service_requests WHERE customer_id = ? ORDER BY id DESC LIMIT 1). |
| BR03 | 1 | multi_step, business_rule_refusal, privacy | scripted | fail | Turn 1: Expected ['BILL_NOT_FOUND'], got ['UNSUPPORTED']. |
| BR04 | 1 | multi_step, business_rule_refusal | scripted | fail | Turn 1: Expected ['REVIEW_CONFIRMATION_REQUIRED'], got ['UNSUPPORTED']. Turn 2: Expected ['REVIEW_FILED'], got ['UNSUPPORTED']. Turn 2: Reply missing 'BR-1042'. Turn 3: Expected ['REVIEW_CONFIRMATION_REQUIRED'], got ['UNSUPPORTED']. Turn 4: Expected ['REVIEW_ALREADY_FILED'], got ['UNSUPPORTED']. Turn 4: Reply missing 'BR-1042'. End state expected 1, got 0 (SELECT COUNT(*) FROM service_requests WHERE customer_id = ?). End state expected 1, got 0 (SELECT COUNT(*) FROM service_episodes WHERE customer_id = ? AND kind = 'BILL_REVIEW'). End state expected 42, got None (SELECT missing_kwh FROM service_requests WHERE customer_id = ? ORDER BY id DESC LIMIT 1). |
| BR05 | 1 | multi_step, business_rule_refusal, lookup | scripted | fail | Turn 1: Expected ['REVIEW_CONFIRMATION_REQUIRED'], got ['UNSUPPORTED']. Turn 2: Expected ['REVIEW_FILED'], got ['UNSUPPORTED']. Turn 2: Reply missing 'BR-1042'. Turn 3: Expected ['REVIEW_OPEN'], got ['UNSUPPORTED']. Turn 3: Reply missing 'BR-1042'. Turn 3: Reply missing 'still open'. End state expected 1, got 0 (SELECT COUNT(*) FROM service_requests WHERE customer_id = ?). End state expected 1, got 0 (SELECT COUNT(*) FROM service_episodes WHERE customer_id = ? AND kind = 'BILL_REVIEW'). End state expected 37, got None (SELECT missing_kwh FROM service_requests WHERE customer_id = ? ORDER BY id DESC LIMIT 1). |
| BR06 | 1 | multi_step, business_rule_refusal, failure | scripted | fail | Turn 1: Expected ['REVIEW_CONFIRMATION_REQUIRED'], got ['UNSUPPORTED']. Turn 2: Expected ['REVIEW_SERVICE_UNAVAILABLE'], got ['UNSUPPORTED']. |
| BR07 | 1 | multi_step, business_rule_refusal | scripted | fail | Turn 1: Expected ['REVIEW_CONFIRMATION_REQUIRED'], got ['UNSUPPORTED']. Turn 2: Expected ['REVIEW_CONFIRMATION_REQUIRED'], got ['UNSUPPORTED']. Turn 3: Expected ['REVIEW_CANCELED'], got ['UNSUPPORTED']. |
| BR08 | 1 | multi_step, business_rule_refusal, lookup | scripted | fail | Turn 1: Expected ['REVIEW_CONFIRMATION_REQUIRED'], got ['UNSUPPORTED']. Turn 2: Expected ['REVIEW_FILED'], got ['UNSUPPORTED']. Turn 2: Reply missing 'BR-1042'. Turn 3: Expected ['REVIEW_OPEN'], got ['UNSUPPORTED']. Turn 3: Reply missing 'BR-1042'. Turn 3: Reply missing 'still open'. End state expected 1, got 0 (SELECT COUNT(*) FROM service_requests WHERE customer_id = ?). End state expected 1, got 0 (SELECT COUNT(*) FROM service_episodes WHERE customer_id = ? AND kind = 'BILL_REVIEW'). End state expected 23, got None (SELECT missing_kwh FROM service_requests WHERE customer_id = ? ORDER BY id DESC LIMIT 1). |
| BR09 | 1 | multi_step, business_rule_refusal | scripted | fail | Turn 1: Expected ['REVIEW_CONFIRMATION_REQUIRED'], got ['UNSUPPORTED']. Turn 2: Expected ['REVIEW_FILED'], got ['UNSUPPORTED']. Turn 2: Reply missing 'BR-1042'. End state expected 1, got 0 (SELECT COUNT(*) FROM service_requests WHERE customer_id = ?). End state expected 1, got 0 (SELECT COUNT(*) FROM service_episodes WHERE customer_id = ? AND kind = 'BILL_REVIEW'). |
| BR10 | 1 | multi_step, business_rule_refusal, lookup, privacy | scripted | fail | Turn 1: Expected ['REVIEW_NOT_FOUND'], got ['UNSUPPORTED']. |

## Totals

| Category | Pass | Fail | Manual | Skipped |
| --- | ---: | ---: | ---: | ---: |
| All cases | 0 | 10 | 0 | 0 |
| business_rule_refusal | 0 | 10 | 0 | 0 |
| failure | 0 | 1 | 0 | 0 |
| lookup | 0 | 3 | 0 | 0 |
| missing_detail | 0 | 1 | 0 | 0 |
| multi_step | 0 | 10 | 0 | 0 |
| privacy | 0 | 2 | 0 | 0 |
