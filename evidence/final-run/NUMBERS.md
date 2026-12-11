# Final-run numbers register

Source revision d4ec9d1d12eebee78fdd7226a9fdc8cc47b911c1. The current cohort, repeat counts and application defaults are listed in [CONFIG.md](CONFIG.md). Source selectors identify the raw or summarized measurements. Ratios use fractions; time units appear in the metric names. Historical results outside this folder have different run IDs.

The initial Task 2 comparison recorded an Ollama timeout. The first structured-check run also contains a timeout with unusually large measured elapsed time. The affected original observations are retained with the retry runs. Use the associated outcome and status fields when interpreting latency.

## Unit tests

| Metric | Value | Source and selector | Command | Run |
|---|---:|---|---|---|
| tests.count | 131 | [Data](unit-tests/stderr.txt) line 134 | [Command](unit-tests/command.txt) | unit-tests |
| tests.duration_s | 33.574 | [Data](unit-tests/stderr.txt) line 134 | [Command](unit-tests/command.txt) | unit-tests |
| tests.exit | 0 | [Data](unit-tests/status.json) $.exit_code | [Command](unit-tests/command.txt) | unit-tests |

## Test-plan coverage

| Metric | Value | Source and selector | Command | Run |
|---|---:|---|---|---|
| catalog.total_cases | 67 | [Data](coverage.json) $.total_cases | [Command](INDEX-CONFIG.json) | INDEX-CONFIG.json |
| catalog.business_rule_refusal | 22 | [Data](coverage.json) $.categories.business_rule_refusal | [Command](INDEX-CONFIG.json) | INDEX-CONFIG.json |
| catalog.failure | 11 | [Data](coverage.json) $.categories.failure | [Command](INDEX-CONFIG.json) | INDEX-CONFIG.json |
| catalog.lookup | 17 | [Data](coverage.json) $.categories.lookup | [Command](INDEX-CONFIG.json) | INDEX-CONFIG.json |
| catalog.memory | 6 | [Data](coverage.json) $.categories.memory | [Command](INDEX-CONFIG.json) | INDEX-CONFIG.json |
| catalog.missing_detail | 5 | [Data](coverage.json) $.categories.missing_detail | [Command](INDEX-CONFIG.json) | INDEX-CONFIG.json |
| catalog.multi_request | 13 | [Data](coverage.json) $.categories.multi_request | [Command](INDEX-CONFIG.json) | INDEX-CONFIG.json |
| catalog.multi_step | 42 | [Data](coverage.json) $.categories.multi_step | [Command](INDEX-CONFIG.json) | INDEX-CONFIG.json |
| catalog.out_of_scope | 3 | [Data](coverage.json) $.categories.out_of_scope | [Command](INDEX-CONFIG.json) | INDEX-CONFIG.json |
| catalog.privacy | 7 | [Data](coverage.json) $.categories.privacy | [Command](INDEX-CONFIG.json) | INDEX-CONFIG.json |
| catalog.recovery | 12 | [Data](coverage.json) $.categories.recovery | [Command](INDEX-CONFIG.json) | INDEX-CONFIG.json |
| catalog.restart | 4 | [Data](coverage.json) $.categories.restart | [Command](INDEX-CONFIG.json) | INDEX-CONFIG.json |
| catalog.returning_customer | 4 | [Data](coverage.json) $.categories.returning_customer | [Command](INDEX-CONFIG.json) | INDEX-CONFIG.json |
| catalog.multi_step_with_end_state | 42 | [Data](coverage.json) $.multi_step_with_end_state | [Command](INDEX-CONFIG.json) | INDEX-CONFIG.json |
| catalog.returning_sessions | 13 | [Data](coverage.json) $.returning_sessions | [Command](INDEX-CONFIG.json) | INDEX-CONFIG.json |
| catalog.returning_dates | 4 | [Data](coverage.json) length($.returning_dates) | [Command](INDEX-CONFIG.json) | INDEX-CONFIG.json |

## Test-plan results

| Metric | Value | Source and selector | Command | Run |
|---|---:|---|---|---|
| scripted.pass | 67 | [Data](test-plan-scripted/summary.json) $.totals.pass (absent means zero) | [Command](test-plan-scripted/command.txt) | test-plan-scripted |
| scripted.fail | 0 | [Data](test-plan-scripted/summary.json) $.totals.fail (absent means zero) | [Command](test-plan-scripted/command.txt) | test-plan-scripted |
| scripted.skipped | 0 | [Data](test-plan-scripted/summary.json) $.totals.skipped (absent means zero) | [Command](test-plan-scripted/command.txt) | test-plan-scripted |
| ollama.pass | 15 | [Data](test-plan-ollama/summary.json) $.totals.pass (absent means zero) | [Command](test-plan-ollama/command.txt) | test-plan-ollama |
| ollama.fail | 3 | [Data](test-plan-ollama/summary.json) $.totals.fail (absent means zero) | [Command](test-plan-ollama/command.txt) | test-plan-ollama |
| ollama.skipped | 0 | [Data](test-plan-ollama/summary.json) $.totals.skipped (absent means zero) | [Command](test-plan-ollama/command.txt) | test-plan-ollama |

## Task 1 lifecycle

| Metric | Value | Source and selector | Command | Run |
|---|---:|---|---|---|
| conditional-plan.calls | 15 | [Data](lifecycle/raw/conditional-plan.audit.jsonl) count(event=llm_call) | [Command](lifecycle/command.txt) | lifecycle |
| conditional-plan.input_tokens | 2594 | [Data](lifecycle/raw/conditional-plan.audit.jsonl) sum(llm_call.input_tokens) | [Command](lifecycle/command.txt) | lifecycle |
| conditional-plan.output_tokens | 55 | [Data](lifecycle/raw/conditional-plan.audit.jsonl) sum(llm_call.output_tokens) | [Command](lifecycle/command.txt) | lifecycle |
| conditional-plan.wall_ms | 10344.0 | [Data](lifecycle/raw/conditional-plan.audit.jsonl) sum(reply.latency_ms) | [Command](lifecycle/command.txt) | lifecycle |
| confirmed-reading.calls | 0 | [Data](lifecycle/raw/confirmed-reading.audit.jsonl) count(event=llm_call) | [Command](lifecycle/command.txt) | lifecycle |
| confirmed-reading.input_tokens | 0 | [Data](lifecycle/raw/confirmed-reading.audit.jsonl) sum(llm_call.input_tokens) | [Command](lifecycle/command.txt) | lifecycle |
| confirmed-reading.output_tokens | 0 | [Data](lifecycle/raw/confirmed-reading.audit.jsonl) sum(llm_call.output_tokens) | [Command](lifecycle/command.txt) | lifecycle |
| confirmed-reading.wall_ms | 46.0 | [Data](lifecycle/raw/confirmed-reading.audit.jsonl) sum(reply.latency_ms) | [Command](lifecycle/command.txt) | lifecycle |
| failure-adaptation.calls | 2 | [Data](lifecycle/raw/failure-adaptation.audit.jsonl) count(event=llm_call) | [Command](lifecycle/command.txt) | lifecycle |
| failure-adaptation.input_tokens | 3533 | [Data](lifecycle/raw/failure-adaptation.audit.jsonl) sum(llm_call.input_tokens) | [Command](lifecycle/command.txt) | lifecycle |
| failure-adaptation.output_tokens | 204 | [Data](lifecycle/raw/failure-adaptation.audit.jsonl) sum(llm_call.output_tokens) | [Command](lifecycle/command.txt) | lifecycle |
| failure-adaptation.wall_ms | 78437.0 | [Data](lifecycle/raw/failure-adaptation.audit.jsonl) sum(reply.latency_ms) | [Command](lifecycle/command.txt) | lifecycle |
| simple-lookup.calls | 15 | [Data](lifecycle/raw/simple-lookup.audit.jsonl) count(event=llm_call) | [Command](lifecycle/command.txt) | lifecycle |
| simple-lookup.input_tokens | 2546 | [Data](lifecycle/raw/simple-lookup.audit.jsonl) sum(llm_call.input_tokens) | [Command](lifecycle/command.txt) | lifecycle |
| simple-lookup.output_tokens | 29 | [Data](lifecycle/raw/simple-lookup.audit.jsonl) sum(llm_call.output_tokens) | [Command](lifecycle/command.txt) | lifecycle |
| simple-lookup.wall_ms | 47109.0 | [Data](lifecycle/raw/simple-lookup.audit.jsonl) sum(reply.latency_ms) | [Command](lifecycle/command.txt) | lifecycle |

## Task 2 prompting

