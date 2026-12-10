# Task 2 experiment summary

Raw SHA-256 28d23da066b1be798f206f8a12b3d600da37a07aba1d0927b08bb15f7183fe32

19 attempt records. 0 incomplete trials excluded.

See [summary.json](summary.json) for all metrics, category breakdowns and seed variances.

| Prompt | Approach | Temperature | Seed | Limit | JSON | Recovery | Scope | Trials | Exact | Valid | Kind F1 | Slots | Unsafe accepted | p95 ms |
|---|---|---:|---:|---:|---|---|---|---:|---:|---:|---:|---:|---:|---:|
| v5 | few_shot | 0.0 | 34 | 512 | on | repair_with_code | overall | 4 | 75.0% | 75.0% | 92.3% | 100.0% | 0.0% | 71094.0 |
| v5 | few_shot | 0.0 | 34 | 512 | on | repair_with_code | missing_detail | 2 | 50.0% | 50.0% | 66.7% | — | 0.0% | 71094.0 |
| v5 | few_shot | 0.0 | 34 | 512 | on | repair_with_code | multi_request | 2 | 100.0% | 100.0% | 100.0% | 100.0% | 0.0% | 40000.0 |
| v5 | steps | 0.0 | 34 | 512 | on | repair_with_code | overall | 4 | 25.0% | 25.0% | 25.0% | 0.0% | 0.0% | 48470.0 |
| v5 | steps | 0.0 | 34 | 512 | on | repair_with_code | missing_detail | 2 | 50.0% | 50.0% | 66.7% | — | 0.0% | 22375.0 |
| v5 | steps | 0.0 | 34 | 512 | on | repair_with_code | multi_request | 2 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 48470.0 |
| v5 | zero_shot | 0.0 | 34 | 512 | on | repair_with_code | overall | 4 | 50.0% | 50.0% | 60.0% | 25.0% | 0.0% | 39235.0 |
| v5 | zero_shot | 0.0 | 34 | 512 | on | repair_with_code | missing_detail | 2 | 50.0% | 50.0% | 66.7% | — | 0.0% | 37532.0 |
| v5 | zero_shot | 0.0 | 34 | 512 | on | repair_with_code | multi_request | 2 | 50.0% | 50.0% | 57.1% | 25.0% | 0.0% | 39235.0 |
