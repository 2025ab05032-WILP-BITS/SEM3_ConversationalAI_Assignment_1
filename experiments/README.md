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

## Task 4 state, memory and budget

```powershell
python -m experiments.run_task4_state_trace --out-dir runtime/task4-state-trace
python -m experiments.run_task4_memory
python -m experiments.run_task4_retrieval
python -m experiments.run_task4_context --session-audit runtime/task4-live/audit/P01.jsonl
```

The state trace is built from a scripted session and its audited snapshots. Short-term replay compares fixed P01 and P04 histories using full, recency, relevance and summary policies. Long-term replay uses the dated P05 history and the query fixture in `data/task4_retrieval_queries.json`. The budget experiment compares protected fields and evictions for priority, oldest-first and blind strategies. It records live prompt latency and provider counts when Ollama is available. Run the memory cases first to supply the `--session-audit` file, or omit the flag to use the stress calls alone.

Results and raw records go under `experiments/results/task4/`. Deterministic estimates are identified separately from provider measurements. Use `--estimator-only` to explicitly skip optional live measurements. See [state and memory](../docs/state_and_memory.md) for the defaults and their rationale.

## Naming convention

Use descriptive JSONL or CSV filenames, for example:

- `prompt-v1-baseline.jsonl`
- `prompt-v2-few-shot.jsonl`
- `model-qwen25-3b.jsonl`
- `model-llama32.jsonl`
- `react-multistep.jsonl`
- `reliability-failures.jsonl`

Do not add real customer data or credentials. Every reported number must be traceable to a raw log.

## Task 3 execution comparison

```powershell
python -m experiments.run_task3_compare --interpreter ollama --repeat 3
```

Each mode uses the same case requests, dates, fresh databases, failure scripts, model and prompt version. The output directory is `experiments/results/task3_compare/<run_id>/`. Each mode has its own raw results and audit files. Use `--interpreter scripted --repeat 1 --out-dir runtime/task3-compare-scripted` to verify the experiment plumbing with controlled plans.

- **Task success** requires the expected outcome sequence and database state. This catches a correctly worded reply with an incorrect write or skipped dependency.
- **Step accuracy** counts matching outcome-code positions over the longer of the expected and actual sequences. Extra or missing outcomes affect the score.
- **Unnecessary calls** count excess logical tool calls against each case's expected tool list. **Repeated or blocked calls** count audited repeats after a failure or circuit blocks, including zero-attempt rejections.
- **False-success claims** count a saved-reading or receipt outcome without a matching committed operation and reading record. The runner verifies this from SQLite at the time of the reply.
- **LLM calls and tokens per turn** use physical request events and include token measurements and re-plans. **p50 and p95 latency** use the nearest rank on measured requests and replies. The test runner bypasses scripted retry waits. The V34 lock experiment measures actual waiting separately.

`react` can re-plan after errors. `plan` keeps the same interpretation path and enforces dependencies without re-planning. `baseline` makes at most one planning request and executes the resulting intents in order, including unmet conditional intents. Customer approval still gates a write. The baseline also omits contextual token-measurement calls, so compare React with plan mode when attributing the cost of re-planning alone.