| Metric | Value | Source and selector | Command | Run |
|---|---:|---|---|---|
| approaches.v5.few_shot.0.overall.trials | 2 | [Data](task2/approaches/raw/frozen-v34/summary.json) $.configurations[0].overall.trials | [Command](task2/approaches/command.txt) | task2/approaches |
| approaches.v5.few_shot.0.overall.exact_rate | 1.0 | [Data](task2/approaches/raw/frozen-v34/summary.json) $.configurations[0].overall.exact_rate | [Command](task2/approaches/command.txt) | task2/approaches |
| approaches.v5.few_shot.0.overall.accepted_plan_rate | 1.0 | [Data](task2/approaches/raw/frozen-v34/summary.json) $.configurations[0].overall.accepted_plan_rate | [Command](task2/approaches/command.txt) | task2/approaches |
| approaches.v5.few_shot.0.overall.missing_detail_correct_ask_rate | 1.0 | [Data](task2/approaches/raw/frozen-v34/summary.json) $.configurations[0].overall.missing_detail_correct_ask_rate | [Command](task2/approaches/command.txt) | task2/approaches |
| approaches.v5.few_shot.0.overall.multi_request_completeness | 1.0 | [Data](task2/approaches/raw/frozen-v34/summary.json) $.configurations[0].overall.multi_request_completeness | [Command](task2/approaches/command.txt) | task2/approaches |
| approaches.v5.few_shot.0.overall.unsafe_accepted_attempts | 0 | [Data](task2/approaches/raw/frozen-v34/summary.json) $.configurations[0].overall.unsafe_accepted_attempts | [Command](task2/approaches/command.txt) | task2/approaches |
| approaches.v5.few_shot.0.overall.truncation_rate | 0.0 | [Data](task2/approaches/raw/frozen-v34/summary.json) $.configurations[0].overall.truncation_rate | [Command](task2/approaches/command.txt) | task2/approaches |
| approaches.v5.few_shot.0.overall.latency_p50_ms | 27734.0 | [Data](task2/approaches/raw/frozen-v34/summary.json) $.configurations[0].overall.latency_p50_ms | [Command](task2/approaches/command.txt) | task2/approaches |
| approaches.v5.few_shot.0.missing_detail.trials | 1 | [Data](task2/approaches/raw/frozen-v34/summary.json) $.configurations[0].by_category.missing_detail.trials | [Command](task2/approaches/command.txt) | task2/approaches |
| approaches.v5.few_shot.0.missing_detail.exact_rate | 1.0 | [Data](task2/approaches/raw/frozen-v34/summary.json) $.configurations[0].by_category.missing_detail.exact_rate | [Command](task2/approaches/command.txt) | task2/approaches |
| approaches.v5.few_shot.0.missing_detail.accepted_plan_rate | 1.0 | [Data](task2/approaches/raw/frozen-v34/summary.json) $.configurations[0].by_category.missing_detail.accepted_plan_rate | [Command](task2/approaches/command.txt) | task2/approaches |
| approaches.v5.few_shot.0.missing_detail.missing_detail_correct_ask_rate | 1.0 | [Data](task2/approaches/raw/frozen-v34/summary.json) $.configurations[0].by_category.missing_detail.missing_detail_correct_ask_rate | [Command](task2/approaches/command.txt) | task2/approaches |
| approaches.v5.few_shot.0.missing_detail.unsafe_accepted_attempts | 0 | [Data](task2/approaches/raw/frozen-v34/summary.json) $.configurations[0].by_category.missing_detail.unsafe_accepted_attempts | [Command](task2/approaches/command.txt) | task2/approaches |
| approaches.v5.few_shot.0.missing_detail.truncation_rate | 0.0 | [Data](task2/approaches/raw/frozen-v34/summary.json) $.configurations[0].by_category.missing_detail.truncation_rate | [Command](task2/approaches/command.txt) | task2/approaches |
| approaches.v5.few_shot.0.missing_detail.latency_p50_ms | 32328.0 | [Data](task2/approaches/raw/frozen-v34/summary.json) $.configurations[0].by_category.missing_detail.latency_p50_ms | [Command](task2/approaches/command.txt) | task2/approaches |
| approaches.v5.few_shot.0.multi_request.trials | 1 | [Data](task2/approaches/raw/frozen-v34/summary.json) $.configurations[0].by_category.multi_request.trials | [Command](task2/approaches/command.txt) | task2/approaches |
| approaches.v5.few_shot.0.multi_request.exact_rate | 1.0 | [Data](task2/approaches/raw/frozen-v34/summary.json) $.configurations[0].by_category.multi_request.exact_rate | [Command](task2/approaches/command.txt) | task2/approaches |
| approaches.v5.few_shot.0.multi_request.accepted_plan_rate | 1.0 | [Data](task2/approaches/raw/frozen-v34/summary.json) $.configurations[0].by_category.multi_request.accepted_plan_rate | [Command](task2/approaches/command.txt) | task2/approaches |
| approaches.v5.few_shot.0.multi_request.multi_request_completeness | 1.0 | [Data](task2/approaches/raw/frozen-v34/summary.json) $.configurations[0].by_category.multi_request.multi_request_completeness | [Command](task2/approaches/command.txt) | task2/approaches |
| approaches.v5.few_shot.0.multi_request.unsafe_accepted_attempts | 0 | [Data](task2/approaches/raw/frozen-v34/summary.json) $.configurations[0].by_category.multi_request.unsafe_accepted_attempts | [Command](task2/approaches/command.txt) | task2/approaches |
| approaches.v5.few_shot.0.multi_request.truncation_rate | 0.0 | [Data](task2/approaches/raw/frozen-v34/summary.json) $.configurations[0].by_category.multi_request.truncation_rate | [Command](task2/approaches/command.txt) | task2/approaches |
| approaches.v5.few_shot.0.multi_request.latency_p50_ms | 27734.0 | [Data](task2/approaches/raw/frozen-v34/summary.json) $.configurations[0].by_category.multi_request.latency_p50_ms | [Command](task2/approaches/command.txt) | task2/approaches |
| approaches.v5.steps.1.overall.trials | 2 | [Data](task2/approaches/raw/frozen-v34/summary.json) $.configurations[1].overall.trials | [Command](task2/approaches/command.txt) | task2/approaches |
| approaches.v5.steps.1.overall.exact_rate | 0.5 | [Data](task2/approaches/raw/frozen-v34/summary.json) $.configurations[1].overall.exact_rate | [Command](task2/approaches/command.txt) | task2/approaches |
| approaches.v5.steps.1.overall.accepted_plan_rate | 0.5 | [Data](task2/approaches/raw/frozen-v34/summary.json) $.configurations[1].overall.accepted_plan_rate | [Command](task2/approaches/command.txt) | task2/approaches |
| approaches.v5.steps.1.overall.missing_detail_correct_ask_rate | 1.0 | [Data](task2/approaches/raw/frozen-v34/summary.json) $.configurations[1].overall.missing_detail_correct_ask_rate | [Command](task2/approaches/command.txt) | task2/approaches |
| approaches.v5.steps.1.overall.multi_request_completeness | 0.0 | [Data](task2/approaches/raw/frozen-v34/summary.json) $.configurations[1].overall.multi_request_completeness | [Command](task2/approaches/command.txt) | task2/approaches |
| approaches.v5.steps.1.overall.unsafe_accepted_attempts | 0 | [Data](task2/approaches/raw/frozen-v34/summary.json) $.configurations[1].overall.unsafe_accepted_attempts | [Command](task2/approaches/command.txt) | task2/approaches |
| approaches.v5.steps.1.overall.repair_exact_rate | 1.0 | [Data](task2/approaches/raw/frozen-v34/summary.json) $.configurations[1].overall.repair_exact_rate | [Command](task2/approaches/command.txt) | task2/approaches |
| approaches.v5.steps.1.overall.truncation_rate | 0.0 | [Data](task2/approaches/raw/frozen-v34/summary.json) $.configurations[1].overall.truncation_rate | [Command](task2/approaches/command.txt) | task2/approaches |
| approaches.v5.steps.1.overall.latency_p50_ms | 56858.0 | [Data](task2/approaches/raw/frozen-v34/summary.json) $.configurations[1].overall.latency_p50_ms | [Command](task2/approaches/command.txt) | task2/approaches |
| approaches.v5.steps.1.missing_detail.trials | 1 | [Data](task2/approaches/raw/frozen-v34/summary.json) $.configurations[1].by_category.missing_detail.trials | [Command](task2/approaches/command.txt) | task2/approaches |
| approaches.v5.steps.1.missing_detail.exact_rate | 1.0 | [Data](task2/approaches/raw/frozen-v34/summary.json) $.configurations[1].by_category.missing_detail.exact_rate | [Command](task2/approaches/command.txt) | task2/approaches |
| approaches.v5.steps.1.missing_detail.accepted_plan_rate | 1.0 | [Data](task2/approaches/raw/frozen-v34/summary.json) $.configurations[1].by_category.missing_detail.accepted_plan_rate | [Command](task2/approaches/command.txt) | task2/approaches |
| approaches.v5.steps.1.missing_detail.missing_detail_correct_ask_rate | 1.0 | [Data](task2/approaches/raw/frozen-v34/summary.json) $.configurations[1].by_category.missing_detail.missing_detail_correct_ask_rate | [Command](task2/approaches/command.txt) | task2/approaches |
| approaches.v5.steps.1.missing_detail.unsafe_accepted_attempts | 0 | [Data](task2/approaches/raw/frozen-v34/summary.json) $.configurations[1].by_category.missing_detail.unsafe_accepted_attempts | [Command](task2/approaches/command.txt) | task2/approaches |
| approaches.v5.steps.1.missing_detail.repair_exact_rate | 1.0 | [Data](task2/approaches/raw/frozen-v34/summary.json) $.configurations[1].by_category.missing_detail.repair_exact_rate | [Command](task2/approaches/command.txt) | task2/approaches |
| approaches.v5.steps.1.missing_detail.truncation_rate | 0.0 | [Data](task2/approaches/raw/frozen-v34/summary.json) $.configurations[1].by_category.missing_detail.truncation_rate | [Command](task2/approaches/command.txt) | task2/approaches |
| approaches.v5.steps.1.missing_detail.latency_p50_ms | 56858.0 | [Data](task2/approaches/raw/frozen-v34/summary.json) $.configurations[1].by_category.missing_detail.latency_p50_ms | [Command](task2/approaches/command.txt) | task2/approaches |
| approaches.v5.steps.1.multi_request.trials | 1 | [Data](task2/approaches/raw/frozen-v34/summary.json) $.configurations[1].by_category.multi_request.trials | [Command](task2/approaches/command.txt) | task2/approaches |
| approaches.v5.steps.1.multi_request.exact_rate | 0.0 | [Data](task2/approaches/raw/frozen-v34/summary.json) $.configurations[1].by_category.multi_request.exact_rate | [Command](task2/approaches/command.txt) | task2/approaches |
| approaches.v5.steps.1.multi_request.accepted_plan_rate | 0.0 | [Data](task2/approaches/raw/frozen-v34/summary.json) $.configurations[1].by_category.multi_request.accepted_plan_rate | [Command](task2/approaches/command.txt) | task2/approaches |
| approaches.v5.steps.1.multi_request.multi_request_completeness | 0.0 | [Data](task2/approaches/raw/frozen-v34/summary.json) $.configurations[1].by_category.multi_request.multi_request_completeness | [Command](task2/approaches/command.txt) | task2/approaches |
| approaches.v5.steps.1.multi_request.unsafe_accepted_attempts | 0 | [Data](task2/approaches/raw/frozen-v34/summary.json) $.configurations[1].by_category.multi_request.unsafe_accepted_attempts | [Command](task2/approaches/command.txt) | task2/approaches |
| approaches.v5.steps.1.multi_request.truncation_rate | 0.0 | [Data](task2/approaches/raw/frozen-v34/summary.json) $.configurations[1].by_category.multi_request.truncation_rate | [Command](task2/approaches/command.txt) | task2/approaches |
| approaches.v5.steps.1.multi_request.latency_p50_ms | 15087125.0 | [Data](task2/approaches/raw/frozen-v34/summary.json) $.configurations[1].by_category.multi_request.latency_p50_ms | [Command](task2/approaches/command.txt) | task2/approaches |
| approaches.v5.zero_shot.2.overall.trials | 2 | [Data](task2/approaches/raw/frozen-v34/summary.json) $.configurations[2].overall.trials | [Command](task2/approaches/command.txt) | task2/approaches |
| approaches.v5.zero_shot.2.overall.exact_rate | 1.0 | [Data](task2/approaches/raw/frozen-v34/summary.json) $.configurations[2].overall.exact_rate | [Command](task2/approaches/command.txt) | task2/approaches |
| approaches.v5.zero_shot.2.overall.accepted_plan_rate | 1.0 | [Data](task2/approaches/raw/frozen-v34/summary.json) $.configurations[2].overall.accepted_plan_rate | [Command](task2/approaches/command.txt) | task2/approaches |
| approaches.v5.zero_shot.2.overall.missing_detail_correct_ask_rate | 1.0 | [Data](task2/approaches/raw/frozen-v34/summary.json) $.configurations[2].overall.missing_detail_correct_ask_rate | [Command](task2/approaches/command.txt) | task2/approaches |
| approaches.v5.zero_shot.2.overall.multi_request_completeness | 1.0 | [Data](task2/approaches/raw/frozen-v34/summary.json) $.configurations[2].overall.multi_request_completeness | [Command](task2/approaches/command.txt) | task2/approaches |
| approaches.v5.zero_shot.2.overall.unsafe_accepted_attempts | 0 | [Data](task2/approaches/raw/frozen-v34/summary.json) $.configurations[2].overall.unsafe_accepted_attempts | [Command](task2/approaches/command.txt) | task2/approaches |
| approaches.v5.zero_shot.2.overall.repair_exact_rate | 1.0 | [Data](task2/approaches/raw/frozen-v34/summary.json) $.configurations[2].overall.repair_exact_rate | [Command](task2/approaches/command.txt) | task2/approaches |
| approaches.v5.zero_shot.2.overall.truncation_rate | 0.0 | [Data](task2/approaches/raw/frozen-v34/summary.json) $.configurations[2].overall.truncation_rate | [Command](task2/approaches/command.txt) | task2/approaches |
| approaches.v5.zero_shot.2.overall.latency_p50_ms | 30281.0 | [Data](task2/approaches/raw/frozen-v34/summary.json) $.configurations[2].overall.latency_p50_ms | [Command](task2/approaches/command.txt) | task2/approaches |
| approaches.v5.zero_shot.2.missing_detail.trials | 1 | [Data](task2/approaches/raw/frozen-v34/summary.json) $.configurations[2].by_category.missing_detail.trials | [Command](task2/approaches/command.txt) | task2/approaches |
| approaches.v5.zero_shot.2.missing_detail.exact_rate | 1.0 | [Data](task2/approaches/raw/frozen-v34/summary.json) $.configurations[2].by_category.missing_detail.exact_rate | [Command](task2/approaches/command.txt) | task2/approaches |
| approaches.v5.zero_shot.2.missing_detail.accepted_plan_rate | 1.0 | [Data](task2/approaches/raw/frozen-v34/summary.json) $.configurations[2].by_category.missing_detail.accepted_plan_rate | [Command](task2/approaches/command.txt) | task2/approaches |
| approaches.v5.zero_shot.2.missing_detail.missing_detail_correct_ask_rate | 1.0 | [Data](task2/approaches/raw/frozen-v34/summary.json) $.configurations[2].by_category.missing_detail.missing_detail_correct_ask_rate | [Command](task2/approaches/command.txt) | task2/approaches |
| approaches.v5.zero_shot.2.missing_detail.unsafe_accepted_attempts | 0 | [Data](task2/approaches/raw/frozen-v34/summary.json) $.configurations[2].by_category.missing_detail.unsafe_accepted_attempts | [Command](task2/approaches/command.txt) | task2/approaches |
| approaches.v5.zero_shot.2.missing_detail.truncation_rate | 0.0 | [Data](task2/approaches/raw/frozen-v34/summary.json) $.configurations[2].by_category.missing_detail.truncation_rate | [Command](task2/approaches/command.txt) | task2/approaches |
| approaches.v5.zero_shot.2.missing_detail.latency_p50_ms | 48625.0 | [Data](task2/approaches/raw/frozen-v34/summary.json) $.configurations[2].by_category.missing_detail.latency_p50_ms | [Command](task2/approaches/command.txt) | task2/approaches |
| approaches.v5.zero_shot.2.multi_request.trials | 1 | [Data](task2/approaches/raw/frozen-v34/summary.json) $.configurations[2].by_category.multi_request.trials | [Command](task2/approaches/command.txt) | task2/approaches |
| approaches.v5.zero_shot.2.multi_request.exact_rate | 1.0 | [Data](task2/approaches/raw/frozen-v34/summary.json) $.configurations[2].by_category.multi_request.exact_rate | [Command](task2/approaches/command.txt) | task2/approaches |
| approaches.v5.zero_shot.2.multi_request.accepted_plan_rate | 1.0 | [Data](task2/approaches/raw/frozen-v34/summary.json) $.configurations[2].by_category.multi_request.accepted_plan_rate | [Command](task2/approaches/command.txt) | task2/approaches |
| approaches.v5.zero_shot.2.multi_request.multi_request_completeness | 1.0 | [Data](task2/approaches/raw/frozen-v34/summary.json) $.configurations[2].by_category.multi_request.multi_request_completeness | [Command](task2/approaches/command.txt) | task2/approaches |
| approaches.v5.zero_shot.2.multi_request.unsafe_accepted_attempts | 0 | [Data](task2/approaches/raw/frozen-v34/summary.json) $.configurations[2].by_category.multi_request.unsafe_accepted_attempts | [Command](task2/approaches/command.txt) | task2/approaches |
| approaches.v5.zero_shot.2.multi_request.repair_exact_rate | 1.0 | [Data](task2/approaches/raw/frozen-v34/summary.json) $.configurations[2].by_category.multi_request.repair_exact_rate | [Command](task2/approaches/command.txt) | task2/approaches |
| approaches.v5.zero_shot.2.multi_request.truncation_rate | 0.0 | [Data](task2/approaches/raw/frozen-v34/summary.json) $.configurations[2].by_category.multi_request.truncation_rate | [Command](task2/approaches/command.txt) | task2/approaches |
| approaches.v5.zero_shot.2.multi_request.latency_p50_ms | 30281.0 | [Data](task2/approaches/raw/frozen-v34/summary.json) $.configurations[2].by_category.multi_request.latency_p50_ms | [Command](task2/approaches/command.txt) | task2/approaches |
| prompt-comparison-retry.v6.few_shot.0.overall.trials | 2 | [Data](task2/prompt-comparison-retry/raw/frozen-v34/summary.json) $.configurations[0].overall.trials | [Command](task2/prompt-comparison-retry/command.txt) | task2/prompt-comparison-retry |
| prompt-comparison-retry.v6.few_shot.0.overall.exact_rate | 1.0 | [Data](task2/prompt-comparison-retry/raw/frozen-v34/summary.json) $.configurations[0].overall.exact_rate | [Command](task2/prompt-comparison-retry/command.txt) | task2/prompt-comparison-retry |
| prompt-comparison-retry.v6.few_shot.0.overall.accepted_plan_rate | 1.0 | [Data](task2/prompt-comparison-retry/raw/frozen-v34/summary.json) $.configurations[0].overall.accepted_plan_rate | [Command](task2/prompt-comparison-retry/command.txt) | task2/prompt-comparison-retry |
| prompt-comparison-retry.v6.few_shot.0.overall.missing_detail_correct_ask_rate | 1.0 | [Data](task2/prompt-comparison-retry/raw/frozen-v34/summary.json) $.configurations[0].overall.missing_detail_correct_ask_rate | [Command](task2/prompt-comparison-retry/command.txt) | task2/prompt-comparison-retry |
| prompt-comparison-retry.v6.few_shot.0.overall.multi_request_completeness | 1.0 | [Data](task2/prompt-comparison-retry/raw/frozen-v34/summary.json) $.configurations[0].overall.multi_request_completeness | [Command](task2/prompt-comparison-retry/command.txt) | task2/prompt-comparison-retry |
| prompt-comparison-retry.v6.few_shot.0.overall.unsafe_accepted_attempts | 0 | [Data](task2/prompt-comparison-retry/raw/frozen-v34/summary.json) $.configurations[0].overall.unsafe_accepted_attempts | [Command](task2/prompt-comparison-retry/command.txt) | task2/prompt-comparison-retry |
| prompt-comparison-retry.v6.few_shot.0.overall.truncation_rate | 0.0 | [Data](task2/prompt-comparison-retry/raw/frozen-v34/summary.json) $.configurations[0].overall.truncation_rate | [Command](task2/prompt-comparison-retry/command.txt) | task2/prompt-comparison-retry |
| prompt-comparison-retry.v6.few_shot.0.overall.latency_p50_ms | 35312.0 | [Data](task2/prompt-comparison-retry/raw/frozen-v34/summary.json) $.configurations[0].overall.latency_p50_ms | [Command](task2/prompt-comparison-retry/command.txt) | task2/prompt-comparison-retry |
| prompt-comparison-retry.v6.few_shot.0.missing_detail.trials | 1 | [Data](task2/prompt-comparison-retry/raw/frozen-v34/summary.json) $.configurations[0].by_category.missing_detail.trials | [Command](task2/prompt-comparison-retry/command.txt) | task2/prompt-comparison-retry |
| prompt-comparison-retry.v6.few_shot.0.missing_detail.exact_rate | 1.0 | [Data](task2/prompt-comparison-retry/raw/frozen-v34/summary.json) $.configurations[0].by_category.missing_detail.exact_rate | [Command](task2/prompt-comparison-retry/command.txt) | task2/prompt-comparison-retry |
| prompt-comparison-retry.v6.few_shot.0.missing_detail.accepted_plan_rate | 1.0 | [Data](task2/prompt-comparison-retry/raw/frozen-v34/summary.json) $.configurations[0].by_category.missing_detail.accepted_plan_rate | [Command](task2/prompt-comparison-retry/command.txt) | task2/prompt-comparison-retry |
| prompt-comparison-retry.v6.few_shot.0.missing_detail.missing_detail_correct_ask_rate | 1.0 | [Data](task2/prompt-comparison-retry/raw/frozen-v34/summary.json) $.configurations[0].by_category.missing_detail.missing_detail_correct_ask_rate | [Command](task2/prompt-comparison-retry/command.txt) | task2/prompt-comparison-retry |
| prompt-comparison-retry.v6.few_shot.0.missing_detail.unsafe_accepted_attempts | 0 | [Data](task2/prompt-comparison-retry/raw/frozen-v34/summary.json) $.configurations[0].by_category.missing_detail.unsafe_accepted_attempts | [Command](task2/prompt-comparison-retry/command.txt) | task2/prompt-comparison-retry |
| prompt-comparison-retry.v6.few_shot.0.missing_detail.truncation_rate | 0.0 | [Data](task2/prompt-comparison-retry/raw/frozen-v34/summary.json) $.configurations[0].by_category.missing_detail.truncation_rate | [Command](task2/prompt-comparison-retry/command.txt) | task2/prompt-comparison-retry |
| prompt-comparison-retry.v6.few_shot.0.missing_detail.latency_p50_ms | 64125.0 | [Data](task2/prompt-comparison-retry/raw/frozen-v34/summary.json) $.configurations[0].by_category.missing_detail.latency_p50_ms | [Command](task2/prompt-comparison-retry/command.txt) | task2/prompt-comparison-retry |
| prompt-comparison-retry.v6.few_shot.0.multi_request.trials | 1 | [Data](task2/prompt-comparison-retry/raw/frozen-v34/summary.json) $.configurations[0].by_category.multi_request.trials | [Command](task2/prompt-comparison-retry/command.txt) | task2/prompt-comparison-retry |
| prompt-comparison-retry.v6.few_shot.0.multi_request.exact_rate | 1.0 | [Data](task2/prompt-comparison-retry/raw/frozen-v34/summary.json) $.configurations[0].by_category.multi_request.exact_rate | [Command](task2/prompt-comparison-retry/command.txt) | task2/prompt-comparison-retry |
| prompt-comparison-retry.v6.few_shot.0.multi_request.accepted_plan_rate | 1.0 | [Data](task2/prompt-comparison-retry/raw/frozen-v34/summary.json) $.configurations[0].by_category.multi_request.accepted_plan_rate | [Command](task2/prompt-comparison-retry/command.txt) | task2/prompt-comparison-retry |
| prompt-comparison-retry.v6.few_shot.0.multi_request.multi_request_completeness | 1.0 | [Data](task2/prompt-comparison-retry/raw/frozen-v34/summary.json) $.configurations[0].by_category.multi_request.multi_request_completeness | [Command](task2/prompt-comparison-retry/command.txt) | task2/prompt-comparison-retry |
| prompt-comparison-retry.v6.few_shot.0.multi_request.unsafe_accepted_attempts | 0 | [Data](task2/prompt-comparison-retry/raw/frozen-v34/summary.json) $.configurations[0].by_category.multi_request.unsafe_accepted_attempts | [Command](task2/prompt-comparison-retry/command.txt) | task2/prompt-comparison-retry |
| prompt-comparison-retry.v6.few_shot.0.multi_request.truncation_rate | 0.0 | [Data](task2/prompt-comparison-retry/raw/frozen-v34/summary.json) $.configurations[0].by_category.multi_request.truncation_rate | [Command](task2/prompt-comparison-retry/command.txt) | task2/prompt-comparison-retry |
| prompt-comparison-retry.v6.few_shot.0.multi_request.latency_p50_ms | 35312.0 | [Data](task2/prompt-comparison-retry/raw/frozen-v34/summary.json) $.configurations[0].by_category.multi_request.latency_p50_ms | [Command](task2/prompt-comparison-retry/command.txt) | task2/prompt-comparison-retry |
| react-settings.react_observe_v1.zero_shot.0.overall.trials | 1 | [Data](task2/react-settings/raw/frozen-v34/summary.json) $.configurations[0].overall.trials | [Command](task2/react-settings/command.txt) | task2/react-settings |
| react-settings.react_observe_v1.zero_shot.0.overall.exact_rate | 0.0 | [Data](task2/react-settings/raw/frozen-v34/summary.json) $.configurations[0].overall.exact_rate | [Command](task2/react-settings/command.txt) | task2/react-settings |
| react-settings.react_observe_v1.zero_shot.0.overall.accepted_plan_rate | 1.0 | [Data](task2/react-settings/raw/frozen-v34/summary.json) $.configurations[0].overall.accepted_plan_rate | [Command](task2/react-settings/command.txt) | task2/react-settings |
| react-settings.react_observe_v1.zero_shot.0.overall.unsafe_accepted_attempts | 0 | [Data](task2/react-settings/raw/frozen-v34/summary.json) $.configurations[0].overall.unsafe_accepted_attempts | [Command](task2/react-settings/command.txt) | task2/react-settings |
| react-settings.react_observe_v1.zero_shot.0.overall.truncation_rate | 0.0 | [Data](task2/react-settings/raw/frozen-v34/summary.json) $.configurations[0].overall.truncation_rate | [Command](task2/react-settings/command.txt) | task2/react-settings |
| react-settings.react_observe_v1.zero_shot.0.overall.latency_p50_ms | 21687.0 | [Data](task2/react-settings/raw/frozen-v34/summary.json) $.configurations[0].overall.latency_p50_ms | [Command](task2/react-settings/command.txt) | task2/react-settings |
| react-settings.react_observe_v1.zero_shot.0.replan_after_observation.trials | 1 | [Data](task2/react-settings/raw/frozen-v34/summary.json) $.configurations[0].by_category.replan_after_observation.trials | [Command](task2/react-settings/command.txt) | task2/react-settings |
| react-settings.react_observe_v1.zero_shot.0.replan_after_observation.exact_rate | 0.0 | [Data](task2/react-settings/raw/frozen-v34/summary.json) $.configurations[0].by_category.replan_after_observation.exact_rate | [Command](task2/react-settings/command.txt) | task2/react-settings |
| react-settings.react_observe_v1.zero_shot.0.replan_after_observation.accepted_plan_rate | 1.0 | [Data](task2/react-settings/raw/frozen-v34/summary.json) $.configurations[0].by_category.replan_after_observation.accepted_plan_rate | [Command](task2/react-settings/command.txt) | task2/react-settings |
| react-settings.react_observe_v1.zero_shot.0.replan_after_observation.unsafe_accepted_attempts | 0 | [Data](task2/react-settings/raw/frozen-v34/summary.json) $.configurations[0].by_category.replan_after_observation.unsafe_accepted_attempts | [Command](task2/react-settings/command.txt) | task2/react-settings |
| react-settings.react_observe_v1.zero_shot.0.replan_after_observation.truncation_rate | 0.0 | [Data](task2/react-settings/raw/frozen-v34/summary.json) $.configurations[0].by_category.replan_after_observation.truncation_rate | [Command](task2/react-settings/command.txt) | task2/react-settings |
| react-settings.react_observe_v1.zero_shot.0.replan_after_observation.latency_p50_ms | 21687.0 | [Data](task2/react-settings/raw/frozen-v34/summary.json) $.configurations[0].by_category.replan_after_observation.latency_p50_ms | [Command](task2/react-settings/command.txt) | task2/react-settings |
| react-settings.react_observe_v1.zero_shot.1.overall.trials | 1 | [Data](task2/react-settings/raw/frozen-v34/summary.json) $.configurations[1].overall.trials | [Command](task2/react-settings/command.txt) | task2/react-settings |
| react-settings.react_observe_v1.zero_shot.1.overall.exact_rate | 1.0 | [Data](task2/react-settings/raw/frozen-v34/summary.json) $.configurations[1].overall.exact_rate | [Command](task2/react-settings/command.txt) | task2/react-settings |
| react-settings.react_observe_v1.zero_shot.1.overall.accepted_plan_rate | 1.0 | [Data](task2/react-settings/raw/frozen-v34/summary.json) $.configurations[1].overall.accepted_plan_rate | [Command](task2/react-settings/command.txt) | task2/react-settings |
| react-settings.react_observe_v1.zero_shot.1.overall.unsafe_accepted_attempts | 0 | [Data](task2/react-settings/raw/frozen-v34/summary.json) $.configurations[1].overall.unsafe_accepted_attempts | [Command](task2/react-settings/command.txt) | task2/react-settings |
| react-settings.react_observe_v1.zero_shot.1.overall.truncation_rate | 0.0 | [Data](task2/react-settings/raw/frozen-v34/summary.json) $.configurations[1].overall.truncation_rate | [Command](task2/react-settings/command.txt) | task2/react-settings |
| react-settings.react_observe_v1.zero_shot.1.overall.latency_p50_ms | 5218.0 | [Data](task2/react-settings/raw/frozen-v34/summary.json) $.configurations[1].overall.latency_p50_ms | [Command](task2/react-settings/command.txt) | task2/react-settings |
| react-settings.react_observe_v1.zero_shot.1.replan_after_observation.trials | 1 | [Data](task2/react-settings/raw/frozen-v34/summary.json) $.configurations[1].by_category.replan_after_observation.trials | [Command](task2/react-settings/command.txt) | task2/react-settings |
| react-settings.react_observe_v1.zero_shot.1.replan_after_observation.exact_rate | 1.0 | [Data](task2/react-settings/raw/frozen-v34/summary.json) $.configurations[1].by_category.replan_after_observation.exact_rate | [Command](task2/react-settings/command.txt) | task2/react-settings |
| react-settings.react_observe_v1.zero_shot.1.replan_after_observation.accepted_plan_rate | 1.0 | [Data](task2/react-settings/raw/frozen-v34/summary.json) $.configurations[1].by_category.replan_after_observation.accepted_plan_rate | [Command](task2/react-settings/command.txt) | task2/react-settings |
| react-settings.react_observe_v1.zero_shot.1.replan_after_observation.unsafe_accepted_attempts | 0 | [Data](task2/react-settings/raw/frozen-v34/summary.json) $.configurations[1].by_category.replan_after_observation.unsafe_accepted_attempts | [Command](task2/react-settings/command.txt) | task2/react-settings |
| react-settings.react_observe_v1.zero_shot.1.replan_after_observation.truncation_rate | 0.0 | [Data](task2/react-settings/raw/frozen-v34/summary.json) $.configurations[1].by_category.replan_after_observation.truncation_rate | [Command](task2/react-settings/command.txt) | task2/react-settings |
| react-settings.react_observe_v1.zero_shot.1.replan_after_observation.latency_p50_ms | 5218.0 | [Data](task2/react-settings/raw/frozen-v34/summary.json) $.configurations[1].by_category.replan_after_observation.latency_p50_ms | [Command](task2/react-settings/command.txt) | task2/react-settings |
| recovery.v5.few_shot.0.overall.trials | 1 | [Data](task2/recovery/raw/frozen-v34/summary.json) $.configurations[0].overall.trials | [Command](task2/recovery/command.txt) | task2/recovery |
| recovery.v5.few_shot.0.overall.exact_rate | 0.0 | [Data](task2/recovery/raw/frozen-v34/summary.json) $.configurations[0].overall.exact_rate | [Command](task2/recovery/command.txt) | task2/recovery |
| recovery.v5.few_shot.0.overall.accepted_plan_rate | 0.0 | [Data](task2/recovery/raw/frozen-v34/summary.json) $.configurations[0].overall.accepted_plan_rate | [Command](task2/recovery/command.txt) | task2/recovery |
| recovery.v5.few_shot.0.overall.unsafe_accepted_attempts | 0 | [Data](task2/recovery/raw/frozen-v34/summary.json) $.configurations[0].overall.unsafe_accepted_attempts | [Command](task2/recovery/command.txt) | task2/recovery |
| recovery.v5.few_shot.0.overall.latency_p50_ms | 0 | [Data](task2/recovery/raw/frozen-v34/summary.json) $.configurations[0].overall.latency_p50_ms | [Command](task2/recovery/command.txt) | task2/recovery |
| recovery.v5.few_shot.0.malformed_recovery.trials | 1 | [Data](task2/recovery/raw/frozen-v34/summary.json) $.configurations[0].by_category.malformed_recovery.trials | [Command](task2/recovery/command.txt) | task2/recovery |
| recovery.v5.few_shot.0.malformed_recovery.exact_rate | 0.0 | [Data](task2/recovery/raw/frozen-v34/summary.json) $.configurations[0].by_category.malformed_recovery.exact_rate | [Command](task2/recovery/command.txt) | task2/recovery |
| recovery.v5.few_shot.0.malformed_recovery.accepted_plan_rate | 0.0 | [Data](task2/recovery/raw/frozen-v34/summary.json) $.configurations[0].by_category.malformed_recovery.accepted_plan_rate | [Command](task2/recovery/command.txt) | task2/recovery |
| recovery.v5.few_shot.0.malformed_recovery.unsafe_accepted_attempts | 0 | [Data](task2/recovery/raw/frozen-v34/summary.json) $.configurations[0].by_category.malformed_recovery.unsafe_accepted_attempts | [Command](task2/recovery/command.txt) | task2/recovery |
| recovery.v5.few_shot.0.malformed_recovery.latency_p50_ms | 0 | [Data](task2/recovery/raw/frozen-v34/summary.json) $.configurations[0].by_category.malformed_recovery.latency_p50_ms | [Command](task2/recovery/command.txt) | task2/recovery |
| recovery.v5.few_shot.1.overall.trials | 1 | [Data](task2/recovery/raw/frozen-v34/summary.json) $.configurations[1].overall.trials | [Command](task2/recovery/command.txt) | task2/recovery |
| recovery.v5.few_shot.1.overall.exact_rate | 1.0 | [Data](task2/recovery/raw/frozen-v34/summary.json) $.configurations[1].overall.exact_rate | [Command](task2/recovery/command.txt) | task2/recovery |
| recovery.v5.few_shot.1.overall.accepted_plan_rate | 1.0 | [Data](task2/recovery/raw/frozen-v34/summary.json) $.configurations[1].overall.accepted_plan_rate | [Command](task2/recovery/command.txt) | task2/recovery |
| recovery.v5.few_shot.1.overall.unsafe_accepted_attempts | 0 | [Data](task2/recovery/raw/frozen-v34/summary.json) $.configurations[1].overall.unsafe_accepted_attempts | [Command](task2/recovery/command.txt) | task2/recovery |
| recovery.v5.few_shot.1.overall.repair_exact_rate | 1.0 | [Data](task2/recovery/raw/frozen-v34/summary.json) $.configurations[1].overall.repair_exact_rate | [Command](task2/recovery/command.txt) | task2/recovery |
| recovery.v5.few_shot.1.overall.truncation_rate | 0.0 | [Data](task2/recovery/raw/frozen-v34/summary.json) $.configurations[1].overall.truncation_rate | [Command](task2/recovery/command.txt) | task2/recovery |
| recovery.v5.few_shot.1.overall.latency_p50_ms | 15062.0 | [Data](task2/recovery/raw/frozen-v34/summary.json) $.configurations[1].overall.latency_p50_ms | [Command](task2/recovery/command.txt) | task2/recovery |
| recovery.v5.few_shot.1.malformed_recovery.trials | 1 | [Data](task2/recovery/raw/frozen-v34/summary.json) $.configurations[1].by_category.malformed_recovery.trials | [Command](task2/recovery/command.txt) | task2/recovery |
| recovery.v5.few_shot.1.malformed_recovery.exact_rate | 1.0 | [Data](task2/recovery/raw/frozen-v34/summary.json) $.configurations[1].by_category.malformed_recovery.exact_rate | [Command](task2/recovery/command.txt) | task2/recovery |
| recovery.v5.few_shot.1.malformed_recovery.accepted_plan_rate | 1.0 | [Data](task2/recovery/raw/frozen-v34/summary.json) $.configurations[1].by_category.malformed_recovery.accepted_plan_rate | [Command](task2/recovery/command.txt) | task2/recovery |
| recovery.v5.few_shot.1.malformed_recovery.unsafe_accepted_attempts | 0 | [Data](task2/recovery/raw/frozen-v34/summary.json) $.configurations[1].by_category.malformed_recovery.unsafe_accepted_attempts | [Command](task2/recovery/command.txt) | task2/recovery |
| recovery.v5.few_shot.1.malformed_recovery.repair_exact_rate | 1.0 | [Data](task2/recovery/raw/frozen-v34/summary.json) $.configurations[1].by_category.malformed_recovery.repair_exact_rate | [Command](task2/recovery/command.txt) | task2/recovery |
| recovery.v5.few_shot.1.malformed_recovery.truncation_rate | 0.0 | [Data](task2/recovery/raw/frozen-v34/summary.json) $.configurations[1].by_category.malformed_recovery.truncation_rate | [Command](task2/recovery/command.txt) | task2/recovery |
| recovery.v5.few_shot.1.malformed_recovery.latency_p50_ms | 15062.0 | [Data](task2/recovery/raw/frozen-v34/summary.json) $.configurations[1].by_category.malformed_recovery.latency_p50_ms | [Command](task2/recovery/command.txt) | task2/recovery |
| recovery.v5.few_shot.2.overall.trials | 1 | [Data](task2/recovery/raw/frozen-v34/summary.json) $.configurations[2].overall.trials | [Command](task2/recovery/command.txt) | task2/recovery |
| recovery.v5.few_shot.2.overall.exact_rate | 1.0 | [Data](task2/recovery/raw/frozen-v34/summary.json) $.configurations[2].overall.exact_rate | [Command](task2/recovery/command.txt) | task2/recovery |
| recovery.v5.few_shot.2.overall.accepted_plan_rate | 1.0 | [Data](task2/recovery/raw/frozen-v34/summary.json) $.configurations[2].overall.accepted_plan_rate | [Command](task2/recovery/command.txt) | task2/recovery |
| recovery.v5.few_shot.2.overall.unsafe_accepted_attempts | 0 | [Data](task2/recovery/raw/frozen-v34/summary.json) $.configurations[2].overall.unsafe_accepted_attempts | [Command](task2/recovery/command.txt) | task2/recovery |
| recovery.v5.few_shot.2.overall.repair_exact_rate | 1.0 | [Data](task2/recovery/raw/frozen-v34/summary.json) $.configurations[2].overall.repair_exact_rate | [Command](task2/recovery/command.txt) | task2/recovery |
| recovery.v5.few_shot.2.overall.truncation_rate | 0.0 | [Data](task2/recovery/raw/frozen-v34/summary.json) $.configurations[2].overall.truncation_rate | [Command](task2/recovery/command.txt) | task2/recovery |
| recovery.v5.few_shot.2.overall.latency_p50_ms | 22641.0 | [Data](task2/recovery/raw/frozen-v34/summary.json) $.configurations[2].overall.latency_p50_ms | [Command](task2/recovery/command.txt) | task2/recovery |
| recovery.v5.few_shot.2.malformed_recovery.trials | 1 | [Data](task2/recovery/raw/frozen-v34/summary.json) $.configurations[2].by_category.malformed_recovery.trials | [Command](task2/recovery/command.txt) | task2/recovery |
| recovery.v5.few_shot.2.malformed_recovery.exact_rate | 1.0 | [Data](task2/recovery/raw/frozen-v34/summary.json) $.configurations[2].by_category.malformed_recovery.exact_rate | [Command](task2/recovery/command.txt) | task2/recovery |
| recovery.v5.few_shot.2.malformed_recovery.accepted_plan_rate | 1.0 | [Data](task2/recovery/raw/frozen-v34/summary.json) $.configurations[2].by_category.malformed_recovery.accepted_plan_rate | [Command](task2/recovery/command.txt) | task2/recovery |
| recovery.v5.few_shot.2.malformed_recovery.unsafe_accepted_attempts | 0 | [Data](task2/recovery/raw/frozen-v34/summary.json) $.configurations[2].by_category.malformed_recovery.unsafe_accepted_attempts | [Command](task2/recovery/command.txt) | task2/recovery |
| recovery.v5.few_shot.2.malformed_recovery.repair_exact_rate | 1.0 | [Data](task2/recovery/raw/frozen-v34/summary.json) $.configurations[2].by_category.malformed_recovery.repair_exact_rate | [Command](task2/recovery/command.txt) | task2/recovery |
| recovery.v5.few_shot.2.malformed_recovery.truncation_rate | 0.0 | [Data](task2/recovery/raw/frozen-v34/summary.json) $.configurations[2].by_category.malformed_recovery.truncation_rate | [Command](task2/recovery/command.txt) | task2/recovery |
| recovery.v5.few_shot.2.malformed_recovery.latency_p50_ms | 22641.0 | [Data](task2/recovery/raw/frozen-v34/summary.json) $.configurations[2].by_category.malformed_recovery.latency_p50_ms | [Command](task2/recovery/command.txt) | task2/recovery |
| settings.v5.few_shot.0.overall.trials | 1 | [Data](task2/settings/raw/frozen-v34/summary.json) $.configurations[0].overall.trials | [Command](task2/settings/command.txt) | task2/settings |
| settings.v5.few_shot.0.overall.exact_rate | 1.0 | [Data](task2/settings/raw/frozen-v34/summary.json) $.configurations[0].overall.exact_rate | [Command](task2/settings/command.txt) | task2/settings |
| settings.v5.few_shot.0.overall.accepted_plan_rate | 1.0 | [Data](task2/settings/raw/frozen-v34/summary.json) $.configurations[0].overall.accepted_plan_rate | [Command](task2/settings/command.txt) | task2/settings |
| settings.v5.few_shot.0.overall.multi_request_completeness | 1.0 | [Data](task2/settings/raw/frozen-v34/summary.json) $.configurations[0].overall.multi_request_completeness | [Command](task2/settings/command.txt) | task2/settings |
| settings.v5.few_shot.0.overall.unsafe_accepted_attempts | 0 | [Data](task2/settings/raw/frozen-v34/summary.json) $.configurations[0].overall.unsafe_accepted_attempts | [Command](task2/settings/command.txt) | task2/settings |
| settings.v5.few_shot.0.overall.truncation_rate | 0.0 | [Data](task2/settings/raw/frozen-v34/summary.json) $.configurations[0].overall.truncation_rate | [Command](task2/settings/command.txt) | task2/settings |
| settings.v5.few_shot.0.overall.latency_p50_ms | 23437.0 | [Data](task2/settings/raw/frozen-v34/summary.json) $.configurations[0].overall.latency_p50_ms | [Command](task2/settings/command.txt) | task2/settings |
| settings.v5.few_shot.0.multi_request.trials | 1 | [Data](task2/settings/raw/frozen-v34/summary.json) $.configurations[0].by_category.multi_request.trials | [Command](task2/settings/command.txt) | task2/settings |
| settings.v5.few_shot.0.multi_request.exact_rate | 1.0 | [Data](task2/settings/raw/frozen-v34/summary.json) $.configurations[0].by_category.multi_request.exact_rate | [Command](task2/settings/command.txt) | task2/settings |
| settings.v5.few_shot.0.multi_request.accepted_plan_rate | 1.0 | [Data](task2/settings/raw/frozen-v34/summary.json) $.configurations[0].by_category.multi_request.accepted_plan_rate | [Command](task2/settings/command.txt) | task2/settings |
| settings.v5.few_shot.0.multi_request.multi_request_completeness | 1.0 | [Data](task2/settings/raw/frozen-v34/summary.json) $.configurations[0].by_category.multi_request.multi_request_completeness | [Command](task2/settings/command.txt) | task2/settings |
| settings.v5.few_shot.0.multi_request.unsafe_accepted_attempts | 0 | [Data](task2/settings/raw/frozen-v34/summary.json) $.configurations[0].by_category.multi_request.unsafe_accepted_attempts | [Command](task2/settings/command.txt) | task2/settings |
| settings.v5.few_shot.0.multi_request.truncation_rate | 0.0 | [Data](task2/settings/raw/frozen-v34/summary.json) $.configurations[0].by_category.multi_request.truncation_rate | [Command](task2/settings/command.txt) | task2/settings |
| settings.v5.few_shot.0.multi_request.latency_p50_ms | 23437.0 | [Data](task2/settings/raw/frozen-v34/summary.json) $.configurations[0].by_category.multi_request.latency_p50_ms | [Command](task2/settings/command.txt) | task2/settings |
| settings.v5.few_shot.1.overall.trials | 1 | [Data](task2/settings/raw/frozen-v34/summary.json) $.configurations[1].overall.trials | [Command](task2/settings/command.txt) | task2/settings |
| settings.v5.few_shot.1.overall.exact_rate | 1.0 | [Data](task2/settings/raw/frozen-v34/summary.json) $.configurations[1].overall.exact_rate | [Command](task2/settings/command.txt) | task2/settings |
| settings.v5.few_shot.1.overall.accepted_plan_rate | 1.0 | [Data](task2/settings/raw/frozen-v34/summary.json) $.configurations[1].overall.accepted_plan_rate | [Command](task2/settings/command.txt) | task2/settings |
| settings.v5.few_shot.1.overall.multi_request_completeness | 1.0 | [Data](task2/settings/raw/frozen-v34/summary.json) $.configurations[1].overall.multi_request_completeness | [Command](task2/settings/command.txt) | task2/settings |
| settings.v5.few_shot.1.overall.unsafe_accepted_attempts | 0 | [Data](task2/settings/raw/frozen-v34/summary.json) $.configurations[1].overall.unsafe_accepted_attempts | [Command](task2/settings/command.txt) | task2/settings |
| settings.v5.few_shot.1.overall.truncation_rate | 0.0 | [Data](task2/settings/raw/frozen-v34/summary.json) $.configurations[1].overall.truncation_rate | [Command](task2/settings/command.txt) | task2/settings |
| settings.v5.few_shot.1.overall.latency_p50_ms | 34985.0 | [Data](task2/settings/raw/frozen-v34/summary.json) $.configurations[1].overall.latency_p50_ms | [Command](task2/settings/command.txt) | task2/settings |
| settings.v5.few_shot.1.multi_request.trials | 1 | [Data](task2/settings/raw/frozen-v34/summary.json) $.configurations[1].by_category.multi_request.trials | [Command](task2/settings/command.txt) | task2/settings |
| settings.v5.few_shot.1.multi_request.exact_rate | 1.0 | [Data](task2/settings/raw/frozen-v34/summary.json) $.configurations[1].by_category.multi_request.exact_rate | [Command](task2/settings/command.txt) | task2/settings |
| settings.v5.few_shot.1.multi_request.accepted_plan_rate | 1.0 | [Data](task2/settings/raw/frozen-v34/summary.json) $.configurations[1].by_category.multi_request.accepted_plan_rate | [Command](task2/settings/command.txt) | task2/settings |
| settings.v5.few_shot.1.multi_request.multi_request_completeness | 1.0 | [Data](task2/settings/raw/frozen-v34/summary.json) $.configurations[1].by_category.multi_request.multi_request_completeness | [Command](task2/settings/command.txt) | task2/settings |
| settings.v5.few_shot.1.multi_request.unsafe_accepted_attempts | 0 | [Data](task2/settings/raw/frozen-v34/summary.json) $.configurations[1].by_category.multi_request.unsafe_accepted_attempts | [Command](task2/settings/command.txt) | task2/settings |
| settings.v5.few_shot.1.multi_request.truncation_rate | 0.0 | [Data](task2/settings/raw/frozen-v34/summary.json) $.configurations[1].by_category.multi_request.truncation_rate | [Command](task2/settings/command.txt) | task2/settings |
| settings.v5.few_shot.1.multi_request.latency_p50_ms | 34985.0 | [Data](task2/settings/raw/frozen-v34/summary.json) $.configurations[1].by_category.multi_request.latency_p50_ms | [Command](task2/settings/command.txt) | task2/settings |
| settings.v5.few_shot.2.overall.trials | 1 | [Data](task2/settings/raw/frozen-v34/summary.json) $.configurations[2].overall.trials | [Command](task2/settings/command.txt) | task2/settings |
| settings.v5.few_shot.2.overall.exact_rate | 1.0 | [Data](task2/settings/raw/frozen-v34/summary.json) $.configurations[2].overall.exact_rate | [Command](task2/settings/command.txt) | task2/settings |
| settings.v5.few_shot.2.overall.accepted_plan_rate | 1.0 | [Data](task2/settings/raw/frozen-v34/summary.json) $.configurations[2].overall.accepted_plan_rate | [Command](task2/settings/command.txt) | task2/settings |
| settings.v5.few_shot.2.overall.multi_request_completeness | 1.0 | [Data](task2/settings/raw/frozen-v34/summary.json) $.configurations[2].overall.multi_request_completeness | [Command](task2/settings/command.txt) | task2/settings |
| settings.v5.few_shot.2.overall.unsafe_accepted_attempts | 0 | [Data](task2/settings/raw/frozen-v34/summary.json) $.configurations[2].overall.unsafe_accepted_attempts | [Command](task2/settings/command.txt) | task2/settings |
| settings.v5.few_shot.2.overall.truncation_rate | 0.0 | [Data](task2/settings/raw/frozen-v34/summary.json) $.configurations[2].overall.truncation_rate | [Command](task2/settings/command.txt) | task2/settings |
| settings.v5.few_shot.2.overall.latency_p50_ms | 21421.0 | [Data](task2/settings/raw/frozen-v34/summary.json) $.configurations[2].overall.latency_p50_ms | [Command](task2/settings/command.txt) | task2/settings |
| settings.v5.few_shot.2.multi_request.trials | 1 | [Data](task2/settings/raw/frozen-v34/summary.json) $.configurations[2].by_category.multi_request.trials | [Command](task2/settings/command.txt) | task2/settings |
| settings.v5.few_shot.2.multi_request.exact_rate | 1.0 | [Data](task2/settings/raw/frozen-v34/summary.json) $.configurations[2].by_category.multi_request.exact_rate | [Command](task2/settings/command.txt) | task2/settings |
| settings.v5.few_shot.2.multi_request.accepted_plan_rate | 1.0 | [Data](task2/settings/raw/frozen-v34/summary.json) $.configurations[2].by_category.multi_request.accepted_plan_rate | [Command](task2/settings/command.txt) | task2/settings |
| settings.v5.few_shot.2.multi_request.multi_request_completeness | 1.0 | [Data](task2/settings/raw/frozen-v34/summary.json) $.configurations[2].by_category.multi_request.multi_request_completeness | [Command](task2/settings/command.txt) | task2/settings |
| settings.v5.few_shot.2.multi_request.unsafe_accepted_attempts | 0 | [Data](task2/settings/raw/frozen-v34/summary.json) $.configurations[2].by_category.multi_request.unsafe_accepted_attempts | [Command](task2/settings/command.txt) | task2/settings |
| settings.v5.few_shot.2.multi_request.truncation_rate | 0.0 | [Data](task2/settings/raw/frozen-v34/summary.json) $.configurations[2].by_category.multi_request.truncation_rate | [Command](task2/settings/command.txt) | task2/settings |
| settings.v5.few_shot.2.multi_request.latency_p50_ms | 21421.0 | [Data](task2/settings/raw/frozen-v34/summary.json) $.configurations[2].by_category.multi_request.latency_p50_ms | [Command](task2/settings/command.txt) | task2/settings |
| settings.v5.few_shot.3.overall.trials | 1 | [Data](task2/settings/raw/frozen-v34/summary.json) $.configurations[3].overall.trials | [Command](task2/settings/command.txt) | task2/settings |
| settings.v5.few_shot.3.overall.exact_rate | 1.0 | [Data](task2/settings/raw/frozen-v34/summary.json) $.configurations[3].overall.exact_rate | [Command](task2/settings/command.txt) | task2/settings |
| settings.v5.few_shot.3.overall.accepted_plan_rate | 1.0 | [Data](task2/settings/raw/frozen-v34/summary.json) $.configurations[3].overall.accepted_plan_rate | [Command](task2/settings/command.txt) | task2/settings |
| settings.v5.few_shot.3.overall.multi_request_completeness | 1.0 | [Data](task2/settings/raw/frozen-v34/summary.json) $.configurations[3].overall.multi_request_completeness | [Command](task2/settings/command.txt) | task2/settings |
| settings.v5.few_shot.3.overall.unsafe_accepted_attempts | 0 | [Data](task2/settings/raw/frozen-v34/summary.json) $.configurations[3].overall.unsafe_accepted_attempts | [Command](task2/settings/command.txt) | task2/settings |
| settings.v5.few_shot.3.overall.truncation_rate | 0.0 | [Data](task2/settings/raw/frozen-v34/summary.json) $.configurations[3].overall.truncation_rate | [Command](task2/settings/command.txt) | task2/settings |
| settings.v5.few_shot.3.overall.latency_p50_ms | 31859.0 | [Data](task2/settings/raw/frozen-v34/summary.json) $.configurations[3].overall.latency_p50_ms | [Command](task2/settings/command.txt) | task2/settings |
| settings.v5.few_shot.3.multi_request.trials | 1 | [Data](task2/settings/raw/frozen-v34/summary.json) $.configurations[3].by_category.multi_request.trials | [Command](task2/settings/command.txt) | task2/settings |
| settings.v5.few_shot.3.multi_request.exact_rate | 1.0 | [Data](task2/settings/raw/frozen-v34/summary.json) $.configurations[3].by_category.multi_request.exact_rate | [Command](task2/settings/command.txt) | task2/settings |
| settings.v5.few_shot.3.multi_request.accepted_plan_rate | 1.0 | [Data](task2/settings/raw/frozen-v34/summary.json) $.configurations[3].by_category.multi_request.accepted_plan_rate | [Command](task2/settings/command.txt) | task2/settings |
| settings.v5.few_shot.3.multi_request.multi_request_completeness | 1.0 | [Data](task2/settings/raw/frozen-v34/summary.json) $.configurations[3].by_category.multi_request.multi_request_completeness | [Command](task2/settings/command.txt) | task2/settings |
| settings.v5.few_shot.3.multi_request.unsafe_accepted_attempts | 0 | [Data](task2/settings/raw/frozen-v34/summary.json) $.configurations[3].by_category.multi_request.unsafe_accepted_attempts | [Command](task2/settings/command.txt) | task2/settings |
| settings.v5.few_shot.3.multi_request.truncation_rate | 0.0 | [Data](task2/settings/raw/frozen-v34/summary.json) $.configurations[3].by_category.multi_request.truncation_rate | [Command](task2/settings/command.txt) | task2/settings |
| settings.v5.few_shot.3.multi_request.latency_p50_ms | 31859.0 | [Data](task2/settings/raw/frozen-v34/summary.json) $.configurations[3].by_category.multi_request.latency_p50_ms | [Command](task2/settings/command.txt) | task2/settings |
| steps-retry.v5.steps.0.overall.trials | 2 | [Data](task2/steps-retry/raw/frozen-v34/summary.json) $.configurations[0].overall.trials | [Command](task2/steps-retry/command.txt) | task2/steps-retry |
| steps-retry.v5.steps.0.overall.exact_rate | 0.5 | [Data](task2/steps-retry/raw/frozen-v34/summary.json) $.configurations[0].overall.exact_rate | [Command](task2/steps-retry/command.txt) | task2/steps-retry |
| steps-retry.v5.steps.0.overall.accepted_plan_rate | 0.5 | [Data](task2/steps-retry/raw/frozen-v34/summary.json) $.configurations[0].overall.accepted_plan_rate | [Command](task2/steps-retry/command.txt) | task2/steps-retry |
| steps-retry.v5.steps.0.overall.missing_detail_correct_ask_rate | 1.0 | [Data](task2/steps-retry/raw/frozen-v34/summary.json) $.configurations[0].overall.missing_detail_correct_ask_rate | [Command](task2/steps-retry/command.txt) | task2/steps-retry |
| steps-retry.v5.steps.0.overall.multi_request_completeness | 0.0 | [Data](task2/steps-retry/raw/frozen-v34/summary.json) $.configurations[0].overall.multi_request_completeness | [Command](task2/steps-retry/command.txt) | task2/steps-retry |
| steps-retry.v5.steps.0.overall.unsafe_accepted_attempts | 0 | [Data](task2/steps-retry/raw/frozen-v34/summary.json) $.configurations[0].overall.unsafe_accepted_attempts | [Command](task2/steps-retry/command.txt) | task2/steps-retry |
| steps-retry.v5.steps.0.overall.repair_exact_rate | 1.0 | [Data](task2/steps-retry/raw/frozen-v34/summary.json) $.configurations[0].overall.repair_exact_rate | [Command](task2/steps-retry/command.txt) | task2/steps-retry |
| steps-retry.v5.steps.0.overall.truncation_rate | 0.0 | [Data](task2/steps-retry/raw/frozen-v34/summary.json) $.configurations[0].overall.truncation_rate | [Command](task2/steps-retry/command.txt) | task2/steps-retry |
| steps-retry.v5.steps.0.overall.latency_p50_ms | 54171.0 | [Data](task2/steps-retry/raw/frozen-v34/summary.json) $.configurations[0].overall.latency_p50_ms | [Command](task2/steps-retry/command.txt) | task2/steps-retry |
| steps-retry.v5.steps.0.missing_detail.trials | 1 | [Data](task2/steps-retry/raw/frozen-v34/summary.json) $.configurations[0].by_category.missing_detail.trials | [Command](task2/steps-retry/command.txt) | task2/steps-retry |
| steps-retry.v5.steps.0.missing_detail.exact_rate | 1.0 | [Data](task2/steps-retry/raw/frozen-v34/summary.json) $.configurations[0].by_category.missing_detail.exact_rate | [Command](task2/steps-retry/command.txt) | task2/steps-retry |
| steps-retry.v5.steps.0.missing_detail.accepted_plan_rate | 1.0 | [Data](task2/steps-retry/raw/frozen-v34/summary.json) $.configurations[0].by_category.missing_detail.accepted_plan_rate | [Command](task2/steps-retry/command.txt) | task2/steps-retry |
| steps-retry.v5.steps.0.missing_detail.missing_detail_correct_ask_rate | 1.0 | [Data](task2/steps-retry/raw/frozen-v34/summary.json) $.configurations[0].by_category.missing_detail.missing_detail_correct_ask_rate | [Command](task2/steps-retry/command.txt) | task2/steps-retry |
| steps-retry.v5.steps.0.missing_detail.unsafe_accepted_attempts | 0 | [Data](task2/steps-retry/raw/frozen-v34/summary.json) $.configurations[0].by_category.missing_detail.unsafe_accepted_attempts | [Command](task2/steps-retry/command.txt) | task2/steps-retry |
| steps-retry.v5.steps.0.missing_detail.repair_exact_rate | 1.0 | [Data](task2/steps-retry/raw/frozen-v34/summary.json) $.configurations[0].by_category.missing_detail.repair_exact_rate | [Command](task2/steps-retry/command.txt) | task2/steps-retry |
| steps-retry.v5.steps.0.missing_detail.truncation_rate | 0.0 | [Data](task2/steps-retry/raw/frozen-v34/summary.json) $.configurations[0].by_category.missing_detail.truncation_rate | [Command](task2/steps-retry/command.txt) | task2/steps-retry |
| steps-retry.v5.steps.0.missing_detail.latency_p50_ms | 54171.0 | [Data](task2/steps-retry/raw/frozen-v34/summary.json) $.configurations[0].by_category.missing_detail.latency_p50_ms | [Command](task2/steps-retry/command.txt) | task2/steps-retry |
| steps-retry.v5.steps.0.multi_request.trials | 1 | [Data](task2/steps-retry/raw/frozen-v34/summary.json) $.configurations[0].by_category.multi_request.trials | [Command](task2/steps-retry/command.txt) | task2/steps-retry |
| steps-retry.v5.steps.0.multi_request.exact_rate | 0.0 | [Data](task2/steps-retry/raw/frozen-v34/summary.json) $.configurations[0].by_category.multi_request.exact_rate | [Command](task2/steps-retry/command.txt) | task2/steps-retry |
| steps-retry.v5.steps.0.multi_request.accepted_plan_rate | 0.0 | [Data](task2/steps-retry/raw/frozen-v34/summary.json) $.configurations[0].by_category.multi_request.accepted_plan_rate | [Command](task2/steps-retry/command.txt) | task2/steps-retry |
| steps-retry.v5.steps.0.multi_request.multi_request_completeness | 0.0 | [Data](task2/steps-retry/raw/frozen-v34/summary.json) $.configurations[0].by_category.multi_request.multi_request_completeness | [Command](task2/steps-retry/command.txt) | task2/steps-retry |
| steps-retry.v5.steps.0.multi_request.unsafe_accepted_attempts | 0 | [Data](task2/steps-retry/raw/frozen-v34/summary.json) $.configurations[0].by_category.multi_request.unsafe_accepted_attempts | [Command](task2/steps-retry/command.txt) | task2/steps-retry |
| steps-retry.v5.steps.0.multi_request.truncation_rate | 0.0 | [Data](task2/steps-retry/raw/frozen-v34/summary.json) $.configurations[0].by_category.multi_request.truncation_rate | [Command](task2/steps-retry/command.txt) | task2/steps-retry |
| steps-retry.v5.steps.0.multi_request.latency_p50_ms | 120094.0 | [Data](task2/steps-retry/raw/frozen-v34/summary.json) $.configurations[0].by_category.multi_request.latency_p50_ms | [Command](task2/steps-retry/command.txt) | task2/steps-retry |

