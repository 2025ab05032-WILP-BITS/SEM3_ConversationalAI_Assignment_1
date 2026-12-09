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

## Task 4(b) first-session recall

Run the controlled comparison from the project root with Ollama running locally.

```powershell
python -m experiments.run_task4_memory --model llama3.2:3b --output runtime/task4-memory.jsonl
```

The runner replays the P04 bill-first case, a variant with an early outage, and a variant with a leading conversation turn. It evaluates recency and outage-first at 2, 4, 5, and 6 turns. Each answer uses only the retained rows, with the original turn indices. A gap before the first visible service yields an unknown answer. `recall_status` records whether the answer matched the scripted ground truth, was unknown, or was incorrect.

Each JSONL record includes retained and omitted rows, the recall result, and the exact Ollama `prompt_eval_count` for the compact retained-history JSON. The count covers the history payload. Recall itself runs locally without a generation call. A failed token measurement records an error and leaves the count empty. The same comparison is available on **Demo & Evidence**, where measurements can be logged and downloaded for each window size.

## Naming convention

Use descriptive JSONL or CSV filenames, for example:

- `prompt-v1-baseline.jsonl`
- `prompt-v2-few-shot.jsonl`
- `model-qwen25-3b.jsonl`
- `model-llama32.jsonl`
- `react-multistep.jsonl`
- `reliability-failures.jsonl`

Do not add real customer data or credentials. Every reported number must be traceable to a raw log.
