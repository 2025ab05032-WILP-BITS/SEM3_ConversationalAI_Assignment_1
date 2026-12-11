# ServiceMate evidence

## Final-run package

The [frozen configuration](final-run/CONFIG.md) identifies the source commit, model digests, prompts, dataset hashes and application settings. The [command register](final-run/INDEX-CONFIG.json) records exit status and duration. Each run folder contains its exact command, captured stdout and stderr, and the raw outputs from its runner.

- [Test-plan results](final-run/TEST-PLAN.md) report results by category and list evaluated mismatches. The scripted run covers the full catalog. The live run records the selected cohort and repeat count.
- [Numbers register](final-run/NUMBERS.md) ties each listed value to a source file, selector, command and run. Broader development results are under experiments/results.
- [Confirmation](final-run/scenes/confirmation) shows the reading row count before preparation, after preparation and after approval. [Failure recovery](final-run/scenes/recovery) shows a replay-safe retry, a persisted open outage circuit and an independent bill lookup. [Dated sessions](final-run/dated-sessions) capture separate CLI processes on a shared synthetic account database.
- [Screenshot checklist](screenshots/todo.md) lists the screens and states to capture for the appendix. The console evidence covers the three mandatory scenes.
- [Privacy scan](final-run/privacy-scan.txt) covers textual evidence. Structured audits carry event codes and measurement fields. Synthetic conversation files use a distinct transcript format.

The final run uses fresh workspace databases. Its live experiments use defined cohorts, with broader development results available separately. Task 3's mode comparison and Task 6's Bill Review on/off comparison use the scripted fixture interpreter to control the input plans. The live test plan, dated sessions and other named studies identify actual Ollama calls in their audits and summaries.

## Reproduce an experiment

Read the matching command.txt under final-run. Use the recorded Git revision and installed model tags, and give each replay a fresh runtime database or output directory. PowerShell requires the call operator when pasting an invocation that starts with a quoted executable path. The exact Task 2 and Task 5 commands use local output-root overrides so the regular experiment directories stay separate.

The model and prompt runners reproduce their tables from their raw result files. To summarize an audit run, pass its JSONL audit paths to this command.

~~~powershell
python -m experiments.log_metrics <audit-paths> --out <metrics.json>
~~~

The V34 real-backend script runs its checks directly. It has no help-only CLI mode.

## Verify the manifest

Run this from the repository root. The entries in MANIFEST.sha256 are relative to evidence/final-run. The two manifests are excluded from their own checksum list.

~~~powershell
$evidenceRoot = Resolve-Path -LiteralPath 'evidence/final-run'
foreach ($entry in Get-Content -LiteralPath (Join-Path $evidenceRoot 'MANIFEST.sha256')) {
    $expected, $name = $entry -split '  ', 2
    $actual = (Get-FileHash -Algorithm SHA256 -LiteralPath (Join-Path $evidenceRoot $name)).Hash
    if ($actual -ne $expected) { throw "Checksum mismatch in $name" }
}
'Final-run checksums verified.'
~~~

[Manifest table](final-run/MANIFEST.md) · [SHA-256 list](final-run/MANIFEST.sha256)
