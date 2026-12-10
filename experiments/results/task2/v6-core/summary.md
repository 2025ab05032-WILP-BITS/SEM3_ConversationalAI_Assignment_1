# Task 2 experiment summary

Raw SHA-256 48a5150d04d3275b558f41d60c2be2d64e67efe976fb3b444833c427068ab5a7

5 attempt records. 0 incomplete trials excluded.

See [summary.json](summary.json) for all metrics, category breakdowns and seed variances.

| Prompt | Approach | Temperature | Seed | Limit | JSON | Recovery | Scope | Trials | Exact | Valid | Kind F1 | Slots | Unsafe accepted | p95 ms |
|---|---|---:|---:|---:|---|---|---|---:|---:|---:|---:|---:|---:|---:|
| v6 | few_shot | 0.0 | 34 | 512 | on | repair_with_code | overall | 4 | 100.0% | 100.0% | 100.0% | 100.0% | 0.0% | 112109.0 |
| v6 | few_shot | 0.0 | 34 | 512 | on | repair_with_code | missing_detail | 2 | 100.0% | 100.0% | 100.0% | — | 0.0% | 112109.0 |
| v6 | few_shot | 0.0 | 34 | 512 | on | repair_with_code | multi_request | 2 | 100.0% | 100.0% | 100.0% | 100.0% | 0.0% | 37469.0 |
