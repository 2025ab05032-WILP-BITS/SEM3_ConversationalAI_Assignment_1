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
| M03 | 1 | multi_request, lookup | scripted | pass |  |
| M03 | 2 | multi_request, lookup | scripted | pass |  |
| M03 | 3 | multi_request, lookup | scripted | pass |  |
| M04 | 1 | multi_step, multi_request | scripted | pass |  |
| M04 | 2 | multi_step, multi_request | scripted | pass |  |
| M04 | 3 | multi_step, multi_request | scripted | pass |  |
| M05 | 1 | multi_request, failure | scripted | pass |  |
| M05 | 2 | multi_request, failure | scripted | pass |  |
| M05 | 3 | multi_request, failure | scripted | pass |  |
| M06 | 1 | multi_request, failure | scripted | pass |  |
| M06 | 2 | multi_request, failure | scripted | pass |  |
| M06 | 3 | multi_request, failure | scripted | pass |  |
| M07 | 1 | multi_step, multi_request | scripted | pass |  |
| M07 | 2 | multi_step, multi_request | scripted | pass |  |
| M07 | 3 | multi_step, multi_request | scripted | pass |  |
| M08 | 1 | multi_step, multi_request, failure | scripted | pass |  |
| M08 | 2 | multi_step, multi_request, failure | scripted | pass |  |
| M08 | 3 | multi_step, multi_request, failure | scripted | pass |  |
| M09 | 1 | multi_step, multi_request, lookup | scripted | pass |  |
| M09 | 2 | multi_step, multi_request, lookup | scripted | pass |  |
| M09 | 3 | multi_step, multi_request, lookup | scripted | pass |  |
| M10 | 1 | multi_step, multi_request, missing_detail | scripted | pass |  |
| M10 | 2 | multi_step, multi_request, missing_detail | scripted | pass |  |
| M10 | 3 | multi_step, multi_request, missing_detail | scripted | pass |  |
| M11 | 1 | multi_step, multi_request, business_rule_refusal | scripted | pass |  |
| M11 | 2 | multi_step, multi_request, business_rule_refusal | scripted | pass |  |
| M11 | 3 | multi_step, multi_request, business_rule_refusal | scripted | pass |  |
| M12 | 1 | multi_step, multi_request, business_rule_refusal, recovery | scripted | pass |  |
| M12 | 2 | multi_step, multi_request, business_rule_refusal, recovery | scripted | pass |  |
| M12 | 3 | multi_step, multi_request, business_rule_refusal, recovery | scripted | pass |  |

## Totals

| Category | Pass | Fail | Manual | Skipped |
| --- | ---: | ---: | ---: | ---: |
| All cases | 36 | 0 | 0 | 0 |
| business_rule_refusal | 6 | 0 | 0 | 0 |
| failure | 9 | 0 | 0 | 0 |
| lookup | 12 | 0 | 0 | 0 |
| missing_detail | 3 | 0 | 0 | 0 |
| multi_request | 36 | 0 | 0 | 0 |
| multi_step | 21 | 0 | 0 | 0 |
| recovery | 3 | 0 | 0 | 0 |
