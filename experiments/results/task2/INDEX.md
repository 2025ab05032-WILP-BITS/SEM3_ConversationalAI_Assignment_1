# Task 2 evidence

The [legacy archive](legacy_qwen3_4b/README.md) preserves earlier raw rows and their historical summary. No primary-model measurements have been recorded in this directory.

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
