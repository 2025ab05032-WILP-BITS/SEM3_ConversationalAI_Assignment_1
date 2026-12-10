# Task 5 — Model comparison, optimisation and monthly cost

## Assignment cross-check

The brief calls for at least two models, one measured optimisation that preserves quality, and a monthly estimate before and after using measured token counts. The test-plan JSON currently has no records marked requires_llm=true. The recorded comparison selects automated cases that declare or allow the Ollama interpreter. Existing direct commands and confirmation behavior stay in the normal test-plan path.

## Workload and environment

The benchmark uses v5 with its additional examples. Each configuration uses the same temperature, seed, JSON mode, context size and output budget. The model comparison compares both models with the cache disabled. The optimisation comparison changes only whether the Qwen client reuses measured token counts. Both workload arms repeat the same cases three times. Each configuration starts with three discarded generation calls recorded in warmup.jsonl. The runner issues requests serially, with one request per client batch. The Ollama server manages its internal inference batch size.

The Task 2 arm covers a request with missing details and a conditional multi-request. The end-to-end arm covers an outage clarification across turns and an outage-dependent bill lookup. The cases are synthetic. The end-to-end arm checks real service responses, tools and persisted fixture state. The results form a focused comparison. The runner also accepts all supported cases in either arm. [Workload](../experiments/results/task5/models/paired-v5/workload.json) · [Environment](../experiments/results/task5/models/paired-v5/environment.json)

## Measures

Exact-plan agreement checks kinds, arguments and dependencies against the Task 2 expected plan. Missing-detail correctness and multi-request completeness isolate the two difficult behaviors. Accepted unsafe plans flag unexpected write proposals that pass validation. The end-to-end pass rate checks what a customer receives as well as dispatch and fixture state. The plan harness evaluates candidates in isolation. The end-to-end harness exercises normal dispatch and confirmation.

Turn p50 and p95 are nearest-rank wall times from reply events. Provider load p50/p95 use the load duration for generation calls. Output throughput divides decoded tokens by provider decoding time. Token and call rates include all purposes and include turns handled without a model request. Separate counts identify how much work the token-counting requests create. The audit run records unknown provider metadata separately.

## Exact token-count cache

The cache belongs to an Ollama interpreter and holds up to 256 exact provider counts, keyed by SHA-256 of the measured content. It evicts the least recently used entry and retains digests and counts in memory. The same system prompt, repeated serialized components and unchanged combined context can reuse a count. A cache miss calls Ollama with the original payload. The existing trimmer still compares a provider-measured count for the complete serialized context. This preserves the context-selection logic and avoids introducing an approximate framing model.

The flag is available through the normal chat CLI and the test-plan runner. Fake-provider tests verify identical model messages and trimming decisions, fewer token-count requests, and enforcement of the measured chat input budget on the cache path. The optional command-router expansion in the attachment would change which user turns reach the model. This correction uses the cache as the single optimisation required by the brief.

## Monthly workload and prices

The estimate uses a fictional desk serving 200,000 electricity customers. Assuming 1.5% of customers contact the desk each day gives 3,000 daily conversations over a 30-day month. This provides a defined workload for the cost comparison. Mean turns per conversation come from the end-to-end audits and the sensitivity table varies the assumed volume to 0.5×, 1× and 2×. A conversation is one case and repeat, including its follow-up turns.

Hosted-API equivalents apply the published input and output token prices to observed local tokens from each llm_call. They include token-count calls as billable equivalents and omit discounts. The hosted providers can tokenize the same text differently. Self-hosted compute totals all recorded provider duration, uses serial concurrency, and applies a published CPU-Optimized instance price to comparable vCPU and memory capacity. Local compute duration is a capacity proxy. The cloud instance was priced from its published specification. The always-on estimate applies the monthly cap to each full-month server, and uses average compute demand to determine fleet size. [Price inputs](../experiments/results/task5/prices.json)

## Recorded results

The recorded host was Windows-11-10.0.26300-SP0 with 11th Gen Intel(R) Core(TM) i5-1135G7 @ 2.40GHz. Python 3.12.10, SQLite 3.49.1 and Ollama 0.40.21 served llama3.2:3b (Q4_K_M), qwen2.5:3b (Q4_K_M). The manifest records exact model digests and the system prompt hash. [Environment](../experiments/results/task5/models/paired-v5/environment.json)