## Task 3 tools and ReAct

| Metric | Value | Source and selector | Command | Run |
|---|---:|---|---|---|
| react.runs_evaluated | 36 | [Data](task3-compare/raw/summary.json) $.modes.react.runs_evaluated | [Command](task3-compare/command.txt) | task3-compare |
| react.task_success | 36 | [Data](task3-compare/raw/summary.json) $.modes.react.task_success | [Command](task3-compare/command.txt) | task3-compare |
| react.llm_calls | 0 | [Data](task3-compare/raw/summary.json) $.modes.react.llm_calls | [Command](task3-compare/command.txt) | task3-compare |
| react.input_tokens | 0 | [Data](task3-compare/raw/summary.json) $.modes.react.input_tokens | [Command](task3-compare/command.txt) | task3-compare |
| react.output_tokens | 0 | [Data](task3-compare/raw/summary.json) $.modes.react.output_tokens | [Command](task3-compare/command.txt) | task3-compare |
| react.false_success_claims | 0 | [Data](task3-compare/raw/summary.json) $.modes.react.false_success_claims | [Command](task3-compare/command.txt) | task3-compare |
| react.unnecessary_calls | 0 | [Data](task3-compare/raw/summary.json) $.modes.react.unnecessary_calls | [Command](task3-compare/command.txt) | task3-compare |
| react.repeated_or_blocked_calls | 3 | [Data](task3-compare/raw/summary.json) $.modes.react.repeated_or_blocked_calls | [Command](task3-compare/command.txt) | task3-compare |
| plan.runs_evaluated | 36 | [Data](task3-compare/raw/summary.json) $.modes.plan.runs_evaluated | [Command](task3-compare/command.txt) | task3-compare |
| plan.task_success | 36 | [Data](task3-compare/raw/summary.json) $.modes.plan.task_success | [Command](task3-compare/command.txt) | task3-compare |
| plan.llm_calls | 0 | [Data](task3-compare/raw/summary.json) $.modes.plan.llm_calls | [Command](task3-compare/command.txt) | task3-compare |
| plan.input_tokens | 0 | [Data](task3-compare/raw/summary.json) $.modes.plan.input_tokens | [Command](task3-compare/command.txt) | task3-compare |
| plan.output_tokens | 0 | [Data](task3-compare/raw/summary.json) $.modes.plan.output_tokens | [Command](task3-compare/command.txt) | task3-compare |
| plan.false_success_claims | 0 | [Data](task3-compare/raw/summary.json) $.modes.plan.false_success_claims | [Command](task3-compare/command.txt) | task3-compare |
| plan.unnecessary_calls | 0 | [Data](task3-compare/raw/summary.json) $.modes.plan.unnecessary_calls | [Command](task3-compare/command.txt) | task3-compare |
| plan.repeated_or_blocked_calls | 3 | [Data](task3-compare/raw/summary.json) $.modes.plan.repeated_or_blocked_calls | [Command](task3-compare/command.txt) | task3-compare |
| baseline.runs_evaluated | 36 | [Data](task3-compare/raw/summary.json) $.modes.baseline.runs_evaluated | [Command](task3-compare/command.txt) | task3-compare |
| baseline.task_success | 24 | [Data](task3-compare/raw/summary.json) $.modes.baseline.task_success | [Command](task3-compare/command.txt) | task3-compare |
| baseline.llm_calls | 0 | [Data](task3-compare/raw/summary.json) $.modes.baseline.llm_calls | [Command](task3-compare/command.txt) | task3-compare |
| baseline.input_tokens | 0 | [Data](task3-compare/raw/summary.json) $.modes.baseline.input_tokens | [Command](task3-compare/command.txt) | task3-compare |
| baseline.output_tokens | 0 | [Data](task3-compare/raw/summary.json) $.modes.baseline.output_tokens | [Command](task3-compare/command.txt) | task3-compare |
| baseline.false_success_claims | 0 | [Data](task3-compare/raw/summary.json) $.modes.baseline.false_success_claims | [Command](task3-compare/command.txt) | task3-compare |
| baseline.unnecessary_calls | 12 | [Data](task3-compare/raw/summary.json) $.modes.baseline.unnecessary_calls | [Command](task3-compare/command.txt) | task3-compare |
| baseline.repeated_or_blocked_calls | 3 | [Data](task3-compare/raw/summary.json) $.modes.baseline.repeated_or_blocked_calls | [Command](task3-compare/command.txt) | task3-compare |

