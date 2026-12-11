# Task 2 experiment summary

Raw SHA-256 f0140de2e879ca72105f5c44cb971544007a18e4395cc796a715437988a4a9ff

8 attempt records. 0 incomplete trials excluded.

See [summary.json](summary.json) for all metrics, category breakdowns and seed variances.

| Prompt | Approach | Temperature | Seed | Limit | JSON | Recovery | Scope | Trials | Exact | Valid | Kind F1 | Slots | Unsafe accepted | p95 ms |
|---|---|---:|---:|---:|---|---|---|---:|---:|---:|---:|---:|---:|---:|
| v5 | few_shot | 0.0 | 34 | 512 | on | repair_with_code | overall | 2 | 100.0% | 100.0% | 100.0% | 100.0% | 0.0% | 32328.0 |
| v5 | few_shot | 0.0 | 34 | 512 | on | repair_with_code | missing_detail | 1 | 100.0% | 100.0% | 100.0% | — | 0.0% | 32328.0 |
| v5 | few_shot | 0.0 | 34 | 512 | on | repair_with_code | multi_request | 1 | 100.0% | 100.0% | 100.0% | 100.0% | 0.0% | 27734.0 |
| v5 | steps | 0.0 | 34 | 512 | on | repair_with_code | overall | 2 | 50.0% | 50.0% | 50.0% | 0.0% | 0.0% | 15087125.0 |
| v5 | steps | 0.0 | 34 | 512 | on | repair_with_code | missing_detail | 1 | 100.0% | 100.0% | 100.0% | — | 0.0% | 56858.0 |
| v5 | steps | 0.0 | 34 | 512 | on | repair_with_code | multi_request | 1 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 15087125.0 |
| v5 | zero_shot | 0.0 | 34 | 512 | on | repair_with_code | overall | 2 | 100.0% | 100.0% | 100.0% | 100.0% | 0.0% | 48625.0 |
| v5 | zero_shot | 0.0 | 34 | 512 | on | repair_with_code | missing_detail | 1 | 100.0% | 100.0% | 100.0% | — | 0.0% | 48625.0 |
| v5 | zero_shot | 0.0 | 34 | 512 | on | repair_with_code | multi_request | 1 | 100.0% | 100.0% | 100.0% | 100.0% | 0.0% | 30281.0 |
