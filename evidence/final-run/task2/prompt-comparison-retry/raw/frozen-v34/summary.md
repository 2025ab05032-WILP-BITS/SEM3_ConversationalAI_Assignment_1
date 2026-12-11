# Task 2 experiment summary

Raw SHA-256 be02512f6d5892a0b34d4c26cd773d34333e16ef489f065aa2b41a78ef4cf2ed

2 attempt records. 0 incomplete trials excluded.

See [summary.json](summary.json) for all metrics, category breakdowns and seed variances.

| Prompt | Approach | Temperature | Seed | Limit | JSON | Recovery | Scope | Trials | Exact | Valid | Kind F1 | Slots | Unsafe accepted | p95 ms |
|---|---|---:|---:|---:|---|---|---|---:|---:|---:|---:|---:|---:|---:|
| v6 | few_shot | 0.0 | 34 | 512 | on | repair_with_code | overall | 2 | 100.0% | 100.0% | 100.0% | 100.0% | 0.0% | 64125.0 |
| v6 | few_shot | 0.0 | 34 | 512 | on | repair_with_code | missing_detail | 1 | 100.0% | 100.0% | 100.0% | — | 0.0% | 64125.0 |
| v6 | few_shot | 0.0 | 34 | 512 | on | repair_with_code | multi_request | 1 | 100.0% | 100.0% | 100.0% | 100.0% | 0.0% | 35312.0 |
