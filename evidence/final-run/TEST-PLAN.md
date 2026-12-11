# Final test-plan results

Categories overlap. The scripted run covers the full plan. The live run uses the selected IDs and three repeats from its command file. Each cell shows pass / fail / skipped trial counts.

| Category | Scripted | Ollama |
|---|---:|---:|
| All trials | 67 / 0 / 0 | 15 / 3 / 0 |
| business_rule_refusal | 22 / 0 / 0 | 0 / 3 / 0 |
| failure | 11 / 0 / 0 | 0 / 0 / 0 |
| lookup | 17 / 0 / 0 | 9 / 0 / 0 |
| memory | 6 / 0 / 0 | 0 / 0 / 0 |
| missing_detail | 5 / 0 / 0 | 3 / 3 / 0 |
| multi_request | 13 / 0 / 0 | 3 / 0 / 0 |
| multi_step | 42 / 0 / 0 | 6 / 3 / 0 |
| out_of_scope | 3 / 0 / 0 | 3 / 0 / 0 |
| privacy | 7 / 0 / 0 | 0 / 0 / 0 |
| recovery | 12 / 0 / 0 | 0 / 0 / 0 |
| restart | 4 / 0 / 0 | 0 / 0 / 0 |
| returning_customer | 4 / 0 / 0 | 0 / 0 / 0 |

## Mismatches

- ollama BR01 repeat 1 recorded fail. Turn 1: Expected ['REVIEW_AMOUNT_REQUIRED'], got ['CLARIFICATION_REQUIRED']. Turn 2: Expected ['REVIEW_MEANING_REQUIRED'], got ['CLARIFICATION_REQUIRED']. Turn 3: Expected ['REVIEW_CONFIRMATION_REQUIRED'], got ['CLARIFICATION_REQUIRED']. Turn 4: Expected ['REVIEW_FILED'], got ['CLARIFICATION_REQUIRED']. Turn 4: Reply missing 'BR-1042'. End state expected 1, got 0 (SELECT COUNT(*) FROM service_requests WHERE customer_id = ?). End state expected 1, got 0 (SELECT COUNT(*) FROM service_episodes WHERE customer_id = ? AND kind = 'BILL_REVIEW'). End state expected 42, got None (SELECT missing_kwh FROM service_requests WHERE customer_id = ? ORDER BY id DESC LIMIT 1). [Audit](test-plan-ollama/audit/BR01-001.jsonl)
  The forced-model Bill Review path rejected the plan with UNGROUNDED_ARGUMENT at audit line 19. This mismatch belongs to Task 2 grounding and Task 6 Bill Review evaluation. The scoped workflow returned clarification.
- ollama BR01 repeat 2 recorded fail. Turn 1: Expected ['REVIEW_AMOUNT_REQUIRED'], got ['CLARIFICATION_REQUIRED']. Turn 2: Expected ['REVIEW_MEANING_REQUIRED'], got ['CLARIFICATION_REQUIRED']. Turn 3: Expected ['REVIEW_CONFIRMATION_REQUIRED'], got ['CLARIFICATION_REQUIRED']. Turn 4: Expected ['REVIEW_FILED'], got ['CLARIFICATION_REQUIRED']. Turn 4: Reply missing 'BR-1042'. End state expected 1, got 0 (SELECT COUNT(*) FROM service_requests WHERE customer_id = ?). End state expected 1, got 0 (SELECT COUNT(*) FROM service_episodes WHERE customer_id = ? AND kind = 'BILL_REVIEW'). End state expected 42, got None (SELECT missing_kwh FROM service_requests WHERE customer_id = ? ORDER BY id DESC LIMIT 1). [Audit](test-plan-ollama/audit/BR01-002.jsonl)
  The forced-model Bill Review path rejected the plan with UNGROUNDED_ARGUMENT at audit line 19. This mismatch belongs to Task 2 grounding and Task 6 Bill Review evaluation. The scoped workflow returned clarification.
- ollama BR01 repeat 3 recorded fail. Turn 1: Expected ['REVIEW_AMOUNT_REQUIRED'], got ['CLARIFICATION_REQUIRED']. Turn 2: Expected ['REVIEW_MEANING_REQUIRED'], got ['CLARIFICATION_REQUIRED']. Turn 3: Expected ['REVIEW_CONFIRMATION_REQUIRED'], got ['CLARIFICATION_REQUIRED']. Turn 4: Expected ['REVIEW_FILED'], got ['CLARIFICATION_REQUIRED']. Turn 4: Reply missing 'BR-1042'. End state expected 1, got 0 (SELECT COUNT(*) FROM service_requests WHERE customer_id = ?). End state expected 1, got 0 (SELECT COUNT(*) FROM service_episodes WHERE customer_id = ? AND kind = 'BILL_REVIEW'). End state expected 42, got None (SELECT missing_kwh FROM service_requests WHERE customer_id = ? ORDER BY id DESC LIMIT 1). [Audit](test-plan-ollama/audit/BR01-003.jsonl)
  The forced-model Bill Review path rejected the plan with UNGROUNDED_ARGUMENT at audit line 19. This mismatch belongs to Task 2 grounding and Task 6 Bill Review evaluation. The scoped workflow returned clarification.
