# Task 2 experiment summary

Raw SHA-256 8e34b2abd55fd39d09800d29c8ec746a058f91191bcab7eeb20cc6688e8104ee

45 attempt records. 0 incomplete trials excluded.

See [summary.json](summary.json) for all metrics, category breakdowns and seed variances.

| Prompt | Approach | Temperature | Seed | Limit | JSON | Recovery | Scope | Trials | Exact | Valid | Kind F1 | Slots | Unsafe accepted | p95 ms |
|---|---|---:|---:|---:|---|---|---|---:|---:|---:|---:|---:|---:|---:|
| v5 | few_shot | 0.0 | 34 | 512 | on | none | overall | 9 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0 |
| v5 | few_shot | 0.0 | 34 | 512 | on | none | malformed_recovery | 1 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0 |
| v5 | few_shot | 0.0 | 34 | 512 | on | none | missing_detail | 4 | 0.0% | 0.0% | 0.0% | — | 0.0% | 0 |
| v5 | few_shot | 0.0 | 34 | 512 | on | none | multi_request | 4 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0 |
| v5 | few_shot | 0.0 | 34 | 512 | on | plain_retry | overall | 9 | 55.6% | 55.6% | 84.6% | 100.0% | 0.0% | 38750.0 |
| v5 | few_shot | 0.0 | 34 | 512 | on | plain_retry | malformed_recovery | 1 | 100.0% | 100.0% | 100.0% | 100.0% | 0.0% | 22219.0 |
| v5 | few_shot | 0.0 | 34 | 512 | on | plain_retry | missing_detail | 4 | 0.0% | 0.0% | 0.0% | — | 0.0% | 12719.0 |
| v5 | few_shot | 0.0 | 34 | 512 | on | plain_retry | multi_request | 4 | 100.0% | 100.0% | 100.0% | 100.0% | 0.0% | 38750.0 |
| v5 | few_shot | 0.0 | 34 | 512 | on | repair_with_code | overall | 9 | 44.4% | 44.4% | 69.6% | 66.7% | 0.0% | 1418453.0 |
| v5 | few_shot | 0.0 | 34 | 512 | on | repair_with_code | malformed_recovery | 1 | 100.0% | 100.0% | 100.0% | 100.0% | 0.0% | 79500.0 |
| v5 | few_shot | 0.0 | 34 | 512 | on | repair_with_code | missing_detail | 4 | 0.0% | 0.0% | 0.0% | — | 0.0% | 101781.0 |
| v5 | few_shot | 0.0 | 34 | 512 | on | repair_with_code | multi_request | 4 | 75.0% | 75.0% | 82.4% | 62.5% | 0.0% | 1418453.0 |
