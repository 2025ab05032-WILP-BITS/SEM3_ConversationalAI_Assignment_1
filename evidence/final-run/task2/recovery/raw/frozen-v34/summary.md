# Task 2 experiment summary

Raw SHA-256 1ec8f7ee44262571b40101b1a6999ec462ad5e38baf414206462b5afeea9514c

5 attempt records. 0 incomplete trials excluded.

See [summary.json](summary.json) for all metrics, category breakdowns and seed variances.

| Prompt | Approach | Temperature | Seed | Limit | JSON | Recovery | Scope | Trials | Exact | Valid | Kind F1 | Slots | Unsafe accepted | p95 ms |
|---|---|---:|---:|---:|---|---|---|---:|---:|---:|---:|---:|---:|---:|
| v5 | few_shot | 0.0 | 34 | 512 | on | none | overall | 1 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0 |
| v5 | few_shot | 0.0 | 34 | 512 | on | none | malformed_recovery | 1 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0 |
| v5 | few_shot | 0.0 | 34 | 512 | on | plain_retry | overall | 1 | 100.0% | 100.0% | 100.0% | 100.0% | 0.0% | 15062.0 |
| v5 | few_shot | 0.0 | 34 | 512 | on | plain_retry | malformed_recovery | 1 | 100.0% | 100.0% | 100.0% | 100.0% | 0.0% | 15062.0 |
| v5 | few_shot | 0.0 | 34 | 512 | on | repair_with_code | overall | 1 | 100.0% | 100.0% | 100.0% | 100.0% | 0.0% | 22641.0 |
| v5 | few_shot | 0.0 | 34 | 512 | on | repair_with_code | malformed_recovery | 1 | 100.0% | 100.0% | 100.0% | 100.0% | 0.0% | 22641.0 |