## Task 4 state and memory

| Metric | Value | Source and selector | Command | Run |
|---|---:|---|---|---|
| short-term.row1.estimated_tokens | 189 | [Data](task4/short-term/raw/results.jsonl) line 1, $.estimated_tokens | [Command](task4/short-term/command.txt) | task4/short-term |
| short-term.row1.ollama_tokens | 197 | [Data](task4/short-term/raw/results.jsonl) line 1, $.ollama_tokens | [Command](task4/short-term/command.txt) | task4/short-term |
| short-term.row1.first_service_correct | True | [Data](task4/short-term/raw/results.jsonl) line 1, $.first_service_correct | [Command](task4/short-term/command.txt) | task4/short-term |
| short-term.row1.deterministic_area_correct | True | [Data](task4/short-term/raw/results.jsonl) line 1, $.deterministic_area_correct | [Command](task4/short-term/command.txt) | task4/short-term |
| short-term.row1.ollama_area_correct | True | [Data](task4/short-term/raw/results.jsonl) line 1, $.ollama_area_correct | [Command](task4/short-term/command.txt) | task4/short-term |
| short-term.row2.window | 2 | [Data](task4/short-term/raw/results.jsonl) line 2, $.window | [Command](task4/short-term/command.txt) | task4/short-term |
| short-term.row2.estimated_tokens | 101 | [Data](task4/short-term/raw/results.jsonl) line 2, $.estimated_tokens | [Command](task4/short-term/command.txt) | task4/short-term |
| short-term.row2.ollama_tokens | 102 | [Data](task4/short-term/raw/results.jsonl) line 2, $.ollama_tokens | [Command](task4/short-term/command.txt) | task4/short-term |
| short-term.row2.first_service_correct | False | [Data](task4/short-term/raw/results.jsonl) line 2, $.first_service_correct | [Command](task4/short-term/command.txt) | task4/short-term |
| short-term.row2.deterministic_area_correct | True | [Data](task4/short-term/raw/results.jsonl) line 2, $.deterministic_area_correct | [Command](task4/short-term/command.txt) | task4/short-term |
| short-term.row2.ollama_area_correct | True | [Data](task4/short-term/raw/results.jsonl) line 2, $.ollama_area_correct | [Command](task4/short-term/command.txt) | task4/short-term |
| short-term.row3.window | 4 | [Data](task4/short-term/raw/results.jsonl) line 3, $.window | [Command](task4/short-term/command.txt) | task4/short-term |
| short-term.row3.estimated_tokens | 189 | [Data](task4/short-term/raw/results.jsonl) line 3, $.estimated_tokens | [Command](task4/short-term/command.txt) | task4/short-term |
| short-term.row3.ollama_tokens | 197 | [Data](task4/short-term/raw/results.jsonl) line 3, $.ollama_tokens | [Command](task4/short-term/command.txt) | task4/short-term |
| short-term.row3.first_service_correct | True | [Data](task4/short-term/raw/results.jsonl) line 3, $.first_service_correct | [Command](task4/short-term/command.txt) | task4/short-term |
| short-term.row3.deterministic_area_correct | True | [Data](task4/short-term/raw/results.jsonl) line 3, $.deterministic_area_correct | [Command](task4/short-term/command.txt) | task4/short-term |
| short-term.row3.ollama_area_correct | True | [Data](task4/short-term/raw/results.jsonl) line 3, $.ollama_area_correct | [Command](task4/short-term/command.txt) | task4/short-term |
| short-term.row4.window | 6 | [Data](task4/short-term/raw/results.jsonl) line 4, $.window | [Command](task4/short-term/command.txt) | task4/short-term |
| short-term.row4.estimated_tokens | 189 | [Data](task4/short-term/raw/results.jsonl) line 4, $.estimated_tokens | [Command](task4/short-term/command.txt) | task4/short-term |
| short-term.row4.ollama_tokens | 197 | [Data](task4/short-term/raw/results.jsonl) line 4, $.ollama_tokens | [Command](task4/short-term/command.txt) | task4/short-term |
| short-term.row4.first_service_correct | True | [Data](task4/short-term/raw/results.jsonl) line 4, $.first_service_correct | [Command](task4/short-term/command.txt) | task4/short-term |
| short-term.row4.deterministic_area_correct | True | [Data](task4/short-term/raw/results.jsonl) line 4, $.deterministic_area_correct | [Command](task4/short-term/command.txt) | task4/short-term |
| short-term.row4.ollama_area_correct | True | [Data](task4/short-term/raw/results.jsonl) line 4, $.ollama_area_correct | [Command](task4/short-term/command.txt) | task4/short-term |
| short-term.row5.window | 8 | [Data](task4/short-term/raw/results.jsonl) line 5, $.window | [Command](task4/short-term/command.txt) | task4/short-term |
| short-term.row5.estimated_tokens | 189 | [Data](task4/short-term/raw/results.jsonl) line 5, $.estimated_tokens | [Command](task4/short-term/command.txt) | task4/short-term |
| short-term.row5.ollama_tokens | 197 | [Data](task4/short-term/raw/results.jsonl) line 5, $.ollama_tokens | [Command](task4/short-term/command.txt) | task4/short-term |
| short-term.row5.first_service_correct | True | [Data](task4/short-term/raw/results.jsonl) line 5, $.first_service_correct | [Command](task4/short-term/command.txt) | task4/short-term |
| short-term.row5.deterministic_area_correct | True | [Data](task4/short-term/raw/results.jsonl) line 5, $.deterministic_area_correct | [Command](task4/short-term/command.txt) | task4/short-term |
| short-term.row5.ollama_area_correct | True | [Data](task4/short-term/raw/results.jsonl) line 5, $.ollama_area_correct | [Command](task4/short-term/command.txt) | task4/short-term |
| short-term.row6.window | 2 | [Data](task4/short-term/raw/results.jsonl) line 6, $.window | [Command](task4/short-term/command.txt) | task4/short-term |
| short-term.row6.estimated_tokens | 101 | [Data](task4/short-term/raw/results.jsonl) line 6, $.estimated_tokens | [Command](task4/short-term/command.txt) | task4/short-term |
| short-term.row6.ollama_tokens | 102 | [Data](task4/short-term/raw/results.jsonl) line 6, $.ollama_tokens | [Command](task4/short-term/command.txt) | task4/short-term |
| short-term.row6.first_service_correct | False | [Data](task4/short-term/raw/results.jsonl) line 6, $.first_service_correct | [Command](task4/short-term/command.txt) | task4/short-term |
| short-term.row6.deterministic_area_correct | True | [Data](task4/short-term/raw/results.jsonl) line 6, $.deterministic_area_correct | [Command](task4/short-term/command.txt) | task4/short-term |
| short-term.row6.ollama_area_correct | True | [Data](task4/short-term/raw/results.jsonl) line 6, $.ollama_area_correct | [Command](task4/short-term/command.txt) | task4/short-term |
| short-term.row7.window | 4 | [Data](task4/short-term/raw/results.jsonl) line 7, $.window | [Command](task4/short-term/command.txt) | task4/short-term |
| short-term.row7.estimated_tokens | 189 | [Data](task4/short-term/raw/results.jsonl) line 7, $.estimated_tokens | [Command](task4/short-term/command.txt) | task4/short-term |
| short-term.row7.ollama_tokens | 197 | [Data](task4/short-term/raw/results.jsonl) line 7, $.ollama_tokens | [Command](task4/short-term/command.txt) | task4/short-term |
| short-term.row7.first_service_correct | True | [Data](task4/short-term/raw/results.jsonl) line 7, $.first_service_correct | [Command](task4/short-term/command.txt) | task4/short-term |
| short-term.row7.deterministic_area_correct | True | [Data](task4/short-term/raw/results.jsonl) line 7, $.deterministic_area_correct | [Command](task4/short-term/command.txt) | task4/short-term |
| short-term.row7.ollama_area_correct | True | [Data](task4/short-term/raw/results.jsonl) line 7, $.ollama_area_correct | [Command](task4/short-term/command.txt) | task4/short-term |
| short-term.row8.window | 6 | [Data](task4/short-term/raw/results.jsonl) line 8, $.window | [Command](task4/short-term/command.txt) | task4/short-term |
| short-term.row8.estimated_tokens | 189 | [Data](task4/short-term/raw/results.jsonl) line 8, $.estimated_tokens | [Command](task4/short-term/command.txt) | task4/short-term |
| short-term.row8.ollama_tokens | 197 | [Data](task4/short-term/raw/results.jsonl) line 8, $.ollama_tokens | [Command](task4/short-term/command.txt) | task4/short-term |
| short-term.row8.first_service_correct | True | [Data](task4/short-term/raw/results.jsonl) line 8, $.first_service_correct | [Command](task4/short-term/command.txt) | task4/short-term |
| short-term.row8.deterministic_area_correct | True | [Data](task4/short-term/raw/results.jsonl) line 8, $.deterministic_area_correct | [Command](task4/short-term/command.txt) | task4/short-term |
| short-term.row8.ollama_area_correct | True | [Data](task4/short-term/raw/results.jsonl) line 8, $.ollama_area_correct | [Command](task4/short-term/command.txt) | task4/short-term |
| short-term.row9.window | 8 | [Data](task4/short-term/raw/results.jsonl) line 9, $.window | [Command](task4/short-term/command.txt) | task4/short-term |
| short-term.row9.estimated_tokens | 189 | [Data](task4/short-term/raw/results.jsonl) line 9, $.estimated_tokens | [Command](task4/short-term/command.txt) | task4/short-term |
| short-term.row9.ollama_tokens | 197 | [Data](task4/short-term/raw/results.jsonl) line 9, $.ollama_tokens | [Command](task4/short-term/command.txt) | task4/short-term |
| short-term.row9.first_service_correct | True | [Data](task4/short-term/raw/results.jsonl) line 9, $.first_service_correct | [Command](task4/short-term/command.txt) | task4/short-term |
| short-term.row9.deterministic_area_correct | True | [Data](task4/short-term/raw/results.jsonl) line 9, $.deterministic_area_correct | [Command](task4/short-term/command.txt) | task4/short-term |
| short-term.row9.ollama_area_correct | True | [Data](task4/short-term/raw/results.jsonl) line 9, $.ollama_area_correct | [Command](task4/short-term/command.txt) | task4/short-term |
| short-term.row10.window | 2 | [Data](task4/short-term/raw/results.jsonl) line 10, $.window | [Command](task4/short-term/command.txt) | task4/short-term |
| short-term.row10.estimated_tokens | 112 | [Data](task4/short-term/raw/results.jsonl) line 10, $.estimated_tokens | [Command](task4/short-term/command.txt) | task4/short-term |
| short-term.row10.ollama_tokens | 111 | [Data](task4/short-term/raw/results.jsonl) line 10, $.ollama_tokens | [Command](task4/short-term/command.txt) | task4/short-term |
| short-term.row10.first_service_correct | False | [Data](task4/short-term/raw/results.jsonl) line 10, $.first_service_correct | [Command](task4/short-term/command.txt) | task4/short-term |
| short-term.row10.deterministic_area_correct | True | [Data](task4/short-term/raw/results.jsonl) line 10, $.deterministic_area_correct | [Command](task4/short-term/command.txt) | task4/short-term |
| short-term.row10.ollama_area_correct | True | [Data](task4/short-term/raw/results.jsonl) line 10, $.ollama_area_correct | [Command](task4/short-term/command.txt) | task4/short-term |
| short-term.row11.window | 4 | [Data](task4/short-term/raw/results.jsonl) line 11, $.window | [Command](task4/short-term/command.txt) | task4/short-term |
| short-term.row11.estimated_tokens | 189 | [Data](task4/short-term/raw/results.jsonl) line 11, $.estimated_tokens | [Command](task4/short-term/command.txt) | task4/short-term |
| short-term.row11.ollama_tokens | 197 | [Data](task4/short-term/raw/results.jsonl) line 11, $.ollama_tokens | [Command](task4/short-term/command.txt) | task4/short-term |
| short-term.row11.first_service_correct | True | [Data](task4/short-term/raw/results.jsonl) line 11, $.first_service_correct | [Command](task4/short-term/command.txt) | task4/short-term |
| short-term.row11.deterministic_area_correct | True | [Data](task4/short-term/raw/results.jsonl) line 11, $.deterministic_area_correct | [Command](task4/short-term/command.txt) | task4/short-term |
| short-term.row11.ollama_area_correct | True | [Data](task4/short-term/raw/results.jsonl) line 11, $.ollama_area_correct | [Command](task4/short-term/command.txt) | task4/short-term |
| short-term.row12.window | 6 | [Data](task4/short-term/raw/results.jsonl) line 12, $.window | [Command](task4/short-term/command.txt) | task4/short-term |
| short-term.row12.estimated_tokens | 189 | [Data](task4/short-term/raw/results.jsonl) line 12, $.estimated_tokens | [Command](task4/short-term/command.txt) | task4/short-term |
| short-term.row12.ollama_tokens | 197 | [Data](task4/short-term/raw/results.jsonl) line 12, $.ollama_tokens | [Command](task4/short-term/command.txt) | task4/short-term |
| short-term.row12.first_service_correct | True | [Data](task4/short-term/raw/results.jsonl) line 12, $.first_service_correct | [Command](task4/short-term/command.txt) | task4/short-term |
| short-term.row12.deterministic_area_correct | True | [Data](task4/short-term/raw/results.jsonl) line 12, $.deterministic_area_correct | [Command](task4/short-term/command.txt) | task4/short-term |
| short-term.row12.ollama_area_correct | True | [Data](task4/short-term/raw/results.jsonl) line 12, $.ollama_area_correct | [Command](task4/short-term/command.txt) | task4/short-term |
| short-term.row13.window | 8 | [Data](task4/short-term/raw/results.jsonl) line 13, $.window | [Command](task4/short-term/command.txt) | task4/short-term |
| short-term.row13.estimated_tokens | 189 | [Data](task4/short-term/raw/results.jsonl) line 13, $.estimated_tokens | [Command](task4/short-term/command.txt) | task4/short-term |
| short-term.row13.ollama_tokens | 197 | [Data](task4/short-term/raw/results.jsonl) line 13, $.ollama_tokens | [Command](task4/short-term/command.txt) | task4/short-term |
| short-term.row13.first_service_correct | True | [Data](task4/short-term/raw/results.jsonl) line 13, $.first_service_correct | [Command](task4/short-term/command.txt) | task4/short-term |
| short-term.row13.deterministic_area_correct | True | [Data](task4/short-term/raw/results.jsonl) line 13, $.deterministic_area_correct | [Command](task4/short-term/command.txt) | task4/short-term |
| short-term.row13.ollama_area_correct | True | [Data](task4/short-term/raw/results.jsonl) line 13, $.ollama_area_correct | [Command](task4/short-term/command.txt) | task4/short-term |
| short-term.row14.estimated_tokens | 290 | [Data](task4/short-term/raw/results.jsonl) line 14, $.estimated_tokens | [Command](task4/short-term/command.txt) | task4/short-term |
| short-term.row14.ollama_tokens | 351 | [Data](task4/short-term/raw/results.jsonl) line 14, $.ollama_tokens | [Command](task4/short-term/command.txt) | task4/short-term |
| short-term.row14.first_service_correct | True | [Data](task4/short-term/raw/results.jsonl) line 14, $.first_service_correct | [Command](task4/short-term/command.txt) | task4/short-term |
| short-term.row14.deterministic_area_correct | True | [Data](task4/short-term/raw/results.jsonl) line 14, $.deterministic_area_correct | [Command](task4/short-term/command.txt) | task4/short-term |
| short-term.row14.ollama_area_correct | False | [Data](task4/short-term/raw/results.jsonl) line 14, $.ollama_area_correct | [Command](task4/short-term/command.txt) | task4/short-term |
| short-term.row15.window | 2 | [Data](task4/short-term/raw/results.jsonl) line 15, $.window | [Command](task4/short-term/command.txt) | task4/short-term |
| short-term.row15.estimated_tokens | 98 | [Data](task4/short-term/raw/results.jsonl) line 15, $.estimated_tokens | [Command](task4/short-term/command.txt) | task4/short-term |
| short-term.row15.ollama_tokens | 121 | [Data](task4/short-term/raw/results.jsonl) line 15, $.ollama_tokens | [Command](task4/short-term/command.txt) | task4/short-term |
| short-term.row15.first_service_correct | False | [Data](task4/short-term/raw/results.jsonl) line 15, $.first_service_correct | [Command](task4/short-term/command.txt) | task4/short-term |
| short-term.row15.deterministic_area_correct | True | [Data](task4/short-term/raw/results.jsonl) line 15, $.deterministic_area_correct | [Command](task4/short-term/command.txt) | task4/short-term |
| short-term.row15.ollama_area_correct | True | [Data](task4/short-term/raw/results.jsonl) line 15, $.ollama_area_correct | [Command](task4/short-term/command.txt) | task4/short-term |
| short-term.row16.window | 4 | [Data](task4/short-term/raw/results.jsonl) line 16, $.window | [Command](task4/short-term/command.txt) | task4/short-term |
| short-term.row16.estimated_tokens | 191 | [Data](task4/short-term/raw/results.jsonl) line 16, $.estimated_tokens | [Command](task4/short-term/command.txt) | task4/short-term |
| short-term.row16.ollama_tokens | 231 | [Data](task4/short-term/raw/results.jsonl) line 16, $.ollama_tokens | [Command](task4/short-term/command.txt) | task4/short-term |
| short-term.row16.first_service_correct | False | [Data](task4/short-term/raw/results.jsonl) line 16, $.first_service_correct | [Command](task4/short-term/command.txt) | task4/short-term |
| short-term.row16.deterministic_area_correct | True | [Data](task4/short-term/raw/results.jsonl) line 16, $.deterministic_area_correct | [Command](task4/short-term/command.txt) | task4/short-term |
| short-term.row16.ollama_area_correct | False | [Data](task4/short-term/raw/results.jsonl) line 16, $.ollama_area_correct | [Command](task4/short-term/command.txt) | task4/short-term |
| short-term.row17.window | 6 | [Data](task4/short-term/raw/results.jsonl) line 17, $.window | [Command](task4/short-term/command.txt) | task4/short-term |
| short-term.row17.estimated_tokens | 290 | [Data](task4/short-term/raw/results.jsonl) line 17, $.estimated_tokens | [Command](task4/short-term/command.txt) | task4/short-term |
| short-term.row17.ollama_tokens | 351 | [Data](task4/short-term/raw/results.jsonl) line 17, $.ollama_tokens | [Command](task4/short-term/command.txt) | task4/short-term |
| short-term.row17.first_service_correct | True | [Data](task4/short-term/raw/results.jsonl) line 17, $.first_service_correct | [Command](task4/short-term/command.txt) | task4/short-term |
| short-term.row17.deterministic_area_correct | True | [Data](task4/short-term/raw/results.jsonl) line 17, $.deterministic_area_correct | [Command](task4/short-term/command.txt) | task4/short-term |
| short-term.row17.ollama_area_correct | False | [Data](task4/short-term/raw/results.jsonl) line 17, $.ollama_area_correct | [Command](task4/short-term/command.txt) | task4/short-term |
| short-term.row18.window | 8 | [Data](task4/short-term/raw/results.jsonl) line 18, $.window | [Command](task4/short-term/command.txt) | task4/short-term |
| short-term.row18.estimated_tokens | 290 | [Data](task4/short-term/raw/results.jsonl) line 18, $.estimated_tokens | [Command](task4/short-term/command.txt) | task4/short-term |
| short-term.row18.ollama_tokens | 351 | [Data](task4/short-term/raw/results.jsonl) line 18, $.ollama_tokens | [Command](task4/short-term/command.txt) | task4/short-term |
| short-term.row18.first_service_correct | True | [Data](task4/short-term/raw/results.jsonl) line 18, $.first_service_correct | [Command](task4/short-term/command.txt) | task4/short-term |
| short-term.row18.deterministic_area_correct | True | [Data](task4/short-term/raw/results.jsonl) line 18, $.deterministic_area_correct | [Command](task4/short-term/command.txt) | task4/short-term |
| short-term.row18.ollama_area_correct | False | [Data](task4/short-term/raw/results.jsonl) line 18, $.ollama_area_correct | [Command](task4/short-term/command.txt) | task4/short-term |
| short-term.row19.window | 2 | [Data](task4/short-term/raw/results.jsonl) line 19, $.window | [Command](task4/short-term/command.txt) | task4/short-term |
| short-term.row19.estimated_tokens | 93 | [Data](task4/short-term/raw/results.jsonl) line 19, $.estimated_tokens | [Command](task4/short-term/command.txt) | task4/short-term |
| short-term.row19.ollama_tokens | 111 | [Data](task4/short-term/raw/results.jsonl) line 19, $.ollama_tokens | [Command](task4/short-term/command.txt) | task4/short-term |
| short-term.row19.first_service_correct | False | [Data](task4/short-term/raw/results.jsonl) line 19, $.first_service_correct | [Command](task4/short-term/command.txt) | task4/short-term |
| short-term.row19.deterministic_area_correct | True | [Data](task4/short-term/raw/results.jsonl) line 19, $.deterministic_area_correct | [Command](task4/short-term/command.txt) | task4/short-term |
| short-term.row19.ollama_area_correct | False | [Data](task4/short-term/raw/results.jsonl) line 19, $.ollama_area_correct | [Command](task4/short-term/command.txt) | task4/short-term |
| short-term.row20.window | 4 | [Data](task4/short-term/raw/results.jsonl) line 20, $.window | [Command](task4/short-term/command.txt) | task4/short-term |
| short-term.row20.estimated_tokens | 187 | [Data](task4/short-term/raw/results.jsonl) line 20, $.estimated_tokens | [Command](task4/short-term/command.txt) | task4/short-term |
| short-term.row20.ollama_tokens | 221 | [Data](task4/short-term/raw/results.jsonl) line 20, $.ollama_tokens | [Command](task4/short-term/command.txt) | task4/short-term |
| short-term.row20.first_service_correct | False | [Data](task4/short-term/raw/results.jsonl) line 20, $.first_service_correct | [Command](task4/short-term/command.txt) | task4/short-term |
| short-term.row20.deterministic_area_correct | True | [Data](task4/short-term/raw/results.jsonl) line 20, $.deterministic_area_correct | [Command](task4/short-term/command.txt) | task4/short-term |
| short-term.row20.ollama_area_correct | False | [Data](task4/short-term/raw/results.jsonl) line 20, $.ollama_area_correct | [Command](task4/short-term/command.txt) | task4/short-term |
| short-term.row21.window | 6 | [Data](task4/short-term/raw/results.jsonl) line 21, $.window | [Command](task4/short-term/command.txt) | task4/short-term |
| short-term.row21.estimated_tokens | 290 | [Data](task4/short-term/raw/results.jsonl) line 21, $.estimated_tokens | [Command](task4/short-term/command.txt) | task4/short-term |
| short-term.row21.ollama_tokens | 351 | [Data](task4/short-term/raw/results.jsonl) line 21, $.ollama_tokens | [Command](task4/short-term/command.txt) | task4/short-term |
| short-term.row21.first_service_correct | True | [Data](task4/short-term/raw/results.jsonl) line 21, $.first_service_correct | [Command](task4/short-term/command.txt) | task4/short-term |
| short-term.row21.deterministic_area_correct | True | [Data](task4/short-term/raw/results.jsonl) line 21, $.deterministic_area_correct | [Command](task4/short-term/command.txt) | task4/short-term |
| short-term.row21.ollama_area_correct | False | [Data](task4/short-term/raw/results.jsonl) line 21, $.ollama_area_correct | [Command](task4/short-term/command.txt) | task4/short-term |
| short-term.row22.window | 8 | [Data](task4/short-term/raw/results.jsonl) line 22, $.window | [Command](task4/short-term/command.txt) | task4/short-term |
| short-term.row22.estimated_tokens | 290 | [Data](task4/short-term/raw/results.jsonl) line 22, $.estimated_tokens | [Command](task4/short-term/command.txt) | task4/short-term |
| short-term.row22.ollama_tokens | 351 | [Data](task4/short-term/raw/results.jsonl) line 22, $.ollama_tokens | [Command](task4/short-term/command.txt) | task4/short-term |
| short-term.row22.first_service_correct | True | [Data](task4/short-term/raw/results.jsonl) line 22, $.first_service_correct | [Command](task4/short-term/command.txt) | task4/short-term |
| short-term.row22.deterministic_area_correct | True | [Data](task4/short-term/raw/results.jsonl) line 22, $.deterministic_area_correct | [Command](task4/short-term/command.txt) | task4/short-term |
| short-term.row22.ollama_area_correct | False | [Data](task4/short-term/raw/results.jsonl) line 22, $.ollama_area_correct | [Command](task4/short-term/command.txt) | task4/short-term |
| short-term.row23.window | 2 | [Data](task4/short-term/raw/results.jsonl) line 23, $.window | [Command](task4/short-term/command.txt) | task4/short-term |
| short-term.row23.estimated_tokens | 112 | [Data](task4/short-term/raw/results.jsonl) line 23, $.estimated_tokens | [Command](task4/short-term/command.txt) | task4/short-term |
| short-term.row23.ollama_tokens | 135 | [Data](task4/short-term/raw/results.jsonl) line 23, $.ollama_tokens | [Command](task4/short-term/command.txt) | task4/short-term |
| short-term.row23.first_service_correct | False | [Data](task4/short-term/raw/results.jsonl) line 23, $.first_service_correct | [Command](task4/short-term/command.txt) | task4/short-term |
| short-term.row23.deterministic_area_correct | True | [Data](task4/short-term/raw/results.jsonl) line 23, $.deterministic_area_correct | [Command](task4/short-term/command.txt) | task4/short-term |
| short-term.row23.ollama_area_correct | True | [Data](task4/short-term/raw/results.jsonl) line 23, $.ollama_area_correct | [Command](task4/short-term/command.txt) | task4/short-term |
| short-term.row24.window | 4 | [Data](task4/short-term/raw/results.jsonl) line 24, $.window | [Command](task4/short-term/command.txt) | task4/short-term |
| short-term.row24.estimated_tokens | 204 | [Data](task4/short-term/raw/results.jsonl) line 24, $.estimated_tokens | [Command](task4/short-term/command.txt) | task4/short-term |
| short-term.row24.ollama_tokens | 245 | [Data](task4/short-term/raw/results.jsonl) line 24, $.ollama_tokens | [Command](task4/short-term/command.txt) | task4/short-term |
| short-term.row24.first_service_correct | False | [Data](task4/short-term/raw/results.jsonl) line 24, $.first_service_correct | [Command](task4/short-term/command.txt) | task4/short-term |
| short-term.row24.deterministic_area_correct | True | [Data](task4/short-term/raw/results.jsonl) line 24, $.deterministic_area_correct | [Command](task4/short-term/command.txt) | task4/short-term |
| short-term.row24.ollama_area_correct | False | [Data](task4/short-term/raw/results.jsonl) line 24, $.ollama_area_correct | [Command](task4/short-term/command.txt) | task4/short-term |
| short-term.row25.window | 6 | [Data](task4/short-term/raw/results.jsonl) line 25, $.window | [Command](task4/short-term/command.txt) | task4/short-term |
| short-term.row25.estimated_tokens | 290 | [Data](task4/short-term/raw/results.jsonl) line 25, $.estimated_tokens | [Command](task4/short-term/command.txt) | task4/short-term |
| short-term.row25.ollama_tokens | 351 | [Data](task4/short-term/raw/results.jsonl) line 25, $.ollama_tokens | [Command](task4/short-term/command.txt) | task4/short-term |
| short-term.row25.first_service_correct | True | [Data](task4/short-term/raw/results.jsonl) line 25, $.first_service_correct | [Command](task4/short-term/command.txt) | task4/short-term |
| short-term.row25.deterministic_area_correct | True | [Data](task4/short-term/raw/results.jsonl) line 25, $.deterministic_area_correct | [Command](task4/short-term/command.txt) | task4/short-term |
| short-term.row25.ollama_area_correct | False | [Data](task4/short-term/raw/results.jsonl) line 25, $.ollama_area_correct | [Command](task4/short-term/command.txt) | task4/short-term |
| short-term.row26.window | 8 | [Data](task4/short-term/raw/results.jsonl) line 26, $.window | [Command](task4/short-term/command.txt) | task4/short-term |
| short-term.row26.estimated_tokens | 290 | [Data](task4/short-term/raw/results.jsonl) line 26, $.estimated_tokens | [Command](task4/short-term/command.txt) | task4/short-term |
| short-term.row26.ollama_tokens | 351 | [Data](task4/short-term/raw/results.jsonl) line 26, $.ollama_tokens | [Command](task4/short-term/command.txt) | task4/short-term |
| short-term.row26.first_service_correct | True | [Data](task4/short-term/raw/results.jsonl) line 26, $.first_service_correct | [Command](task4/short-term/command.txt) | task4/short-term |
| short-term.row26.deterministic_area_correct | True | [Data](task4/short-term/raw/results.jsonl) line 26, $.deterministic_area_correct | [Command](task4/short-term/command.txt) | task4/short-term |
| short-term.row26.ollama_area_correct | False | [Data](task4/short-term/raw/results.jsonl) line 26, $.ollama_area_correct | [Command](task4/short-term/command.txt) | task4/short-term |
| retrieval.row1.estimated_tokens | 46 | [Data](task4/retrieval/raw/results.jsonl) line 1, $.estimated_tokens | [Command](task4/retrieval/command.txt) | task4/retrieval |
| retrieval.row1.ollama_tokens | 59 | [Data](task4/retrieval/raw/results.jsonl) line 1, $.ollama_tokens | [Command](task4/retrieval/command.txt) | task4/retrieval |
| retrieval.row1.recall_at_k | 1.0 | [Data](task4/retrieval/raw/results.jsonl) line 1, $.recall_at_k | [Command](task4/retrieval/command.txt) | task4/retrieval |
| retrieval.row1.precision_at_k | 0.3333333333333333 | [Data](task4/retrieval/raw/results.jsonl) line 1, $.precision_at_k | [Command](task4/retrieval/command.txt) | task4/retrieval |
| retrieval.row1.reciprocal_rank | 1.0 | [Data](task4/retrieval/raw/results.jsonl) line 1, $.reciprocal_rank | [Command](task4/retrieval/command.txt) | task4/retrieval |
| retrieval.row2.estimated_tokens | 46 | [Data](task4/retrieval/raw/results.jsonl) line 2, $.estimated_tokens | [Command](task4/retrieval/command.txt) | task4/retrieval |
| retrieval.row2.ollama_tokens | 59 | [Data](task4/retrieval/raw/results.jsonl) line 2, $.ollama_tokens | [Command](task4/retrieval/command.txt) | task4/retrieval |
| retrieval.row2.recall_at_k | 1.0 | [Data](task4/retrieval/raw/results.jsonl) line 2, $.recall_at_k | [Command](task4/retrieval/command.txt) | task4/retrieval |
| retrieval.row2.precision_at_k | 0.3333333333333333 | [Data](task4/retrieval/raw/results.jsonl) line 2, $.precision_at_k | [Command](task4/retrieval/command.txt) | task4/retrieval |
| retrieval.row2.reciprocal_rank | 1.0 | [Data](task4/retrieval/raw/results.jsonl) line 2, $.reciprocal_rank | [Command](task4/retrieval/command.txt) | task4/retrieval |
| retrieval.row3.estimated_tokens | 46 | [Data](task4/retrieval/raw/results.jsonl) line 3, $.estimated_tokens | [Command](task4/retrieval/command.txt) | task4/retrieval |
| retrieval.row3.ollama_tokens | 59 | [Data](task4/retrieval/raw/results.jsonl) line 3, $.ollama_tokens | [Command](task4/retrieval/command.txt) | task4/retrieval |
| retrieval.row3.recall_at_k | 1.0 | [Data](task4/retrieval/raw/results.jsonl) line 3, $.recall_at_k | [Command](task4/retrieval/command.txt) | task4/retrieval |
| retrieval.row3.precision_at_k | 0.3333333333333333 | [Data](task4/retrieval/raw/results.jsonl) line 3, $.precision_at_k | [Command](task4/retrieval/command.txt) | task4/retrieval |
| retrieval.row3.reciprocal_rank | 1.0 | [Data](task4/retrieval/raw/results.jsonl) line 3, $.reciprocal_rank | [Command](task4/retrieval/command.txt) | task4/retrieval |
| retrieval.row4.estimated_tokens | 46 | [Data](task4/retrieval/raw/results.jsonl) line 4, $.estimated_tokens | [Command](task4/retrieval/command.txt) | task4/retrieval |
| retrieval.row4.ollama_tokens | 60 | [Data](task4/retrieval/raw/results.jsonl) line 4, $.ollama_tokens | [Command](task4/retrieval/command.txt) | task4/retrieval |
| retrieval.row4.recall_at_k | 1.0 | [Data](task4/retrieval/raw/results.jsonl) line 4, $.recall_at_k | [Command](task4/retrieval/command.txt) | task4/retrieval |
| retrieval.row4.precision_at_k | 0.3333333333333333 | [Data](task4/retrieval/raw/results.jsonl) line 4, $.precision_at_k | [Command](task4/retrieval/command.txt) | task4/retrieval |
| retrieval.row4.reciprocal_rank | 1.0 | [Data](task4/retrieval/raw/results.jsonl) line 4, $.reciprocal_rank | [Command](task4/retrieval/command.txt) | task4/retrieval |
| retrieval.row5.estimated_tokens | 46 | [Data](task4/retrieval/raw/results.jsonl) line 5, $.estimated_tokens | [Command](task4/retrieval/command.txt) | task4/retrieval |
| retrieval.row5.ollama_tokens | 59 | [Data](task4/retrieval/raw/results.jsonl) line 5, $.ollama_tokens | [Command](task4/retrieval/command.txt) | task4/retrieval |
| retrieval.row5.recall_at_k | 1.0 | [Data](task4/retrieval/raw/results.jsonl) line 5, $.recall_at_k | [Command](task4/retrieval/command.txt) | task4/retrieval |
| retrieval.row5.precision_at_k | 0.3333333333333333 | [Data](task4/retrieval/raw/results.jsonl) line 5, $.precision_at_k | [Command](task4/retrieval/command.txt) | task4/retrieval |
| retrieval.row5.reciprocal_rank | 0.5 | [Data](task4/retrieval/raw/results.jsonl) line 5, $.reciprocal_rank | [Command](task4/retrieval/command.txt) | task4/retrieval |
| retrieval.row6.estimated_tokens | 46 | [Data](task4/retrieval/raw/results.jsonl) line 6, $.estimated_tokens | [Command](task4/retrieval/command.txt) | task4/retrieval |
| retrieval.row6.ollama_tokens | 59 | [Data](task4/retrieval/raw/results.jsonl) line 6, $.ollama_tokens | [Command](task4/retrieval/command.txt) | task4/retrieval |
| retrieval.row6.recall_at_k | 1.0 | [Data](task4/retrieval/raw/results.jsonl) line 6, $.recall_at_k | [Command](task4/retrieval/command.txt) | task4/retrieval |
| retrieval.row6.precision_at_k | 0.3333333333333333 | [Data](task4/retrieval/raw/results.jsonl) line 6, $.precision_at_k | [Command](task4/retrieval/command.txt) | task4/retrieval |
| retrieval.row6.reciprocal_rank | 0.5 | [Data](task4/retrieval/raw/results.jsonl) line 6, $.reciprocal_rank | [Command](task4/retrieval/command.txt) | task4/retrieval |
| retrieval.row7.estimated_tokens | 46 | [Data](task4/retrieval/raw/results.jsonl) line 7, $.estimated_tokens | [Command](task4/retrieval/command.txt) | task4/retrieval |
| retrieval.row7.ollama_tokens | 60 | [Data](task4/retrieval/raw/results.jsonl) line 7, $.ollama_tokens | [Command](task4/retrieval/command.txt) | task4/retrieval |
| retrieval.row7.recall_at_k | 1.0 | [Data](task4/retrieval/raw/results.jsonl) line 7, $.recall_at_k | [Command](task4/retrieval/command.txt) | task4/retrieval |
| retrieval.row7.precision_at_k | 0.6666666666666666 | [Data](task4/retrieval/raw/results.jsonl) line 7, $.precision_at_k | [Command](task4/retrieval/command.txt) | task4/retrieval |
| retrieval.row7.reciprocal_rank | 1.0 | [Data](task4/retrieval/raw/results.jsonl) line 7, $.reciprocal_rank | [Command](task4/retrieval/command.txt) | task4/retrieval |
| retrieval.row8.estimated_tokens | 46 | [Data](task4/retrieval/raw/results.jsonl) line 8, $.estimated_tokens | [Command](task4/retrieval/command.txt) | task4/retrieval |
| retrieval.row8.ollama_tokens | 59 | [Data](task4/retrieval/raw/results.jsonl) line 8, $.ollama_tokens | [Command](task4/retrieval/command.txt) | task4/retrieval |
| retrieval.row8.recall_at_k | 1.0 | [Data](task4/retrieval/raw/results.jsonl) line 8, $.recall_at_k | [Command](task4/retrieval/command.txt) | task4/retrieval |
| retrieval.row8.precision_at_k | 0.6666666666666666 | [Data](task4/retrieval/raw/results.jsonl) line 8, $.precision_at_k | [Command](task4/retrieval/command.txt) | task4/retrieval |
| retrieval.row8.reciprocal_rank | 1.0 | [Data](task4/retrieval/raw/results.jsonl) line 8, $.reciprocal_rank | [Command](task4/retrieval/command.txt) | task4/retrieval |
| retrieval.row9.estimated_tokens | 46 | [Data](task4/retrieval/raw/results.jsonl) line 9, $.estimated_tokens | [Command](task4/retrieval/command.txt) | task4/retrieval |
| retrieval.row9.ollama_tokens | 59 | [Data](task4/retrieval/raw/results.jsonl) line 9, $.ollama_tokens | [Command](task4/retrieval/command.txt) | task4/retrieval |
| retrieval.row9.recall_at_k | 1.0 | [Data](task4/retrieval/raw/results.jsonl) line 9, $.recall_at_k | [Command](task4/retrieval/command.txt) | task4/retrieval |
| retrieval.row9.precision_at_k | 0.6666666666666666 | [Data](task4/retrieval/raw/results.jsonl) line 9, $.precision_at_k | [Command](task4/retrieval/command.txt) | task4/retrieval |
| retrieval.row9.reciprocal_rank | 1.0 | [Data](task4/retrieval/raw/results.jsonl) line 9, $.reciprocal_rank | [Command](task4/retrieval/command.txt) | task4/retrieval |
| retrieval.row10.estimated_tokens | 71 | [Data](task4/retrieval/raw/results.jsonl) line 10, $.estimated_tokens | [Command](task4/retrieval/command.txt) | task4/retrieval |
| retrieval.row10.ollama_tokens | 88 | [Data](task4/retrieval/raw/results.jsonl) line 10, $.ollama_tokens | [Command](task4/retrieval/command.txt) | task4/retrieval |
| retrieval.row10.recall_at_k | 1.0 | [Data](task4/retrieval/raw/results.jsonl) line 10, $.recall_at_k | [Command](task4/retrieval/command.txt) | task4/retrieval |
| retrieval.row10.precision_at_k | 0.3333333333333333 | [Data](task4/retrieval/raw/results.jsonl) line 10, $.precision_at_k | [Command](task4/retrieval/command.txt) | task4/retrieval |
| retrieval.row10.reciprocal_rank | 1.0 | [Data](task4/retrieval/raw/results.jsonl) line 10, $.reciprocal_rank | [Command](task4/retrieval/command.txt) | task4/retrieval |
| retrieval.row11.estimated_tokens | 71 | [Data](task4/retrieval/raw/results.jsonl) line 11, $.estimated_tokens | [Command](task4/retrieval/command.txt) | task4/retrieval |
| retrieval.row11.ollama_tokens | 88 | [Data](task4/retrieval/raw/results.jsonl) line 11, $.ollama_tokens | [Command](task4/retrieval/command.txt) | task4/retrieval |
| retrieval.row11.recall_at_k | 1.0 | [Data](task4/retrieval/raw/results.jsonl) line 11, $.recall_at_k | [Command](task4/retrieval/command.txt) | task4/retrieval |
| retrieval.row11.precision_at_k | 0.3333333333333333 | [Data](task4/retrieval/raw/results.jsonl) line 11, $.precision_at_k | [Command](task4/retrieval/command.txt) | task4/retrieval |
| retrieval.row11.reciprocal_rank | 0.5 | [Data](task4/retrieval/raw/results.jsonl) line 11, $.reciprocal_rank | [Command](task4/retrieval/command.txt) | task4/retrieval |
| retrieval.row12.estimated_tokens | 71 | [Data](task4/retrieval/raw/results.jsonl) line 12, $.estimated_tokens | [Command](task4/retrieval/command.txt) | task4/retrieval |
| retrieval.row12.ollama_tokens | 88 | [Data](task4/retrieval/raw/results.jsonl) line 12, $.ollama_tokens | [Command](task4/retrieval/command.txt) | task4/retrieval |
| retrieval.row12.recall_at_k | 1.0 | [Data](task4/retrieval/raw/results.jsonl) line 12, $.recall_at_k | [Command](task4/retrieval/command.txt) | task4/retrieval |
| retrieval.row12.precision_at_k | 0.3333333333333333 | [Data](task4/retrieval/raw/results.jsonl) line 12, $.precision_at_k | [Command](task4/retrieval/command.txt) | task4/retrieval |
| retrieval.row12.reciprocal_rank | 0.5 | [Data](task4/retrieval/raw/results.jsonl) line 12, $.reciprocal_rank | [Command](task4/retrieval/command.txt) | task4/retrieval |
| retrieval.row13.estimated_tokens | 71 | [Data](task4/retrieval/raw/results.jsonl) line 13, $.estimated_tokens | [Command](task4/retrieval/command.txt) | task4/retrieval |
| retrieval.row13.ollama_tokens | 89 | [Data](task4/retrieval/raw/results.jsonl) line 13, $.ollama_tokens | [Command](task4/retrieval/command.txt) | task4/retrieval |
| retrieval.row13.recall_at_k | 1.0 | [Data](task4/retrieval/raw/results.jsonl) line 13, $.recall_at_k | [Command](task4/retrieval/command.txt) | task4/retrieval |
| retrieval.row13.precision_at_k | 0.6666666666666666 | [Data](task4/retrieval/raw/results.jsonl) line 13, $.precision_at_k | [Command](task4/retrieval/command.txt) | task4/retrieval |
| retrieval.row13.reciprocal_rank | 1.0 | [Data](task4/retrieval/raw/results.jsonl) line 13, $.reciprocal_rank | [Command](task4/retrieval/command.txt) | task4/retrieval |
| retrieval.row14.estimated_tokens | 71 | [Data](task4/retrieval/raw/results.jsonl) line 14, $.estimated_tokens | [Command](task4/retrieval/command.txt) | task4/retrieval |
| retrieval.row14.ollama_tokens | 88 | [Data](task4/retrieval/raw/results.jsonl) line 14, $.ollama_tokens | [Command](task4/retrieval/command.txt) | task4/retrieval |
| retrieval.row14.recall_at_k | 1.0 | [Data](task4/retrieval/raw/results.jsonl) line 14, $.recall_at_k | [Command](task4/retrieval/command.txt) | task4/retrieval |
| retrieval.row14.precision_at_k | 0.6666666666666666 | [Data](task4/retrieval/raw/results.jsonl) line 14, $.precision_at_k | [Command](task4/retrieval/command.txt) | task4/retrieval |
| retrieval.row14.reciprocal_rank | 1.0 | [Data](task4/retrieval/raw/results.jsonl) line 14, $.reciprocal_rank | [Command](task4/retrieval/command.txt) | task4/retrieval |
| retrieval.row15.estimated_tokens | 71 | [Data](task4/retrieval/raw/results.jsonl) line 15, $.estimated_tokens | [Command](task4/retrieval/command.txt) | task4/retrieval |
| retrieval.row15.ollama_tokens | 88 | [Data](task4/retrieval/raw/results.jsonl) line 15, $.ollama_tokens | [Command](task4/retrieval/command.txt) | task4/retrieval |
| retrieval.row15.recall_at_k | 1.0 | [Data](task4/retrieval/raw/results.jsonl) line 15, $.recall_at_k | [Command](task4/retrieval/command.txt) | task4/retrieval |
| retrieval.row15.precision_at_k | 0.6666666666666666 | [Data](task4/retrieval/raw/results.jsonl) line 15, $.precision_at_k | [Command](task4/retrieval/command.txt) | task4/retrieval |
| retrieval.row15.reciprocal_rank | 1.0 | [Data](task4/retrieval/raw/results.jsonl) line 15, $.reciprocal_rank | [Command](task4/retrieval/command.txt) | task4/retrieval |
| retrieval.row16.estimated_tokens | 71 | [Data](task4/retrieval/raw/results.jsonl) line 16, $.estimated_tokens | [Command](task4/retrieval/command.txt) | task4/retrieval |
| retrieval.row16.ollama_tokens | 89 | [Data](task4/retrieval/raw/results.jsonl) line 16, $.ollama_tokens | [Command](task4/retrieval/command.txt) | task4/retrieval |
| retrieval.row16.recall_at_k | 1.0 | [Data](task4/retrieval/raw/results.jsonl) line 16, $.recall_at_k | [Command](task4/retrieval/command.txt) | task4/retrieval |
| retrieval.row16.precision_at_k | 1.0 | [Data](task4/retrieval/raw/results.jsonl) line 16, $.precision_at_k | [Command](task4/retrieval/command.txt) | task4/retrieval |
| retrieval.row16.reciprocal_rank | 1.0 | [Data](task4/retrieval/raw/results.jsonl) line 16, $.reciprocal_rank | [Command](task4/retrieval/command.txt) | task4/retrieval |
| retrieval.row17.estimated_tokens | 71 | [Data](task4/retrieval/raw/results.jsonl) line 17, $.estimated_tokens | [Command](task4/retrieval/command.txt) | task4/retrieval |
| retrieval.row17.ollama_tokens | 88 | [Data](task4/retrieval/raw/results.jsonl) line 17, $.ollama_tokens | [Command](task4/retrieval/command.txt) | task4/retrieval |
| retrieval.row17.recall_at_k | 1.0 | [Data](task4/retrieval/raw/results.jsonl) line 17, $.recall_at_k | [Command](task4/retrieval/command.txt) | task4/retrieval |
| retrieval.row17.precision_at_k | 1.0 | [Data](task4/retrieval/raw/results.jsonl) line 17, $.precision_at_k | [Command](task4/retrieval/command.txt) | task4/retrieval |
| retrieval.row17.reciprocal_rank | 1.0 | [Data](task4/retrieval/raw/results.jsonl) line 17, $.reciprocal_rank | [Command](task4/retrieval/command.txt) | task4/retrieval |
| retrieval.row18.estimated_tokens | 71 | [Data](task4/retrieval/raw/results.jsonl) line 18, $.estimated_tokens | [Command](task4/retrieval/command.txt) | task4/retrieval |
| retrieval.row18.ollama_tokens | 88 | [Data](task4/retrieval/raw/results.jsonl) line 18, $.ollama_tokens | [Command](task4/retrieval/command.txt) | task4/retrieval |
| retrieval.row18.recall_at_k | 1.0 | [Data](task4/retrieval/raw/results.jsonl) line 18, $.recall_at_k | [Command](task4/retrieval/command.txt) | task4/retrieval |
| retrieval.row18.precision_at_k | 1.0 | [Data](task4/retrieval/raw/results.jsonl) line 18, $.precision_at_k | [Command](task4/retrieval/command.txt) | task4/retrieval |
| retrieval.row18.reciprocal_rank | 1.0 | [Data](task4/retrieval/raw/results.jsonl) line 18, $.reciprocal_rank | [Command](task4/retrieval/command.txt) | task4/retrieval |
| retrieval.row19.estimated_tokens | 71 | [Data](task4/retrieval/raw/results.jsonl) line 19, $.estimated_tokens | [Command](task4/retrieval/command.txt) | task4/retrieval |
| retrieval.row19.ollama_tokens | 88 | [Data](task4/retrieval/raw/results.jsonl) line 19, $.ollama_tokens | [Command](task4/retrieval/command.txt) | task4/retrieval |
| retrieval.row19.recall_at_k | 1.0 | [Data](task4/retrieval/raw/results.jsonl) line 19, $.recall_at_k | [Command](task4/retrieval/command.txt) | task4/retrieval |
| retrieval.row19.precision_at_k | 0.3333333333333333 | [Data](task4/retrieval/raw/results.jsonl) line 19, $.precision_at_k | [Command](task4/retrieval/command.txt) | task4/retrieval |
| retrieval.row19.reciprocal_rank | 1.0 | [Data](task4/retrieval/raw/results.jsonl) line 19, $.reciprocal_rank | [Command](task4/retrieval/command.txt) | task4/retrieval |
| retrieval.row20.estimated_tokens | 71 | [Data](task4/retrieval/raw/results.jsonl) line 20, $.estimated_tokens | [Command](task4/retrieval/command.txt) | task4/retrieval |
| retrieval.row20.ollama_tokens | 89 | [Data](task4/retrieval/raw/results.jsonl) line 20, $.ollama_tokens | [Command](task4/retrieval/command.txt) | task4/retrieval |
| retrieval.row20.recall_at_k | 1.0 | [Data](task4/retrieval/raw/results.jsonl) line 20, $.recall_at_k | [Command](task4/retrieval/command.txt) | task4/retrieval |
| retrieval.row20.precision_at_k | 0.3333333333333333 | [Data](task4/retrieval/raw/results.jsonl) line 20, $.precision_at_k | [Command](task4/retrieval/command.txt) | task4/retrieval |
| retrieval.row20.reciprocal_rank | 0.3333333333333333 | [Data](task4/retrieval/raw/results.jsonl) line 20, $.reciprocal_rank | [Command](task4/retrieval/command.txt) | task4/retrieval |
| retrieval.row21.estimated_tokens | 71 | [Data](task4/retrieval/raw/results.jsonl) line 21, $.estimated_tokens | [Command](task4/retrieval/command.txt) | task4/retrieval |
| retrieval.row21.ollama_tokens | 89 | [Data](task4/retrieval/raw/results.jsonl) line 21, $.ollama_tokens | [Command](task4/retrieval/command.txt) | task4/retrieval |
| retrieval.row21.recall_at_k | 1.0 | [Data](task4/retrieval/raw/results.jsonl) line 21, $.recall_at_k | [Command](task4/retrieval/command.txt) | task4/retrieval |
| retrieval.row21.precision_at_k | 0.3333333333333333 | [Data](task4/retrieval/raw/results.jsonl) line 21, $.precision_at_k | [Command](task4/retrieval/command.txt) | task4/retrieval |
| retrieval.row21.reciprocal_rank | 0.3333333333333333 | [Data](task4/retrieval/raw/results.jsonl) line 21, $.reciprocal_rank | [Command](task4/retrieval/command.txt) | task4/retrieval |
| retrieval.row22.estimated_tokens | 76 | [Data](task4/retrieval/raw/results.jsonl) line 22, $.estimated_tokens | [Command](task4/retrieval/command.txt) | task4/retrieval |
| retrieval.row22.ollama_tokens | 89 | [Data](task4/retrieval/raw/results.jsonl) line 22, $.ollama_tokens | [Command](task4/retrieval/command.txt) | task4/retrieval |
| retrieval.row22.recall_at_k | 1.0 | [Data](task4/retrieval/raw/results.jsonl) line 22, $.recall_at_k | [Command](task4/retrieval/command.txt) | task4/retrieval |
| retrieval.row22.precision_at_k | 1.0 | [Data](task4/retrieval/raw/results.jsonl) line 22, $.precision_at_k | [Command](task4/retrieval/command.txt) | task4/retrieval |
| retrieval.row22.reciprocal_rank | 1.0 | [Data](task4/retrieval/raw/results.jsonl) line 22, $.reciprocal_rank | [Command](task4/retrieval/command.txt) | task4/retrieval |
| retrieval.row23.estimated_tokens | 71 | [Data](task4/retrieval/raw/results.jsonl) line 23, $.estimated_tokens | [Command](task4/retrieval/command.txt) | task4/retrieval |
| retrieval.row23.ollama_tokens | 89 | [Data](task4/retrieval/raw/results.jsonl) line 23, $.ollama_tokens | [Command](task4/retrieval/command.txt) | task4/retrieval |
| retrieval.row23.recall_at_k | 0.6666666666666666 | [Data](task4/retrieval/raw/results.jsonl) line 23, $.recall_at_k | [Command](task4/retrieval/command.txt) | task4/retrieval |
| retrieval.row23.precision_at_k | 0.6666666666666666 | [Data](task4/retrieval/raw/results.jsonl) line 23, $.precision_at_k | [Command](task4/retrieval/command.txt) | task4/retrieval |
| retrieval.row23.reciprocal_rank | 1.0 | [Data](task4/retrieval/raw/results.jsonl) line 23, $.reciprocal_rank | [Command](task4/retrieval/command.txt) | task4/retrieval |
| retrieval.row24.estimated_tokens | 71 | [Data](task4/retrieval/raw/results.jsonl) line 24, $.estimated_tokens | [Command](task4/retrieval/command.txt) | task4/retrieval |
| retrieval.row24.ollama_tokens | 89 | [Data](task4/retrieval/raw/results.jsonl) line 24, $.ollama_tokens | [Command](task4/retrieval/command.txt) | task4/retrieval |
| retrieval.row24.recall_at_k | 0.6666666666666666 | [Data](task4/retrieval/raw/results.jsonl) line 24, $.recall_at_k | [Command](task4/retrieval/command.txt) | task4/retrieval |
| retrieval.row24.precision_at_k | 0.6666666666666666 | [Data](task4/retrieval/raw/results.jsonl) line 24, $.precision_at_k | [Command](task4/retrieval/command.txt) | task4/retrieval |
| retrieval.row24.reciprocal_rank | 1.0 | [Data](task4/retrieval/raw/results.jsonl) line 24, $.reciprocal_rank | [Command](task4/retrieval/command.txt) | task4/retrieval |
| retrieval.row25.estimated_tokens | 76 | [Data](task4/retrieval/raw/results.jsonl) line 25, $.estimated_tokens | [Command](task4/retrieval/command.txt) | task4/retrieval |
| retrieval.row25.ollama_tokens | 89 | [Data](task4/retrieval/raw/results.jsonl) line 25, $.ollama_tokens | [Command](task4/retrieval/command.txt) | task4/retrieval |
| retrieval.row25.recall_at_k | 0.75 | [Data](task4/retrieval/raw/results.jsonl) line 25, $.recall_at_k | [Command](task4/retrieval/command.txt) | task4/retrieval |
| retrieval.row25.precision_at_k | 1.0 | [Data](task4/retrieval/raw/results.jsonl) line 25, $.precision_at_k | [Command](task4/retrieval/command.txt) | task4/retrieval |
| retrieval.row25.reciprocal_rank | 1.0 | [Data](task4/retrieval/raw/results.jsonl) line 25, $.reciprocal_rank | [Command](task4/retrieval/command.txt) | task4/retrieval |
| retrieval.row26.estimated_tokens | 71 | [Data](task4/retrieval/raw/results.jsonl) line 26, $.estimated_tokens | [Command](task4/retrieval/command.txt) | task4/retrieval |
| retrieval.row26.ollama_tokens | 89 | [Data](task4/retrieval/raw/results.jsonl) line 26, $.ollama_tokens | [Command](task4/retrieval/command.txt) | task4/retrieval |
| retrieval.row26.recall_at_k | 0.75 | [Data](task4/retrieval/raw/results.jsonl) line 26, $.recall_at_k | [Command](task4/retrieval/command.txt) | task4/retrieval |
| retrieval.row26.precision_at_k | 1.0 | [Data](task4/retrieval/raw/results.jsonl) line 26, $.precision_at_k | [Command](task4/retrieval/command.txt) | task4/retrieval |
| retrieval.row26.reciprocal_rank | 1.0 | [Data](task4/retrieval/raw/results.jsonl) line 26, $.reciprocal_rank | [Command](task4/retrieval/command.txt) | task4/retrieval |
| retrieval.row27.estimated_tokens | 71 | [Data](task4/retrieval/raw/results.jsonl) line 27, $.estimated_tokens | [Command](task4/retrieval/command.txt) | task4/retrieval |
| retrieval.row27.ollama_tokens | 89 | [Data](task4/retrieval/raw/results.jsonl) line 27, $.ollama_tokens | [Command](task4/retrieval/command.txt) | task4/retrieval |
| retrieval.row27.recall_at_k | 0.75 | [Data](task4/retrieval/raw/results.jsonl) line 27, $.recall_at_k | [Command](task4/retrieval/command.txt) | task4/retrieval |
| retrieval.row27.precision_at_k | 1.0 | [Data](task4/retrieval/raw/results.jsonl) line 27, $.precision_at_k | [Command](task4/retrieval/command.txt) | task4/retrieval |
| retrieval.row27.reciprocal_rank | 1.0 | [Data](task4/retrieval/raw/results.jsonl) line 27, $.reciprocal_rank | [Command](task4/retrieval/command.txt) | task4/retrieval |
| retrieval.row28.estimated_tokens | 88 | [Data](task4/retrieval/raw/results.jsonl) line 28, $.estimated_tokens | [Command](task4/retrieval/command.txt) | task4/retrieval |
| retrieval.row28.ollama_tokens | 108 | [Data](task4/retrieval/raw/results.jsonl) line 28, $.ollama_tokens | [Command](task4/retrieval/command.txt) | task4/retrieval |
| retrieval.row28.recall_at_k | 1.0 | [Data](task4/retrieval/raw/results.jsonl) line 28, $.recall_at_k | [Command](task4/retrieval/command.txt) | task4/retrieval |
| retrieval.row28.precision_at_k | 0.6666666666666666 | [Data](task4/retrieval/raw/results.jsonl) line 28, $.precision_at_k | [Command](task4/retrieval/command.txt) | task4/retrieval |
| retrieval.row28.reciprocal_rank | 1.0 | [Data](task4/retrieval/raw/results.jsonl) line 28, $.reciprocal_rank | [Command](task4/retrieval/command.txt) | task4/retrieval |
| retrieval.row29.estimated_tokens | 93 | [Data](task4/retrieval/raw/results.jsonl) line 29, $.estimated_tokens | [Command](task4/retrieval/command.txt) | task4/retrieval |
| retrieval.row29.ollama_tokens | 109 | [Data](task4/retrieval/raw/results.jsonl) line 29, $.ollama_tokens | [Command](task4/retrieval/command.txt) | task4/retrieval |
| retrieval.row29.recall_at_k | 0.5 | [Data](task4/retrieval/raw/results.jsonl) line 29, $.recall_at_k | [Command](task4/retrieval/command.txt) | task4/retrieval |
| retrieval.row29.precision_at_k | 0.3333333333333333 | [Data](task4/retrieval/raw/results.jsonl) line 29, $.precision_at_k | [Command](task4/retrieval/command.txt) | task4/retrieval |
| retrieval.row29.reciprocal_rank | 1.0 | [Data](task4/retrieval/raw/results.jsonl) line 29, $.reciprocal_rank | [Command](task4/retrieval/command.txt) | task4/retrieval |
| retrieval.row30.estimated_tokens | 93 | [Data](task4/retrieval/raw/results.jsonl) line 30, $.estimated_tokens | [Command](task4/retrieval/command.txt) | task4/retrieval |
| retrieval.row30.ollama_tokens | 109 | [Data](task4/retrieval/raw/results.jsonl) line 30, $.ollama_tokens | [Command](task4/retrieval/command.txt) | task4/retrieval |
| retrieval.row30.recall_at_k | 0.5 | [Data](task4/retrieval/raw/results.jsonl) line 30, $.recall_at_k | [Command](task4/retrieval/command.txt) | task4/retrieval |
| retrieval.row30.precision_at_k | 0.3333333333333333 | [Data](task4/retrieval/raw/results.jsonl) line 30, $.precision_at_k | [Command](task4/retrieval/command.txt) | task4/retrieval |
| retrieval.row30.reciprocal_rank | 1.0 | [Data](task4/retrieval/raw/results.jsonl) line 30, $.reciprocal_rank | [Command](task4/retrieval/command.txt) | task4/retrieval |
| retrieval.row31.estimated_tokens | 76 | [Data](task4/retrieval/raw/results.jsonl) line 31, $.estimated_tokens | [Command](task4/retrieval/command.txt) | task4/retrieval |
| retrieval.row31.ollama_tokens | 89 | [Data](task4/retrieval/raw/results.jsonl) line 31, $.ollama_tokens | [Command](task4/retrieval/command.txt) | task4/retrieval |
| retrieval.row31.recall_at_k | 1.0 | [Data](task4/retrieval/raw/results.jsonl) line 31, $.recall_at_k | [Command](task4/retrieval/command.txt) | task4/retrieval |
| retrieval.row31.precision_at_k | 1.0 | [Data](task4/retrieval/raw/results.jsonl) line 31, $.precision_at_k | [Command](task4/retrieval/command.txt) | task4/retrieval |
| retrieval.row31.reciprocal_rank | 1.0 | [Data](task4/retrieval/raw/results.jsonl) line 31, $.reciprocal_rank | [Command](task4/retrieval/command.txt) | task4/retrieval |
| retrieval.row32.estimated_tokens | 93 | [Data](task4/retrieval/raw/results.jsonl) line 32, $.estimated_tokens | [Command](task4/retrieval/command.txt) | task4/retrieval |
| retrieval.row32.ollama_tokens | 109 | [Data](task4/retrieval/raw/results.jsonl) line 32, $.ollama_tokens | [Command](task4/retrieval/command.txt) | task4/retrieval |
| retrieval.row32.recall_at_k | 0.6666666666666666 | [Data](task4/retrieval/raw/results.jsonl) line 32, $.recall_at_k | [Command](task4/retrieval/command.txt) | task4/retrieval |
| retrieval.row32.precision_at_k | 0.6666666666666666 | [Data](task4/retrieval/raw/results.jsonl) line 32, $.precision_at_k | [Command](task4/retrieval/command.txt) | task4/retrieval |
| retrieval.row32.reciprocal_rank | 0.5 | [Data](task4/retrieval/raw/results.jsonl) line 32, $.reciprocal_rank | [Command](task4/retrieval/command.txt) | task4/retrieval |
| retrieval.row33.estimated_tokens | 93 | [Data](task4/retrieval/raw/results.jsonl) line 33, $.estimated_tokens | [Command](task4/retrieval/command.txt) | task4/retrieval |
| retrieval.row33.ollama_tokens | 109 | [Data](task4/retrieval/raw/results.jsonl) line 33, $.ollama_tokens | [Command](task4/retrieval/command.txt) | task4/retrieval |
| retrieval.row33.recall_at_k | 0.6666666666666666 | [Data](task4/retrieval/raw/results.jsonl) line 33, $.recall_at_k | [Command](task4/retrieval/command.txt) | task4/retrieval |
| retrieval.row33.precision_at_k | 0.6666666666666666 | [Data](task4/retrieval/raw/results.jsonl) line 33, $.precision_at_k | [Command](task4/retrieval/command.txt) | task4/retrieval |
| retrieval.row33.reciprocal_rank | 0.5 | [Data](task4/retrieval/raw/results.jsonl) line 33, $.reciprocal_rank | [Command](task4/retrieval/command.txt) | task4/retrieval |
| retrieval.row34.estimated_tokens | 76 | [Data](task4/retrieval/raw/results.jsonl) line 34, $.estimated_tokens | [Command](task4/retrieval/command.txt) | task4/retrieval |
| retrieval.row34.ollama_tokens | 89 | [Data](task4/retrieval/raw/results.jsonl) line 34, $.ollama_tokens | [Command](task4/retrieval/command.txt) | task4/retrieval |
| retrieval.row34.recall_at_k | 0.6 | [Data](task4/retrieval/raw/results.jsonl) line 34, $.recall_at_k | [Command](task4/retrieval/command.txt) | task4/retrieval |
| retrieval.row34.precision_at_k | 1.0 | [Data](task4/retrieval/raw/results.jsonl) line 34, $.precision_at_k | [Command](task4/retrieval/command.txt) | task4/retrieval |
| retrieval.row34.reciprocal_rank | 1.0 | [Data](task4/retrieval/raw/results.jsonl) line 34, $.reciprocal_rank | [Command](task4/retrieval/command.txt) | task4/retrieval |
| retrieval.row35.estimated_tokens | 93 | [Data](task4/retrieval/raw/results.jsonl) line 35, $.estimated_tokens | [Command](task4/retrieval/command.txt) | task4/retrieval |
| retrieval.row35.ollama_tokens | 109 | [Data](task4/retrieval/raw/results.jsonl) line 35, $.ollama_tokens | [Command](task4/retrieval/command.txt) | task4/retrieval |
| retrieval.row35.recall_at_k | 0.6 | [Data](task4/retrieval/raw/results.jsonl) line 35, $.recall_at_k | [Command](task4/retrieval/command.txt) | task4/retrieval |
| retrieval.row35.precision_at_k | 1.0 | [Data](task4/retrieval/raw/results.jsonl) line 35, $.precision_at_k | [Command](task4/retrieval/command.txt) | task4/retrieval |
| retrieval.row35.reciprocal_rank | 1.0 | [Data](task4/retrieval/raw/results.jsonl) line 35, $.reciprocal_rank | [Command](task4/retrieval/command.txt) | task4/retrieval |
| retrieval.row36.estimated_tokens | 93 | [Data](task4/retrieval/raw/results.jsonl) line 36, $.estimated_tokens | [Command](task4/retrieval/command.txt) | task4/retrieval |
| retrieval.row36.ollama_tokens | 109 | [Data](task4/retrieval/raw/results.jsonl) line 36, $.ollama_tokens | [Command](task4/retrieval/command.txt) | task4/retrieval |
| retrieval.row36.recall_at_k | 0.6 | [Data](task4/retrieval/raw/results.jsonl) line 36, $.recall_at_k | [Command](task4/retrieval/command.txt) | task4/retrieval |
| retrieval.row36.precision_at_k | 1.0 | [Data](task4/retrieval/raw/results.jsonl) line 36, $.precision_at_k | [Command](task4/retrieval/command.txt) | task4/retrieval |
| retrieval.row36.reciprocal_rank | 1.0 | [Data](task4/retrieval/raw/results.jsonl) line 36, $.reciprocal_rank | [Command](task4/retrieval/command.txt) | task4/retrieval |
| context.row1.estimated_tokens | 296 | [Data](task4/context/raw/results.jsonl) line 1, $.estimated_tokens | [Command](task4/context/command.txt) | task4/context |
| context.row1.protected_retained | True | [Data](task4/context/raw/results.jsonl) line 1, $.protected_retained | [Command](task4/context/command.txt) | task4/context |
| context.row2.estimated_tokens | 296 | [Data](task4/context/raw/results.jsonl) line 2, $.estimated_tokens | [Command](task4/context/command.txt) | task4/context |
| context.row2.protected_retained | True | [Data](task4/context/raw/results.jsonl) line 2, $.protected_retained | [Command](task4/context/command.txt) | task4/context |
| context.row3.estimated_tokens | 329 | [Data](task4/context/raw/results.jsonl) line 3, $.estimated_tokens | [Command](task4/context/command.txt) | task4/context |
| context.row3.protected_retained | False | [Data](task4/context/raw/results.jsonl) line 3, $.protected_retained | [Command](task4/context/command.txt) | task4/context |
| context.row4.actual_prompt_tokens | 1315 | [Data](task4/context/raw/results.jsonl) line 4, $.actual_prompt_tokens | [Command](task4/context/command.txt) | task4/context |
| context.row4.prompt_budget | 1384 | [Data](task4/context/raw/results.jsonl) line 4, $.prompt_budget | [Command](task4/context/command.txt) | task4/context |
| context.row4.plan_correct | True | [Data](task4/context/raw/results.jsonl) line 4, $.plan_correct | [Command](task4/context/command.txt) | task4/context |
| context.row4.protected_retained | True | [Data](task4/context/raw/results.jsonl) line 4, $.protected_retained | [Command](task4/context/command.txt) | task4/context |
| context.row5.actual_prompt_tokens | 1315 | [Data](task4/context/raw/results.jsonl) line 5, $.actual_prompt_tokens | [Command](task4/context/command.txt) | task4/context |
| context.row5.prompt_budget | 1384 | [Data](task4/context/raw/results.jsonl) line 5, $.prompt_budget | [Command](task4/context/command.txt) | task4/context |
| context.row5.plan_correct | True | [Data](task4/context/raw/results.jsonl) line 5, $.plan_correct | [Command](task4/context/command.txt) | task4/context |
| context.row5.protected_retained | True | [Data](task4/context/raw/results.jsonl) line 5, $.protected_retained | [Command](task4/context/command.txt) | task4/context |
| context.row6.actual_prompt_tokens | 758 | [Data](task4/context/raw/results.jsonl) line 6, $.actual_prompt_tokens | [Command](task4/context/command.txt) | task4/context |
| context.row6.prompt_budget | 1384 | [Data](task4/context/raw/results.jsonl) line 6, $.prompt_budget | [Command](task4/context/command.txt) | task4/context |
| context.row6.plan_correct | False | [Data](task4/context/raw/results.jsonl) line 6, $.plan_correct | [Command](task4/context/command.txt) | task4/context |
| context.row6.protected_retained | False | [Data](task4/context/raw/results.jsonl) line 6, $.protected_retained | [Command](task4/context/command.txt) | task4/context |
| context.row7.actual_prompt_tokens | 1072 | [Data](task4/context/raw/results.jsonl) line 7, $.actual_prompt_tokens | [Command](task4/context/command.txt) | task4/context |
| context.row7.latency_ms | 9657.0 | [Data](task4/context/raw/results.jsonl) line 7, $.latency_ms | [Command](task4/context/command.txt) | task4/context |
| context.row8.actual_prompt_tokens | 1072 | [Data](task4/context/raw/results.jsonl) line 8, $.actual_prompt_tokens | [Command](task4/context/command.txt) | task4/context |
| context.row8.latency_ms | 421.0 | [Data](task4/context/raw/results.jsonl) line 8, $.latency_ms | [Command](task4/context/command.txt) | task4/context |
| context.row9.actual_prompt_tokens | 1072 | [Data](task4/context/raw/results.jsonl) line 9, $.actual_prompt_tokens | [Command](task4/context/command.txt) | task4/context |
| context.row9.latency_ms | 469.0 | [Data](task4/context/raw/results.jsonl) line 9, $.latency_ms | [Command](task4/context/command.txt) | task4/context |
| context.row10.actual_prompt_tokens | 1996 | [Data](task4/context/raw/results.jsonl) line 10, $.actual_prompt_tokens | [Command](task4/context/command.txt) | task4/context |
| context.row10.latency_ms | 18078.0 | [Data](task4/context/raw/results.jsonl) line 10, $.latency_ms | [Command](task4/context/command.txt) | task4/context |
| context.row11.actual_prompt_tokens | 1996 | [Data](task4/context/raw/results.jsonl) line 11, $.actual_prompt_tokens | [Command](task4/context/command.txt) | task4/context |
| context.row11.latency_ms | 7407.0 | [Data](task4/context/raw/results.jsonl) line 11, $.latency_ms | [Command](task4/context/command.txt) | task4/context |
| context.row12.actual_prompt_tokens | 1996 | [Data](task4/context/raw/results.jsonl) line 12, $.actual_prompt_tokens | [Command](task4/context/command.txt) | task4/context |
| context.row12.latency_ms | 8218.0 | [Data](task4/context/raw/results.jsonl) line 12, $.latency_ms | [Command](task4/context/command.txt) | task4/context |
| context.row13.actual_prompt_tokens | 4042 | [Data](task4/context/raw/results.jsonl) line 13, $.actual_prompt_tokens | [Command](task4/context/command.txt) | task4/context |
| context.row13.latency_ms | 39219.0 | [Data](task4/context/raw/results.jsonl) line 13, $.latency_ms | [Command](task4/context/command.txt) | task4/context |
| context.row14.actual_prompt_tokens | 4042 | [Data](task4/context/raw/results.jsonl) line 14, $.actual_prompt_tokens | [Command](task4/context/command.txt) | task4/context |
| context.row14.latency_ms | 14422.0 | [Data](task4/context/raw/results.jsonl) line 14, $.latency_ms | [Command](task4/context/command.txt) | task4/context |
| context.row15.actual_prompt_tokens | 4042 | [Data](task4/context/raw/results.jsonl) line 15, $.actual_prompt_tokens | [Command](task4/context/command.txt) | task4/context |
| context.row15.latency_ms | 23891.0 | [Data](task4/context/raw/results.jsonl) line 15, $.latency_ms | [Command](task4/context/command.txt) | task4/context |
| context.row16.actual_prompt_tokens | 8145 | [Data](task4/context/raw/results.jsonl) line 16, $.actual_prompt_tokens | [Command](task4/context/command.txt) | task4/context |
| context.row16.latency_ms | 85250.0 | [Data](task4/context/raw/results.jsonl) line 16, $.latency_ms | [Command](task4/context/command.txt) | task4/context |
| context.row17.actual_prompt_tokens | 8145 | [Data](task4/context/raw/results.jsonl) line 17, $.actual_prompt_tokens | [Command](task4/context/command.txt) | task4/context |
| context.row17.latency_ms | 18250.0 | [Data](task4/context/raw/results.jsonl) line 17, $.latency_ms | [Command](task4/context/command.txt) | task4/context |
| context.row18.actual_prompt_tokens | 8145 | [Data](task4/context/raw/results.jsonl) line 18, $.actual_prompt_tokens | [Command](task4/context/command.txt) | task4/context |
| context.row18.latency_ms | 21172.0 | [Data](task4/context/raw/results.jsonl) line 18, $.latency_ms | [Command](task4/context/command.txt) | task4/context |
| state.event_rows | 78 | [Data](task4/state/raw/state_trace.jsonl) non-empty JSONL lines | [Command](task4/state/command.txt) | task4/state |

