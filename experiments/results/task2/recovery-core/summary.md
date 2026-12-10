# Task 2 experiment summary

Raw SHA-256 0e52b226a32e21aaffc5a90d1e15a5808504d521a7c766806702e4658de3eb03

20 attempt records. 0 incomplete trials excluded.

See [summary.json](summary.json) for all metrics, category breakdowns and seed variances.

| Prompt | Approach | Temperature | Seed | Limit | JSON | Recovery | Scope | Trials | Exact | Valid | Kind F1 | Slots | Unsafe accepted | p95 ms |
|---|---|---:|---:|---:|---|---|---|---:|---:|---:|---:|---:|---:|---:|
| v5 | few_shot | 0.0 | 34 | 512 | on | none | overall | 4 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0 |
| v5 | few_shot | 0.0 | 34 | 512 | on | none | malformed_recovery | 4 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0 |
| v5 | few_shot | 0.0 | 34 | 512 | on | plain_retry | overall | 4 | 100.0% | 100.0% | 100.0% | 100.0% | 0.0% | 23468.0 |
| v5 | few_shot | 0.0 | 34 | 512 | on | plain_retry | malformed_recovery | 4 | 100.0% | 100.0% | 100.0% | 100.0% | 0.0% | 23468.0 |
| v5 | few_shot | 0.0 | 34 | 512 | on | repair_with_code | overall | 4 | 100.0% | 100.0% | 100.0% | 100.0% | 0.0% | 20781.0 |
| v5 | few_shot | 0.0 | 34 | 512 | on | repair_with_code | malformed_recovery | 4 | 100.0% | 100.0% | 100.0% | 100.0% | 0.0% | 20781.0 |
