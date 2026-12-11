# Task 2 experiment summary

Raw SHA-256 5f619b458909e6e66e8a39573f09ec751d8dad9a1854ee0d194bb2e24fc4167d

3 attempt records. 0 incomplete trials excluded.

See [summary.json](summary.json) for all metrics, category breakdowns and seed variances.

| Prompt | Approach | Temperature | Seed | Limit | JSON | Recovery | Scope | Trials | Exact | Valid | Kind F1 | Slots | Unsafe accepted | p95 ms |
|---|---|---:|---:|---:|---|---|---|---:|---:|---:|---:|---:|---:|---:|
| v5 | steps | 0.0 | 34 | 512 | on | repair_with_code | overall | 2 | 50.0% | 50.0% | 50.0% | 0.0% | 0.0% | 120094.0 |
| v5 | steps | 0.0 | 34 | 512 | on | repair_with_code | missing_detail | 1 | 100.0% | 100.0% | 100.0% | — | 0.0% | 54171.0 |
| v5 | steps | 0.0 | 34 | 512 | on | repair_with_code | multi_request | 1 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 120094.0 |