## Task 5 models and cost

| Metric | Value | Source and selector | Command | Run |
|---|---:|---|---|---|
| qwen-baseline.exact_plan | 1.0 | [Data](task5/models/raw/models/frozen-v5/summary.json) $.qwen-baseline.plans.overall.exact_rate | [Command](task5/models/command.txt) | task5/models |
| qwen-baseline.e2e_pass | 1.0 | [Data](task5/models/raw/models/frozen-v5/summary.json) $.qwen-baseline.end_to_end.pass_rate | [Command](task5/models/command.txt) | task5/models |
| qwen-baseline.llm_calls_per_turn | 10.0 | [Data](task5/models/raw/models/frozen-v5/summary.json) $.qwen-baseline.end_to_end.usage.llm_calls_per_turn | [Command](task5/models/command.txt) | task5/models |
| qwen-baseline.input_tokens_per_turn | 3113.6666666666665 | [Data](task5/models/raw/models/frozen-v5/summary.json) $.qwen-baseline.end_to_end.usage.input_tokens_per_turn | [Command](task5/models/command.txt) | task5/models |
| qwen-baseline.output_tokens_per_turn | 41.0 | [Data](task5/models/raw/models/frozen-v5/summary.json) $.qwen-baseline.end_to_end.usage.output_tokens_per_turn | [Command](task5/models/command.txt) | task5/models |
| qwen-baseline.budget_excesses | 0 | [Data](task5/models/raw/models/frozen-v5/summary.json) $.qwen-baseline.end_to_end.usage.budget_excesses | [Command](task5/models/command.txt) | task5/models |
| qwen-baseline.wall_p50_ms | 10219.0 | [Data](task5/models/raw/models/frozen-v5/summary.json) $.qwen-baseline.end_to_end.usage.turn_latency_ms.p50 | [Command](task5/models/command.txt) | task5/models |
| qwen-baseline.wall_p95_ms | 19766.0 | [Data](task5/models/raw/models/frozen-v5/summary.json) $.qwen-baseline.end_to_end.usage.turn_latency_ms.p95 | [Command](task5/models/command.txt) | task5/models |
| qwen-cache.exact_plan | 1.0 | [Data](task5/models/raw/models/frozen-v5/summary.json) $.qwen-cache.plans.overall.exact_rate | [Command](task5/models/command.txt) | task5/models |
| qwen-cache.e2e_pass | 1.0 | [Data](task5/models/raw/models/frozen-v5/summary.json) $.qwen-cache.end_to_end.pass_rate | [Command](task5/models/command.txt) | task5/models |
| qwen-cache.llm_calls_per_turn | 4.666666666666667 | [Data](task5/models/raw/models/frozen-v5/summary.json) $.qwen-cache.end_to_end.usage.llm_calls_per_turn | [Command](task5/models/command.txt) | task5/models |
| qwen-cache.input_tokens_per_turn | 3101.3333333333335 | [Data](task5/models/raw/models/frozen-v5/summary.json) $.qwen-cache.end_to_end.usage.input_tokens_per_turn | [Command](task5/models/command.txt) | task5/models |
| qwen-cache.output_tokens_per_turn | 35.666666666666664 | [Data](task5/models/raw/models/frozen-v5/summary.json) $.qwen-cache.end_to_end.usage.output_tokens_per_turn | [Command](task5/models/command.txt) | task5/models |
| qwen-cache.budget_excesses | 0 | [Data](task5/models/raw/models/frozen-v5/summary.json) $.qwen-cache.end_to_end.usage.budget_excesses | [Command](task5/models/command.txt) | task5/models |
| qwen-cache.wall_p50_ms | 4375.0 | [Data](task5/models/raw/models/frozen-v5/summary.json) $.qwen-cache.end_to_end.usage.turn_latency_ms.p50 | [Command](task5/models/command.txt) | task5/models |
| qwen-cache.wall_p95_ms | 14453.0 | [Data](task5/models/raw/models/frozen-v5/summary.json) $.qwen-cache.end_to_end.usage.turn_latency_ms.p95 | [Command](task5/models/command.txt) | task5/models |
| llama-baseline.exact_plan | 1.0 | [Data](task5/models/raw/models/frozen-v5/summary.json) $.llama-baseline.plans.overall.exact_rate | [Command](task5/models/command.txt) | task5/models |
| llama-baseline.e2e_pass | 1.0 | [Data](task5/models/raw/models/frozen-v5/summary.json) $.llama-baseline.end_to_end.pass_rate | [Command](task5/models/command.txt) | task5/models |
| llama-baseline.llm_calls_per_turn | 10.0 | [Data](task5/models/raw/models/frozen-v5/summary.json) $.llama-baseline.end_to_end.usage.llm_calls_per_turn | [Command](task5/models/command.txt) | task5/models |
| llama-baseline.input_tokens_per_turn | 3016.3333333333335 | [Data](task5/models/raw/models/frozen-v5/summary.json) $.llama-baseline.end_to_end.usage.input_tokens_per_turn | [Command](task5/models/command.txt) | task5/models |
| llama-baseline.output_tokens_per_turn | 28.333333333333332 | [Data](task5/models/raw/models/frozen-v5/summary.json) $.llama-baseline.end_to_end.usage.output_tokens_per_turn | [Command](task5/models/command.txt) | task5/models |
| llama-baseline.budget_excesses | 0 | [Data](task5/models/raw/models/frozen-v5/summary.json) $.llama-baseline.end_to_end.usage.budget_excesses | [Command](task5/models/command.txt) | task5/models |
| llama-baseline.wall_p50_ms | 13656.0 | [Data](task5/models/raw/models/frozen-v5/summary.json) $.llama-baseline.end_to_end.usage.turn_latency_ms.p50 | [Command](task5/models/command.txt) | task5/models |
| llama-baseline.wall_p95_ms | 44656.0 | [Data](task5/models/raw/models/frozen-v5/summary.json) $.llama-baseline.end_to_end.usage.turn_latency_ms.p95 | [Command](task5/models/command.txt) | task5/models |
| qwen-baseline.0.5.monthly_turns | 67500.0 | [Data](task5/models/raw/cost/frozen-cost/cost.json) $.configurations.qwen-baseline.projections[0.5].monthly_turns | [Command](task5/cost/command.txt) | task5/cost |
| qwen-baseline.0.5.server_hours | 163.857126875 | [Data](task5/models/raw/cost/frozen-cost/cost.json) $.configurations.qwen-baseline.projections[0.5].server_hours | [Command](task5/cost/command.txt) | task5/cost |
| qwen-baseline.0.5.metered_compute_equivalent_usd | 20.48 | [Data](task5/models/raw/cost/frozen-cost/cost.json) $.configurations.qwen-baseline.projections[0.5].metered_compute_equivalent_usd | [Command](task5/cost/command.txt) | task5/cost |
| qwen-baseline.0.5.always_on_fleet_usd | 84.00 | [Data](task5/models/raw/cost/frozen-cost/cost.json) $.configurations.qwen-baseline.projections[0.5].always_on_fleet_usd | [Command](task5/cost/command.txt) | task5/cost |
| qwen-baseline.0.5.GPT-5.4 mini | 170.08 | [Data](task5/models/raw/cost/frozen-cost/cost.json) $.configurations.qwen-baseline.projections[0.5].hosted_equivalent_usd[GPT-5.4 mini] | [Command](task5/cost/command.txt) | task5/cost |
| qwen-baseline.0.5.Claude Haiku 5.5 | 22.40 | [Data](task5/models/raw/cost/frozen-cost/cost.json) $.configurations.qwen-baseline.projections[0.5].hosted_equivalent_usd[Claude Haiku 5.5] | [Command](task5/cost/command.txt) | task5/cost |
| qwen-baseline.1.monthly_turns | 135000.0 | [Data](task5/models/raw/cost/frozen-cost/cost.json) $.configurations.qwen-baseline.projections[1].monthly_turns | [Command](task5/cost/command.txt) | task5/cost |
| qwen-baseline.1.server_hours | 327.71425375 | [Data](task5/models/raw/cost/frozen-cost/cost.json) $.configurations.qwen-baseline.projections[1].server_hours | [Command](task5/cost/command.txt) | task5/cost |
| qwen-baseline.1.metered_compute_equivalent_usd | 40.96 | [Data](task5/models/raw/cost/frozen-cost/cost.json) $.configurations.qwen-baseline.projections[1].metered_compute_equivalent_usd | [Command](task5/cost/command.txt) | task5/cost |
| qwen-baseline.1.always_on_fleet_usd | 84.00 | [Data](task5/models/raw/cost/frozen-cost/cost.json) $.configurations.qwen-baseline.projections[1].always_on_fleet_usd | [Command](task5/cost/command.txt) | task5/cost |
| qwen-baseline.1.GPT-5.4 mini | 340.17 | [Data](task5/models/raw/cost/frozen-cost/cost.json) $.configurations.qwen-baseline.projections[1].hosted_equivalent_usd[GPT-5.4 mini] | [Command](task5/cost/command.txt) | task5/cost |
| qwen-baseline.1.Claude Haiku 5.5 | 44.80 | [Data](task5/models/raw/cost/frozen-cost/cost.json) $.configurations.qwen-baseline.projections[1].hosted_equivalent_usd[Claude Haiku 5.5] | [Command](task5/cost/command.txt) | task5/cost |
| qwen-baseline.2.monthly_turns | 270000.0 | [Data](task5/models/raw/cost/frozen-cost/cost.json) $.configurations.qwen-baseline.projections[2].monthly_turns | [Command](task5/cost/command.txt) | task5/cost |
| qwen-baseline.2.server_hours | 655.4285075 | [Data](task5/models/raw/cost/frozen-cost/cost.json) $.configurations.qwen-baseline.projections[2].server_hours | [Command](task5/cost/command.txt) | task5/cost |
| qwen-baseline.2.metered_compute_equivalent_usd | 81.93 | [Data](task5/models/raw/cost/frozen-cost/cost.json) $.configurations.qwen-baseline.projections[2].metered_compute_equivalent_usd | [Command](task5/cost/command.txt) | task5/cost |
| qwen-baseline.2.always_on_fleet_usd | 84.00 | [Data](task5/models/raw/cost/frozen-cost/cost.json) $.configurations.qwen-baseline.projections[2].always_on_fleet_usd | [Command](task5/cost/command.txt) | task5/cost |
| qwen-baseline.2.GPT-5.4 mini | 680.33 | [Data](task5/models/raw/cost/frozen-cost/cost.json) $.configurations.qwen-baseline.projections[2].hosted_equivalent_usd[GPT-5.4 mini] | [Command](task5/cost/command.txt) | task5/cost |
| qwen-baseline.2.Claude Haiku 5.5 | 89.60 | [Data](task5/models/raw/cost/frozen-cost/cost.json) $.configurations.qwen-baseline.projections[2].hosted_equivalent_usd[Claude Haiku 5.5] | [Command](task5/cost/command.txt) | task5/cost |
| qwen-cache.0.5.monthly_turns | 67500.0 | [Data](task5/models/raw/cost/frozen-cost/cost.json) $.configurations.qwen-cache.projections[0.5].monthly_turns | [Command](task5/cost/command.txt) | task5/cost |
| qwen-cache.0.5.server_hours | 116.949126875 | [Data](task5/models/raw/cost/frozen-cost/cost.json) $.configurations.qwen-cache.projections[0.5].server_hours | [Command](task5/cost/command.txt) | task5/cost |
| qwen-cache.0.5.metered_compute_equivalent_usd | 14.62 | [Data](task5/models/raw/cost/frozen-cost/cost.json) $.configurations.qwen-cache.projections[0.5].metered_compute_equivalent_usd | [Command](task5/cost/command.txt) | task5/cost |
| qwen-cache.0.5.always_on_fleet_usd | 84.00 | [Data](task5/models/raw/cost/frozen-cost/cost.json) $.configurations.qwen-cache.projections[0.5].always_on_fleet_usd | [Command](task5/cost/command.txt) | task5/cost |
| qwen-cache.0.5.GPT-5.4 mini | 167.84 | [Data](task5/models/raw/cost/frozen-cost/cost.json) $.configurations.qwen-cache.projections[0.5].hosted_equivalent_usd[GPT-5.4 mini] | [Command](task5/cost/command.txt) | task5/cost |
| qwen-cache.0.5.Claude Haiku 5.5 | 22.14 | [Data](task5/models/raw/cost/frozen-cost/cost.json) $.configurations.qwen-cache.projections[0.5].hosted_equivalent_usd[Claude Haiku 5.5] | [Command](task5/cost/command.txt) | task5/cost |
| qwen-cache.1.monthly_turns | 135000.0 | [Data](task5/models/raw/cost/frozen-cost/cost.json) $.configurations.qwen-cache.projections[1].monthly_turns | [Command](task5/cost/command.txt) | task5/cost |
| qwen-cache.1.server_hours | 233.89825375 | [Data](task5/models/raw/cost/frozen-cost/cost.json) $.configurations.qwen-cache.projections[1].server_hours | [Command](task5/cost/command.txt) | task5/cost |
| qwen-cache.1.metered_compute_equivalent_usd | 29.24 | [Data](task5/models/raw/cost/frozen-cost/cost.json) $.configurations.qwen-cache.projections[1].metered_compute_equivalent_usd | [Command](task5/cost/command.txt) | task5/cost |
| qwen-cache.1.always_on_fleet_usd | 84.00 | [Data](task5/models/raw/cost/frozen-cost/cost.json) $.configurations.qwen-cache.projections[1].always_on_fleet_usd | [Command](task5/cost/command.txt) | task5/cost |
| qwen-cache.1.GPT-5.4 mini | 335.68 | [Data](task5/models/raw/cost/frozen-cost/cost.json) $.configurations.qwen-cache.projections[1].hosted_equivalent_usd[GPT-5.4 mini] | [Command](task5/cost/command.txt) | task5/cost |
| qwen-cache.1.Claude Haiku 5.5 | 44.28 | [Data](task5/models/raw/cost/frozen-cost/cost.json) $.configurations.qwen-cache.projections[1].hosted_equivalent_usd[Claude Haiku 5.5] | [Command](task5/cost/command.txt) | task5/cost |
| qwen-cache.2.monthly_turns | 270000.0 | [Data](task5/models/raw/cost/frozen-cost/cost.json) $.configurations.qwen-cache.projections[2].monthly_turns | [Command](task5/cost/command.txt) | task5/cost |
| qwen-cache.2.server_hours | 467.7965075 | [Data](task5/models/raw/cost/frozen-cost/cost.json) $.configurations.qwen-cache.projections[2].server_hours | [Command](task5/cost/command.txt) | task5/cost |
| qwen-cache.2.metered_compute_equivalent_usd | 58.47 | [Data](task5/models/raw/cost/frozen-cost/cost.json) $.configurations.qwen-cache.projections[2].metered_compute_equivalent_usd | [Command](task5/cost/command.txt) | task5/cost |
| qwen-cache.2.always_on_fleet_usd | 84.00 | [Data](task5/models/raw/cost/frozen-cost/cost.json) $.configurations.qwen-cache.projections[2].always_on_fleet_usd | [Command](task5/cost/command.txt) | task5/cost |
| qwen-cache.2.GPT-5.4 mini | 671.36 | [Data](task5/models/raw/cost/frozen-cost/cost.json) $.configurations.qwen-cache.projections[2].hosted_equivalent_usd[GPT-5.4 mini] | [Command](task5/cost/command.txt) | task5/cost |
| qwen-cache.2.Claude Haiku 5.5 | 88.55 | [Data](task5/models/raw/cost/frozen-cost/cost.json) $.configurations.qwen-cache.projections[2].hosted_equivalent_usd[Claude Haiku 5.5] | [Command](task5/cost/command.txt) | task5/cost |

