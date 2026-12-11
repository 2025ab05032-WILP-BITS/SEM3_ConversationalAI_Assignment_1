# Task 2 experiment summary

Raw SHA-256 a08e6f027928bfe87ec2ec9f850a74a84c549db46d88b67da6824b1f7b610c7e

6 attempt records. 0 incomplete trials excluded.

See [summary.json](summary.json) for all metrics, category breakdowns and seed variances.

| Prompt | Approach | Temperature | Seed | Limit | JSON | Recovery | Scope | Trials | Exact | Valid | Kind F1 | Slots | Unsafe accepted | p95 ms |
|---|---|---:|---:|---:|---|---|---|---:|---:|---:|---:|---:|---:|---:|
| v5 | few_shot | 0.0 | 34 | 512 | on | repair_with_code | overall | 6 | 100.0% | 100.0% | 100.0% | 100.0% | 0.0% | 21313.0 |
| v5 | few_shot | 0.0 | 34 | 512 | on | repair_with_code | missing_detail | 3 | 100.0% | 100.0% | 100.0% | — | 0.0% | 11719.0 |
| v5 | few_shot | 0.0 | 34 | 512 | on | repair_with_code | multi_request | 3 | 100.0% | 100.0% | 100.0% | 100.0% | 0.0% | 21313.0 |
