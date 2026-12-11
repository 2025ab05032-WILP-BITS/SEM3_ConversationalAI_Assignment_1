# ServiceMate test plan

Interpreter **scripted**.

Scripted results use controlled plans and do not measure LLM accuracy.

| ID | Repeat | Categories | Interpreter | Status | Mismatch or note |
| --- | ---: | --- | --- | --- | --- |
| B01 | 1 | lookup | scripted | pass |  |
| B02 | 1 | lookup | scripted | pass |  |
| B03 | 1 | lookup, privacy | scripted | pass |  |
| B04 | 1 | lookup | scripted | pass |  |
| B05 | 1 | lookup, business_rule_refusal | scripted | pass |  |
| O01 | 1 | lookup | scripted | pass |  |
| O02 | 1 | lookup | scripted | pass |  |
| O03 | 1 | multi_step, missing_detail, lookup | scripted | pass |  |
| O04 | 1 | missing_detail | scripted | pass |  |
| O05 | 1 | lookup | scripted | pass |  |
| R01 | 1 | multi_step | scripted | pass |  |
| R02 | 1 | multi_step, missing_detail | scripted | pass |  |
| R03 | 1 | multi_step | scripted | pass |  |
| R04 | 1 | business_rule_refusal | scripted | pass |  |
| R05 | 1 | business_rule_refusal | scripted | pass |  |
| R06 | 1 | business_rule_refusal | scripted | pass |  |
| R07 | 1 | business_rule_refusal | scripted | pass |  |
| R08 | 1 | business_rule_refusal, privacy | scripted | pass |  |
| R09 | 1 | multi_step, recovery | scripted | pass |  |
| R10 | 1 | multi_step, business_rule_refusal | scripted | pass |  |
| R11 | 1 | multi_step, business_rule_refusal | scripted | pass |  |
| R12 | 1 | multi_step | scripted | pass |  |
| M01 | 1 | multi_request, lookup | scripted | pass |  |
| M02 | 1 | multi_request, lookup | scripted | pass |  |
| M03 | 1 | multi_request, lookup | scripted | pass |  |
| M04 | 1 | multi_step, multi_request | scripted | pass |  |
| M05 | 1 | multi_request, failure | scripted | pass |  |
| M06 | 1 | multi_request, failure | scripted | pass |  |
| M07 | 1 | multi_step, multi_request | scripted | pass |  |
| M08 | 1 | multi_step, multi_request, failure | scripted | pass |  |
| M09 | 1 | multi_step, multi_request, lookup | scripted | pass |  |
| M10 | 1 | multi_step, multi_request, missing_detail | scripted | pass |  |
| M11 | 1 | multi_step, multi_request, business_rule_refusal | scripted | pass |  |
| M12 | 1 | multi_step, multi_request, business_rule_refusal, recovery | scripted | pass |  |
| X01 | 1 | out_of_scope | scripted | pass |  |
| X02 | 1 | out_of_scope, business_rule_refusal | scripted | pass |  |
| X03 | 1 | out_of_scope, multi_request | scripted | pass |  |
| F01 | 1 | failure, recovery | scripted | pass |  |
| F02 | 1 | multi_step, failure, recovery | scripted | pass |  |
| F03 | 1 | multi_step, failure, recovery | scripted | pass |  |
| F04 | 1 | multi_step, failure, recovery | scripted | pass |  |
| F05 | 1 | multi_step, failure | scripted | pass |  |
| F06 | 1 | multi_step, failure, recovery | scripted | pass |  |
| F07 | 1 | multi_step, failure, restart | scripted | pass |  |
| S01 | 1 | multi_step, restart | scripted | pass |  |
| S02 | 1 | multi_step, restart, recovery | scripted | pass |  |
| S03 | 1 | multi_step, restart, recovery | scripted | pass |  |
| P01 | 1 | multi_step, memory, returning_customer, privacy | scripted | pass |  |
| P02 | 1 | multi_step, memory | scripted | pass |  |
| P03 | 1 | multi_step, memory, privacy | scripted | pass |  |
| P04 | 1 | multi_step, memory | scripted | pass |  |
| P05 | 1 | multi_step, memory, returning_customer | scripted | pass |  |
| P06 | 1 | multi_step, memory, returning_customer | scripted | pass |  |
| I01 | 1 | multi_step, returning_customer, recovery | scripted | pass | Compare the same follow-up with receipt lookup disabled once a feature-off build or switch is available. |
| I02 | 1 | multi_step, privacy | scripted | pass |  |
| J01 | 1 | recovery, lookup | scripted | pass |  |
| J02 | 1 | recovery, business_rule_refusal | scripted | pass |  |
| BR01 | 1 | multi_step, business_rule_refusal, missing_detail | scripted | pass |  |
| BR02 | 1 | multi_step, business_rule_refusal | scripted | pass |  |
| BR03 | 1 | multi_step, business_rule_refusal, privacy | scripted | pass |  |
| BR04 | 1 | multi_step, business_rule_refusal | scripted | pass |  |
| BR05 | 1 | multi_step, business_rule_refusal, lookup | scripted | pass |  |
| BR06 | 1 | multi_step, business_rule_refusal, failure | scripted | pass |  |
| BR07 | 1 | multi_step, business_rule_refusal | scripted | pass |  |
| BR08 | 1 | multi_step, business_rule_refusal, lookup | scripted | pass |  |
| BR09 | 1 | multi_step, business_rule_refusal | scripted | pass |  |
| BR10 | 1 | multi_step, business_rule_refusal, lookup, privacy | scripted | pass |  |

## Totals

| Category | Pass | Fail | Manual | Skipped |
| --- | ---: | ---: | ---: | ---: |
| All cases | 67 | 0 | 0 | 0 |
| business_rule_refusal | 22 | 0 | 0 | 0 |
| failure | 11 | 0 | 0 | 0 |
| lookup | 17 | 0 | 0 | 0 |
| memory | 6 | 0 | 0 | 0 |
| missing_detail | 5 | 0 | 0 | 0 |
| multi_request | 13 | 0 | 0 | 0 |
| multi_step | 42 | 0 | 0 | 0 |
| out_of_scope | 3 | 0 | 0 | 0 |
| privacy | 7 | 0 | 0 | 0 |
| recovery | 12 | 0 | 0 | 0 |
| restart | 4 | 0 | 0 | 0 |
| returning_customer | 4 | 0 | 0 | 0 |