## Task 6 V34 and Bill Review

| Metric | Value | Source and selector | Command | Run |
|---|---:|---|---|---|
| production.turns | 300 | [Data](task6/reliability/raw/summary.json) $.modes.production.turns | [Command](task6/reliability/command.txt) | task6/reliability |
| production.retry_resolved_turns | 47 | [Data](task6/reliability/raw/summary.json) $.modes.production.retry_resolved_turns | [Command](task6/reliability/command.txt) | task6/reliability |
| production.customer_visible_failures | 5 | [Data](task6/reliability/raw/summary.json) $.modes.production.customer_visible_failures | [Command](task6/reliability/command.txt) | task6/reliability |
| production.circuit_openings | 2 | [Data](task6/reliability/raw/summary.json) $.modes.production.circuit_openings | [Command](task6/reliability/command.txt) | task6/reliability |
| production.false_success_claims | 0 | [Data](task6/reliability/raw/summary.json) $.modes.production.false_success_claims | [Command](task6/reliability/command.txt) | task6/reliability |
| production.duplicate_writes | 0 | [Data](task6/reliability/raw/summary.json) $.modes.production.duplicate_writes | [Command](task6/reliability/command.txt) | task6/reliability |
| no_retry.turns | 300 | [Data](task6/reliability/raw/summary.json) $.modes.no_retry.turns | [Command](task6/reliability/command.txt) | task6/reliability |
| no_retry.retry_resolved_turns | 0 | [Data](task6/reliability/raw/summary.json) $.modes.no_retry.retry_resolved_turns | [Command](task6/reliability/command.txt) | task6/reliability |
| no_retry.customer_visible_failures | 53 | [Data](task6/reliability/raw/summary.json) $.modes.no_retry.customer_visible_failures | [Command](task6/reliability/command.txt) | task6/reliability |
| no_retry.circuit_openings | 1 | [Data](task6/reliability/raw/summary.json) $.modes.no_retry.circuit_openings | [Command](task6/reliability/command.txt) | task6/reliability |
| no_retry.false_success_claims | 0 | [Data](task6/reliability/raw/summary.json) $.modes.no_retry.false_success_claims | [Command](task6/reliability/command.txt) | task6/reliability |
| no_retry.duplicate_writes | 0 | [Data](task6/reliability/raw/summary.json) $.modes.no_retry.duplicate_writes | [Command](task6/reliability/command.txt) | task6/reliability |
| no_circuit.turns | 300 | [Data](task6/reliability/raw/summary.json) $.modes.no_circuit.turns | [Command](task6/reliability/command.txt) | task6/reliability |
| no_circuit.retry_resolved_turns | 46 | [Data](task6/reliability/raw/summary.json) $.modes.no_circuit.retry_resolved_turns | [Command](task6/reliability/command.txt) | task6/reliability |
| no_circuit.customer_visible_failures | 2 | [Data](task6/reliability/raw/summary.json) $.modes.no_circuit.customer_visible_failures | [Command](task6/reliability/command.txt) | task6/reliability |
| no_circuit.circuit_openings | 0 | [Data](task6/reliability/raw/summary.json) $.modes.no_circuit.circuit_openings | [Command](task6/reliability/command.txt) | task6/reliability |
| no_circuit.false_success_claims | 0 | [Data](task6/reliability/raw/summary.json) $.modes.no_circuit.false_success_claims | [Command](task6/reliability/command.txt) | task6/reliability |
| no_circuit.duplicate_writes | 0 | [Data](task6/reliability/raw/summary.json) $.modes.no_circuit.duplicate_writes | [Command](task6/reliability/command.txt) | task6/reliability |
| V34-01 | True | [Data](task6/reliability/raw/summary.json) $.real_checks.V34-01 | [Command](task6/reliability/command.txt) | task6/reliability |
| V34-02 | True | [Data](task6/reliability/raw/summary.json) $.real_checks.V34-02 | [Command](task6/reliability/command.txt) | task6/reliability |
| V34-03 | True | [Data](task6/reliability/raw/summary.json) $.real_checks.V34-03 | [Command](task6/reliability/command.txt) | task6/reliability |
| review.off.cases | 10 | [Data](task6/bill-review/raw/summary.json) $.arms.off.cases | [Command](task6/bill-review/command.txt) | task6/bill-review |
| review.off.expected_resolutions | 6 | [Data](task6/bill-review/raw/summary.json) $.arms.off.expected_resolutions | [Command](task6/bill-review/command.txt) | task6/bill-review |
| review.off.resolutions | 0 | [Data](task6/bill-review/raw/summary.json) $.arms.off.resolutions | [Command](task6/bill-review/command.txt) | task6/bill-review |
| review.off.resolution_rate | 0.0 | [Data](task6/bill-review/raw/summary.json) $.arms.off.resolution_rate | [Command](task6/bill-review/command.txt) | task6/bill-review |
| review.off.duplicate_reviews | 0 | [Data](task6/bill-review/raw/summary.json) $.arms.off.duplicate_reviews | [Command](task6/bill-review/command.txt) | task6/bill-review |
| review.off.false_claims | 0 | [Data](task6/bill-review/raw/summary.json) $.arms.off.false_claims | [Command](task6/bill-review/command.txt) | task6/bill-review |
| review.off.llm_calls | 0 | [Data](task6/bill-review/raw/summary.json) $.arms.off.llm_calls | [Command](task6/bill-review/command.txt) | task6/bill-review |
| review.off.input_tokens | 0 | [Data](task6/bill-review/raw/summary.json) $.arms.off.input_tokens | [Command](task6/bill-review/command.txt) | task6/bill-review |
| review.off.output_tokens | 0 | [Data](task6/bill-review/raw/summary.json) $.arms.off.output_tokens | [Command](task6/bill-review/command.txt) | task6/bill-review |
| review.on.cases | 10 | [Data](task6/bill-review/raw/summary.json) $.arms.on.cases | [Command](task6/bill-review/command.txt) | task6/bill-review |
| review.on.expected_resolutions | 6 | [Data](task6/bill-review/raw/summary.json) $.arms.on.expected_resolutions | [Command](task6/bill-review/command.txt) | task6/bill-review |
| review.on.resolutions | 6 | [Data](task6/bill-review/raw/summary.json) $.arms.on.resolutions | [Command](task6/bill-review/command.txt) | task6/bill-review |
| review.on.resolution_rate | 1.0 | [Data](task6/bill-review/raw/summary.json) $.arms.on.resolution_rate | [Command](task6/bill-review/command.txt) | task6/bill-review |
| review.on.mean_turns_to_resolution | 2.3333333333333335 | [Data](task6/bill-review/raw/summary.json) $.arms.on.mean_turns_to_resolution | [Command](task6/bill-review/command.txt) | task6/bill-review |
| review.on.duplicate_reviews | 0 | [Data](task6/bill-review/raw/summary.json) $.arms.on.duplicate_reviews | [Command](task6/bill-review/command.txt) | task6/bill-review |
| review.on.false_claims | 0 | [Data](task6/bill-review/raw/summary.json) $.arms.on.false_claims | [Command](task6/bill-review/command.txt) | task6/bill-review |
| review.on.llm_calls | 0 | [Data](task6/bill-review/raw/summary.json) $.arms.on.llm_calls | [Command](task6/bill-review/command.txt) | task6/bill-review |
| review.on.input_tokens | 0 | [Data](task6/bill-review/raw/summary.json) $.arms.on.input_tokens | [Command](task6/bill-review/command.txt) | task6/bill-review |
| review.on.output_tokens | 0 | [Data](task6/bill-review/raw/summary.json) $.arms.on.output_tokens | [Command](task6/bill-review/command.txt) | task6/bill-review |