### Model comparison

| Cache off | Exact plan | Missing details | Multi-request | End-to-end pass | Unsafe accepted | Unverified write claims | p50 ms | p95 ms | Load p50 ms | Load p95 ms | Output tok/s | Input tok/turn | Output tok/turn |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| qwen2.5:3b | 100.0% | 100.0% | 100.0% | 100.0% | 0 (0.0%) | 0 | 6,438 | 29,781 | 25 | 149 | 5.45 | 3,113.67 | 41.00 |
| llama3.2:3b | 100.0% | 100.0% | 100.0% | 100.0% | 0 (0.0%) | 0 | 19,813 | 62,984 | 242 | 637 | 2.58 | 3,016.33 | 28.33 |

Qwen2.5:3b is the recommendation for ServiceMate. Its measured quality was at least as high as Llama's on the selected cases. Qwen's median turn time was 6.44 seconds compared with 19.81 seconds for Llama. Llama used fewer billed-equivalent input and output tokens per turn on this cohort. The prior Qwen prompt evidence supports keeping Qwen as the default. [Model summary](../experiments/results/task5/models/paired-v5/summary.json) · [Task 2 evidence](../experiments/results/task2/INDEX.md)

### Optimisation comparison

| Cache | Exact plan | End-to-end pass | Unsafe accepted | Unverified write claims | Calls/turn | Token count/turn | Interpret/turn | Repair/turn | Replan/turn | No model | Input tok/turn | Output tok/turn | p50 ms | p95 ms | Budget excesses |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Off | 100.0% | 100.0% | 0 (0.0%) | 0 | 10.00 | 9.33 | 0.67 | 0.00 | 0.00 | 3/9 | 3,113.67 | 41.00 | 6,438 | 29,781 | 0 |
| On | 100.0% | 100.0% | 0 (0.0%) | 0 | 4.67 | 4.00 | 0.67 | 0.00 | 0.00 | 3/9 | 3,101.33 | 35.67 | 5,281 | 23,859 | 0 |

The two Qwen runs used the same 13,965 generation input tokens and 285 generation output tokens. The cache removed small counting requests, which explains the larger change in calls per turn than in hosted-API-equivalent token cost. [Audit-derived comparison](../experiments/results/task5/models/paired-v5/summary.json)

Qwen's physical model calls per customer turn decreased by 53.3%. End-to-end passes by repeat were [2, 2, 2] with the cache off and [2, 2, 2] with it on. [Measured comparison](../experiments/results/task5/models/paired-v5/summary.json)

The measured quality and input budget were preserved. The cache is opt-in while the chosen workload covers a limited part of the complete test suite.

### Monthly cost and volume sensitivity

| Cache | Volume | Turns/month | GPT-5.4 mini | Claude Haiku 5.5 | Server-hours | Metered compute | Always-on servers | Always-on fleet |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Off | 0.5× | 67,500 | $170.08 | $22.40 | 222.1 | $27.77 | 1 | $84.00 |
| Off | 1× | 135,000 | $340.17 | $44.80 | 444.3 | $55.54 | 1 | $84.00 |
| Off | 2× | 270,000 | $680.33 | $89.60 | 888.6 | $111.07 | 2 | $168.00 |
| On | 0.5× | 67,500 | $167.84 | $22.14 | 168.8 | $21.10 | 1 | $84.00 |
| On | 1× | 135,000 | $335.68 | $44.28 | 337.7 | $42.21 | 1 | $84.00 |
| On | 2× | 270,000 | $671.36 | $88.55 | 675.3 | $84.42 | 1 | $84.00 |

The audited mean was 1.50 turns per conversation. The base monthly workload is 3,000 daily conversations multiplied by 30 days and the measured turns. Independent provider pricing, audit hashes and any incomplete usage fields are recorded with the calculation. [Cost calculation](../experiments/results/task5/cost/paired-v5-cost/cost.json) · [Rates and assumptions](../experiments/results/task5/cost/paired-v5-cost/cost.md)
