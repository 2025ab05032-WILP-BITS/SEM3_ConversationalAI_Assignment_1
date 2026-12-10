# Task 5 evidence

The recorded study uses two Task 2 cases, two end-to-end cases and three repeats per configuration.

| Run | Purpose | Artifacts |
|---|---|---|
| paired-v5 | Paired model and cache evaluation | [Summary](models/paired-v5/summary.md) · [Environment](models/paired-v5/environment.json) · [Workload](models/paired-v5/workload.json) |
| paired-v5-cost | Monthly estimates from Qwen end-to-end audit logs | [Cost](cost/paired-v5-cost/cost.md) · [Price inputs](prices.json) |

Recorded commands

~~~powershell
python -B -m experiments.run_task5_models --run-id paired-v5 --repeat 3
python -B -m experiments.run_task5_models --run-id paired-v5 --summarize
python -B -m experiments.estimate_cost --model-run paired-v5 --run-id paired-v5-cost
~~~

Broader workload command

~~~powershell
python -B -m experiments.run_task5_models --run-id all-v5 --plan-cases all --e2e-cases all --repeat 3
~~~
- qwen-baseline [Plan rows](models/paired-v5/qwen-baseline/plans/raw.jsonl) · [Test-plan results](models/paired-v5/qwen-baseline/test-plan/results.jsonl) · [Warm-ups](models/paired-v5/qwen-baseline/warmup.jsonl)
- qwen-cache [Plan rows](models/paired-v5/qwen-cache/plans/raw.jsonl) · [Test-plan results](models/paired-v5/qwen-cache/test-plan/results.jsonl) · [Warm-ups](models/paired-v5/qwen-cache/warmup.jsonl)
- llama-baseline [Plan rows](models/paired-v5/llama-baseline/plans/raw.jsonl) · [Test-plan results](models/paired-v5/llama-baseline/test-plan/results.jsonl) · [Warm-ups](models/paired-v5/llama-baseline/warmup.jsonl)