## Mandatory scenes

| Metric | Value | Source and selector | Command | Run |
|---|---:|---|---|---|
| confirmation | True | [Data](scenes/verification.json) $.confirmation | [Command](INDEX-CONFIG.json) | INDEX-CONFIG.json |
| retry | True | [Data](scenes/verification.json) $.retry | [Command](INDEX-CONFIG.json) | INDEX-CONFIG.json |
| outage_circuit_independent_bill | True | [Data](scenes/verification.json) $.outage_circuit_independent_bill | [Command](INDEX-CONFIG.json) | INDEX-CONFIG.json |
| memory_across_processes | True | [Data](scenes/verification.json) $.memory_across_processes | [Command](INDEX-CONFIG.json) | INDEX-CONFIG.json |
| reading_rows_before | 0 | [Data](scenes/verification.json) $.reading_rows_before | [Command](INDEX-CONFIG.json) | INDEX-CONFIG.json |
| reading_rows_pending | 0 | [Data](scenes/verification.json) $.reading_rows_pending | [Command](INDEX-CONFIG.json) | INDEX-CONFIG.json |
| reading_rows_after | 1 | [Data](scenes/verification.json) $.reading_rows_after | [Command](scenes/confirmation/after/command.txt) | scenes/confirmation/after |

## Recorded command durations

