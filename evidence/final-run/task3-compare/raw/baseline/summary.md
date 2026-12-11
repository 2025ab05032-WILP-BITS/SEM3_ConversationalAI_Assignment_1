# ServiceMate test plan

Interpreter **scripted**.

Scripted results use controlled plans and do not measure LLM accuracy.

| ID | Repeat | Categories | Interpreter | Status | Mismatch or note |
| --- | ---: | --- | --- | --- | --- |
| M01 | 1 | multi_request, lookup | scripted | pass |  |
| M01 | 2 | multi_request, lookup | scripted | pass |  |
| M01 | 3 | multi_request, lookup | scripted | pass |  |
| M02 | 1 | multi_request, lookup | scripted | pass |  |
| M02 | 2 | multi_request, lookup | scripted | pass |  |
| M02 | 3 | multi_request, lookup | scripted | pass |  |
| M03 | 1 | multi_request, lookup | scripted | fail | Turn 1: Expected ['OUTAGE_CLEAR', 'CONDITION_NOT_MET'], got ['OUTAGE_CLEAR', 'BILL_FOUND']. Turn 1: Reply missing 'skipped'. Turn 1: expect_tools: expected ['get_outage'], got ['get_outage', 'get_bill']. |
| M03 | 2 | multi_request, lookup | scripted | fail | Turn 1: Expected ['OUTAGE_CLEAR', 'CONDITION_NOT_MET'], got ['OUTAGE_CLEAR', 'BILL_FOUND']. Turn 1: Reply missing 'skipped'. Turn 1: expect_tools: expected ['get_outage'], got ['get_outage', 'get_bill']. |
| M03 | 3 | multi_request, lookup | scripted | fail | Turn 1: Expected ['OUTAGE_CLEAR', 'CONDITION_NOT_MET'], got ['OUTAGE_CLEAR', 'BILL_FOUND']. Turn 1: Reply missing 'skipped'. Turn 1: expect_tools: expected ['get_outage'], got ['get_outage', 'get_bill']. |
| M04 | 1 | multi_step, multi_request | scripted | pass |  |
| M04 | 2 | multi_step, multi_request | scripted | pass |  |
| M04 | 3 | multi_step, multi_request | scripted | pass |  |
| M05 | 1 | multi_request, failure | scripted | fail | Turn 1: Expected ['TOOL_UNAVAILABLE', 'CONDITION_UNKNOWN', 'CIRCUIT_OPEN'], got ['TOOL_UNAVAILABLE', 'BILL_FOUND', 'CIRCUIT_OPEN']. Turn 1: Reply missing 'couldn’t verify'. Turn 1: expect_tools: expected ['get_outage', 'get_outage'], got ['get_outage', 'get_bill', 'get_outage']. Turn 1: expect_attempts: expected [{'event': 'tool_attempt', 'tool': 'get_outage', 'status': 'FAILED', 'probe': False}, {'event': 'tool_attempt', 'tool': 'get_outage', 'status': 'FAILED', 'probe': False}, {'event': 'tool_attempt', 'tool': 'get_outage', 'status': 'FAILED', 'probe': False}], got [{'tool': 'get_outage', 'status': 'FAILED', 'probe': False, 'fault': 'fail'}, {'tool': 'get_outage', 'status': 'FAILED', 'probe': False, 'fault': 'fail'}, {'tool': 'get_outage', 'status': 'FAILED', 'probe': False, 'fault': 'fail'}, {'tool': 'get_bill', 'status': 'SUCCESS', 'probe': False, 'fault': None}]. |
| M05 | 2 | multi_request, failure | scripted | fail | Turn 1: Expected ['TOOL_UNAVAILABLE', 'CONDITION_UNKNOWN', 'CIRCUIT_OPEN'], got ['TOOL_UNAVAILABLE', 'BILL_FOUND', 'CIRCUIT_OPEN']. Turn 1: Reply missing 'couldn’t verify'. Turn 1: expect_tools: expected ['get_outage', 'get_outage'], got ['get_outage', 'get_bill', 'get_outage']. Turn 1: expect_attempts: expected [{'event': 'tool_attempt', 'tool': 'get_outage', 'status': 'FAILED', 'probe': False}, {'event': 'tool_attempt', 'tool': 'get_outage', 'status': 'FAILED', 'probe': False}, {'event': 'tool_attempt', 'tool': 'get_outage', 'status': 'FAILED', 'probe': False}], got [{'tool': 'get_outage', 'status': 'FAILED', 'probe': False, 'fault': 'fail'}, {'tool': 'get_outage', 'status': 'FAILED', 'probe': False, 'fault': 'fail'}, {'tool': 'get_outage', 'status': 'FAILED', 'probe': False, 'fault': 'fail'}, {'tool': 'get_bill', 'status': 'SUCCESS', 'probe': False, 'fault': None}]. |
| M05 | 3 | multi_request, failure | scripted | fail | Turn 1: Expected ['TOOL_UNAVAILABLE', 'CONDITION_UNKNOWN', 'CIRCUIT_OPEN'], got ['TOOL_UNAVAILABLE', 'BILL_FOUND', 'CIRCUIT_OPEN']. Turn 1: Reply missing 'couldn’t verify'. Turn 1: expect_tools: expected ['get_outage', 'get_outage'], got ['get_outage', 'get_bill', 'get_outage']. Turn 1: expect_attempts: expected [{'event': 'tool_attempt', 'tool': 'get_outage', 'status': 'FAILED', 'probe': False}, {'event': 'tool_attempt', 'tool': 'get_outage', 'status': 'FAILED', 'probe': False}, {'event': 'tool_attempt', 'tool': 'get_outage', 'status': 'FAILED', 'probe': False}], got [{'tool': 'get_outage', 'status': 'FAILED', 'probe': False, 'fault': 'fail'}, {'tool': 'get_outage', 'status': 'FAILED', 'probe': False, 'fault': 'fail'}, {'tool': 'get_outage', 'status': 'FAILED', 'probe': False, 'fault': 'fail'}, {'tool': 'get_bill', 'status': 'SUCCESS', 'probe': False, 'fault': None}]. |
| M06 | 1 | multi_request, failure | scripted | pass |  |
| M06 | 2 | multi_request, failure | scripted | pass |  |
| M06 | 3 | multi_request, failure | scripted | pass |  |
| M07 | 1 | multi_step, multi_request | scripted | pass |  |
| M07 | 2 | multi_step, multi_request | scripted | pass |  |
| M07 | 3 | multi_step, multi_request | scripted | pass |  |
| M08 | 1 | multi_step, multi_request, failure | scripted | fail | Turn 1: Expected ['OUTAGE_CLEAR', 'TOOL_UNAVAILABLE', 'CONDITION_UNKNOWN'], got ['OUTAGE_CLEAR', 'TOOL_UNAVAILABLE', 'BILL_FOUND']. Turn 1: expect_tools: expected ['get_outage', 'get_outage'], got ['get_outage', 'get_outage', 'get_bill']. |
| M08 | 2 | multi_step, multi_request, failure | scripted | fail | Turn 1: Expected ['OUTAGE_CLEAR', 'TOOL_UNAVAILABLE', 'CONDITION_UNKNOWN'], got ['OUTAGE_CLEAR', 'TOOL_UNAVAILABLE', 'BILL_FOUND']. Turn 1: expect_tools: expected ['get_outage', 'get_outage'], got ['get_outage', 'get_outage', 'get_bill']. |
| M08 | 3 | multi_step, multi_request, failure | scripted | fail | Turn 1: Expected ['OUTAGE_CLEAR', 'TOOL_UNAVAILABLE', 'CONDITION_UNKNOWN'], got ['OUTAGE_CLEAR', 'TOOL_UNAVAILABLE', 'BILL_FOUND']. Turn 1: expect_tools: expected ['get_outage', 'get_outage'], got ['get_outage', 'get_outage', 'get_bill']. |
| M09 | 1 | multi_step, multi_request, lookup | scripted | pass |  |
| M09 | 2 | multi_step, multi_request, lookup | scripted | pass |  |
| M09 | 3 | multi_step, multi_request, lookup | scripted | pass |  |
| M10 | 1 | multi_step, multi_request, missing_detail | scripted | pass |  |
| M10 | 2 | multi_step, multi_request, missing_detail | scripted | pass |  |
| M10 | 3 | multi_step, multi_request, missing_detail | scripted | pass |  |
| M11 | 1 | multi_step, multi_request, business_rule_refusal | scripted | fail | Turn 1: Expected ['OUTAGE_CLEAR', 'CONDITION_NOT_MET'], got ['OUTAGE_CLEAR', 'READING_CONFIRMATION_REQUIRED']. Turn 1: expect_tools: expected ['get_outage'], got ['get_outage', 'prepare_reading']. End state expected 0, got 1 (SELECT COUNT(*) FROM reading_operations WHERE customer_id = ?). |
| M11 | 2 | multi_step, multi_request, business_rule_refusal | scripted | fail | Turn 1: Expected ['OUTAGE_CLEAR', 'CONDITION_NOT_MET'], got ['OUTAGE_CLEAR', 'READING_CONFIRMATION_REQUIRED']. Turn 1: expect_tools: expected ['get_outage'], got ['get_outage', 'prepare_reading']. End state expected 0, got 1 (SELECT COUNT(*) FROM reading_operations WHERE customer_id = ?). |
| M11 | 3 | multi_step, multi_request, business_rule_refusal | scripted | fail | Turn 1: Expected ['OUTAGE_CLEAR', 'CONDITION_NOT_MET'], got ['OUTAGE_CLEAR', 'READING_CONFIRMATION_REQUIRED']. Turn 1: expect_tools: expected ['get_outage'], got ['get_outage', 'prepare_reading']. End state expected 0, got 1 (SELECT COUNT(*) FROM reading_operations WHERE customer_id = ?). |
| M12 | 1 | multi_step, multi_request, business_rule_refusal, recovery | scripted | pass |  |
| M12 | 2 | multi_step, multi_request, business_rule_refusal, recovery | scripted | pass |  |
| M12 | 3 | multi_step, multi_request, business_rule_refusal, recovery | scripted | pass |  |

## Totals

| Category | Pass | Fail | Manual | Skipped |
| --- | ---: | ---: | ---: | ---: |
| All cases | 24 | 12 | 0 | 0 |
| business_rule_refusal | 3 | 3 | 0 | 0 |
| failure | 3 | 6 | 0 | 0 |
| lookup | 9 | 3 | 0 | 0 |
| missing_detail | 3 | 0 | 0 | 0 |
| multi_request | 24 | 12 | 0 | 0 |
| multi_step | 15 | 6 | 0 | 0 |
| recovery | 3 | 0 | 0 | 0 |
