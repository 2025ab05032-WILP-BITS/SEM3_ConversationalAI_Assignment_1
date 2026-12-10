# Task 2 evidence

The [legacy archive](legacy_qwen3_4b/README.md) preserves earlier raw rows and their historical summary. The live runs used the project primary model qwen2.5:3b.

## Recorded runs

| Run | Purpose | Attempt rows | Evidence |
| --- | --- | --- | --- |
| [approaches-v5-core](approaches-v5-core/summary.json) | Prompting comparison | 19 | [Raw](approaches-v5-core/raw.jsonl) · [Summary](approaches-v5-core/summary.md) |
| [v6-core](v6-core/summary.json) | Matched v6 comparison | 5 | [Raw](v6-core/raw.jsonl) · [Summary](v6-core/summary.md) |
| [recovery-core](recovery-core/summary.json) | Injected recovery cases | 20 | [Raw](recovery-core/raw.jsonl) · [Summary](recovery-core/summary.md) |
| [recovery-natural](recovery-natural/summary.json) | Replayed first-attempt natural failures | 45 | [Raw](recovery-natural/raw.jsonl) · [Summary](recovery-natural/summary.md) |
| [settings-interpret-core](settings-interpret-core/summary.json) | Interpretation temperatures and seeds | 9 | [Raw](settings-interpret-core/raw.jsonl) · [Summary](settings-interpret-core/summary.md) |
| [settings-react-core](settings-react-core/summary.json) | ReAct temperatures and seeds | 9 | [Raw](settings-react-core/raw.jsonl) · [Summary](settings-react-core/summary.md) |
| [settings-interpret-format](settings-interpret-format/summary.json) | Interpretation prediction budget and JSON mode | 6 | [Raw](settings-interpret-format/raw.jsonl) · [Summary](settings-interpret-format/summary.md) |
| [settings-react-limits](settings-react-limits/summary.json) | ReAct prediction budget | 3 | [Raw](settings-react-limits/raw.jsonl) · [Summary](settings-react-limits/summary.md) |
| [lineage-core](lineage-core/summary.json) | Historical prompt comparison | 12 | [Raw](lineage-core/raw.jsonl) · [Summary](lineage-core/summary.md) |

The steps run loaded the prompt before a trailing-space cleanup. The original system text is available in the [steps prompt snapshot](approaches-v5-core/steps_prompt_snapshot.json).

Commands used from the repository root

~~~powershell
python -m experiments.run_task2 --run-id approaches-v5-core --prompts v5 --approaches zero_shot,few_shot,steps --cases T2-09,T2-12,T2-20,T2-23 --repeat 1
python -m experiments.run_task2 --run-id v6-core --prompts v6 --approaches few_shot --cases T2-09,T2-12,T2-20,T2-23 --repeat 1
python -m experiments.run_task2 --run-id recovery-core --approaches few_shot --cases malformed_recovery --recovery repair_with_code,plain_retry,none
python -m experiments.run_task2 --run-id settings-interpret-core --approaches few_shot --cases T2-20 --recovery none --temperatures 0,0.3,0.7 --seeds 34,35,36 --num-predict 256
python -m experiments.run_task2 --run-id settings-react-core --approaches zero_shot --purpose react_replan --cases T2R-03 --recovery none --temperatures 0,0.3,0.7 --seeds 34,35,36 --num-predict 256
python -m experiments.run_task2 --run-id settings-interpret-format --approaches few_shot --cases T2-20 --recovery none --num-predict 128,256,512 --format-json on,off
python -m experiments.run_task2 --run-id settings-react-limits --approaches zero_shot --purpose react_replan --cases T2R-03 --recovery none --num-predict 128,256,512
python -m experiments.run_task2 --run-id lineage-core --prompts v1,v2,v3,v4,v5 --approaches zero_shot --cases T2-01,T2-09 --supported-only
python -m experiments.run_task2 --run-id recovery-natural --approaches few_shot --cases T2-43 --recovery repair_with_code,plain_retry,none --replay-invalid experiments/results/task2/approaches-v5-core/raw.jsonl experiments/results/task2/v6-core/raw.jsonl
~~~

These runs use focused case subsets. The larger planned runs below use the full case set.

Run the following from the repository root in PowerShell. Start the local Ollama app, or run ollama serve in a separate terminal, then install the project model with ollama pull qwen2.5:3b. Verify the model with ollama list.

| Run ID | Purpose |
|---|---|
| approaches-v5 | Base, additional few-shot examples and structured checks |
| lineage | Historical prompt versions on their supported cases |
| recovery | Deterministic malformed fixtures and replayed natural failures |
| settings-interpret | Plan generation settings |
| settings-react | Observation-based ReAct generation settings |

~~~powershell
python -m experiments.run_task2 --run-id approaches-v5 --prompts v5 --approaches zero_shot,few_shot,steps --repeat 3
python -m experiments.run_task2 --run-id lineage --prompts v1,v2,v3,v4,v5 --approaches zero_shot --supported-only
python -m experiments.run_task2 --run-id recovery --prompts v5 --approaches zero_shot --cases malformed_recovery --recovery repair_with_code,plain_retry,none --replay-invalid experiments/results/task2/approaches-v5/raw.jsonl
python -m experiments.run_task2 --run-id settings-interpret --prompts v5 --approaches zero_shot --recovery none --temperatures 0,0.3,0.7 --seeds 34,35,36 --num-predict 128,256,512 --format-json on,off
python -m experiments.run_task2 --run-id settings-react --prompts v5 --approaches zero_shot --purpose react_replan --recovery none --temperatures 0,0.3,0.7 --seeds 34,35,36 --num-predict 128,256,512
python -m experiments.run_task2 --summarize experiments/results/task2/approaches-v5/raw.jsonl
~~~

The runner creates a fresh raw file for each run ID, writes an attempt record as soon as it completes, and regenerates both summaries from the same raw file. Use a new run ID to repeat an interrupted run. The summarizer can read completed trials from an interrupted run.

Review failures in approaches-v5 before writing v6. Rerun v5 and v6 on matching cases and settings after selecting the approach and documenting the prompt edits. Use the best measured configuration to design a separate repair settings run on the recovery fixtures. Record the exact commands and matching raw and summary paths alongside the results here.
