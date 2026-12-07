# Experiment Scaffolding

This directory is for reproducible experiment definitions and result summaries. Store raw machine-readable outputs here, but keep unedited logs under `evidence/` or `runtime/` as appropriate.

## Required experiment matrix

| Area | Variables | Fixed baseline | Metrics |
|---|---|---|---|
| Prompting | system_v1 vs system_v2; few-shot off/on | fixed test-plan cases | JSON validity, plan accuracy, missing-detail accuracy, multi-request accuracy, repairs |
| Model | at least two Ollama model tags | same prompts and test cases | quality, latency, input/output tokens, cost estimate |
| Generation | temperature and seed | same model and prompt | JSON validity, quality, latency |
| ReAct | react vs baseline mode | same multi-step cases | successful outcomes, tool calls, adaptation, latency |
| Memory | recency vs relevance-first policies | fixed P01/P04/P05 history | tokens kept/evicted, retrieval accuracy, first-service recall |
| Context trimming | mandatory-fields vs another policy | fixed stress prompt | retained fields, evictions, tokens, intent/result accuracy |
| Reliability | failure scripts for each tool | fixed fixture and dates | physical attempts, retries, circuit state, successful receipt |

## Naming convention

Use descriptive JSONL or CSV filenames, for example:

- `prompt-v1-baseline.jsonl`
- `prompt-v2-few-shot.jsonl`
- `model-qwen25-3b.jsonl`
- `model-llama32.jsonl`
- `react-multistep.jsonl`
- `reliability-failures.jsonl`

Do not add real customer data or credentials. Every reported number must be traceable to a raw log.