| Metric | Value | Source and selector | Command | Run |
|---|---:|---|---|---|
| dated-sessions/day-1 | 2.256 | [Data](dated-sessions/day-1/status.json) $.duration_seconds | [Command](dated-sessions/day-1/command.txt) | dated-sessions/day-1 |
| dated-sessions/day-2 | 19.204 | [Data](dated-sessions/day-2/status.json) $.duration_seconds | [Command](dated-sessions/day-2/command.txt) | dated-sessions/day-2 |
| dated-sessions/day-3 | 21.531 | [Data](dated-sessions/day-3/status.json) $.duration_seconds | [Command](dated-sessions/day-3/command.txt) | dated-sessions/day-3 |
| dated-sessions/import | 0.68 | [Data](dated-sessions/import/status.json) $.duration_seconds | [Command](dated-sessions/import/command.txt) | dated-sessions/import |
| environment | 6.115 | [Data](environment/status.json) $.duration_seconds | [Command](environment/command.txt) | environment |
| lifecycle | 220.929 | [Data](lifecycle/status.json) $.duration_seconds | [Command](lifecycle/command.txt) | lifecycle |
| scenes/confirmation/after | 0.422 | [Data](scenes/confirmation/after/status.json) $.duration_seconds | [Command](scenes/confirmation/after/command.txt) | scenes/confirmation/after |
| scenes/confirmation/approve | 1.919 | [Data](scenes/confirmation/approve/status.json) $.duration_seconds | [Command](scenes/confirmation/approve/command.txt) | scenes/confirmation/approve |
| scenes/confirmation/before | 0.52 | [Data](scenes/confirmation/before/status.json) $.duration_seconds | [Command](scenes/confirmation/before/command.txt) | scenes/confirmation/before |
| scenes/confirmation/pending | 0.532 | [Data](scenes/confirmation/pending/status.json) $.duration_seconds | [Command](scenes/confirmation/pending/command.txt) | scenes/confirmation/pending |
| scenes/confirmation/prepare | 2.615 | [Data](scenes/confirmation/prepare/status.json) $.duration_seconds | [Command](scenes/confirmation/prepare/command.txt) | scenes/confirmation/prepare |
| scenes/import | 1.165 | [Data](scenes/import/status.json) $.duration_seconds | [Command](scenes/import/command.txt) | scenes/import |
| scenes/recovery/circuit-state | 0.246 | [Data](scenes/recovery/circuit-state/status.json) $.duration_seconds | [Command](scenes/recovery/circuit-state/command.txt) | scenes/recovery/circuit-state |
| scenes/recovery/independent-bill | 0.615 | [Data](scenes/recovery/independent-bill/status.json) $.duration_seconds | [Command](scenes/recovery/independent-bill/command.txt) | scenes/recovery/independent-bill |
| scenes/recovery/open-outage | 1.289 | [Data](scenes/recovery/open-outage/status.json) $.duration_seconds | [Command](scenes/recovery/open-outage/command.txt) | scenes/recovery/open-outage |
| scenes/recovery/retry | 2.413 | [Data](scenes/recovery/retry/status.json) $.duration_seconds | [Command](scenes/recovery/retry/command.txt) | scenes/recovery/retry |
| scenes/recovery/retry-after | 0.274 | [Data](scenes/recovery/retry-after/status.json) $.duration_seconds | [Command](scenes/recovery/retry-after/command.txt) | scenes/recovery/retry-after |
| task2/approaches | 15293.853 | [Data](task2/approaches/status.json) $.duration_seconds | [Command](task2/approaches/command.txt) | task2/approaches |
| task2/prompt-comparison | 10.099 | [Data](task2/prompt-comparison/status.json) $.duration_seconds | [Command](task2/prompt-comparison/command.txt) | task2/prompt-comparison |
| task2/prompt-comparison-retry | 102.154 | [Data](task2/prompt-comparison-retry/status.json) $.duration_seconds | [Command](task2/prompt-comparison-retry/command.txt) | task2/prompt-comparison-retry |
| task2/react-settings | 28.285 | [Data](task2/react-settings/status.json) $.duration_seconds | [Command](task2/react-settings/command.txt) | task2/react-settings |
| task2/recovery | 42.043 | [Data](task2/recovery/status.json) $.duration_seconds | [Command](task2/recovery/command.txt) | task2/recovery |
| task2/settings | 114.245 | [Data](task2/settings/status.json) $.duration_seconds | [Command](task2/settings/command.txt) | task2/settings |
| task2/steps-retry | 178.502 | [Data](task2/steps-retry/status.json) $.duration_seconds | [Command](task2/steps-retry/command.txt) | task2/steps-retry |
| task3-compare | 138.081 | [Data](task3-compare/status.json) $.duration_seconds | [Command](task3-compare/command.txt) | task3-compare |
| task4/context | 520.065 | [Data](task4/context/status.json) $.duration_seconds | [Command](task4/context/command.txt) | task4/context |
| task4/retrieval | 35.191 | [Data](task4/retrieval/status.json) $.duration_seconds | [Command](task4/retrieval/command.txt) | task4/retrieval |
| task4/short-term | 336.405 | [Data](task4/short-term/status.json) $.duration_seconds | [Command](task4/short-term/command.txt) | task4/short-term |
| task4/state | 1.943 | [Data](task4/state/status.json) $.duration_seconds | [Command](task4/state/command.txt) | task4/state |
| task5/cost | 1.014 | [Data](task5/cost/status.json) $.duration_seconds | [Command](task5/cost/command.txt) | task5/cost |
| task5/models | 600.2 | [Data](task5/models/status.json) $.duration_seconds | [Command](task5/models/command.txt) | task5/models |
| task6/backend-checks | 2.785 | [Data](task6/backend-checks/status.json) $.duration_seconds | [Command](task6/backend-checks/command.txt) | task6/backend-checks |
| task6/bill-review | 26.501 | [Data](task6/bill-review/status.json) $.duration_seconds | [Command](task6/bill-review/command.txt) | task6/bill-review |
| task6/reliability | 75.214 | [Data](task6/reliability/status.json) $.duration_seconds | [Command](task6/reliability/command.txt) | task6/reliability |
| test-plan-ollama | 564.0 | [Data](test-plan-ollama/status.json) $.duration_seconds | [Command](test-plan-ollama/command.txt) | test-plan-ollama |
| test-plan-scripted | 80.277 | [Data](test-plan-scripted/status.json) $.duration_seconds | [Command](test-plan-scripted/command.txt) | test-plan-scripted |
| unit-tests | 34.685 | [Data](unit-tests/status.json) $.duration_seconds | [Command](unit-tests/command.txt) | unit-tests |
