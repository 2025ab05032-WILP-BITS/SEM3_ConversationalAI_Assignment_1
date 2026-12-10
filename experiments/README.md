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

## Task 4(c–e) durable memory, privacy, and context budget

Run the repeatable exact-key/date-ranked retrieval comparison and deterministic overflow stress fixture from the project root:

```bash
python3 -m experiments.run_task4_retrieval --output runtime/task4-retrieval.jsonl
python3 -m experiments.run_task4_context --output runtime/task4-context.jsonl
```

The first runner compares exact preference and outage retrieval plus service recall ordered by session date and insertion ID against a unified latest-insertion baseline. The second logs four overflow turns, retained/cut history and tool-output counts, and a blind-truncation baseline. Its fixed four-bytes-per-token counter makes the trimming comparison repeatable; live model prompts use Ollama's `prompt_eval_count` and report per-part estimates and evictions in the audit `model_end` event.

The **Memory across three dated sessions** evidence scenario launches three new Python processes against one isolated SQLite database. It checks preference persistence/replacement/deletion across restarts, retains operational service history, then scans every database table, the surviving transcript, every unedited session log, and the exact bytes exposed by the audit download control after deletion. Area names may remain only in the shared static area/outage fixtures; no customer-scoped row may retain the deleted preference.

The default prompt split is an 8,192-token model context with up to 512 tokens reserved for generation. The remaining 7,680 tokens cover input; system rules and a 64-token provider framing reserve are deducted before optional context. History and tool results are evicted oldest-first while saved preferences and the current turn remain protected. This project does not enable the separate 3,000/400-token challenge variant.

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
