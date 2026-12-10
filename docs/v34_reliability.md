# V34 reliability

The Word brief assigns Group 142 the electricity customer-service variant with an unreliable backend. CLI and Streamlit simulate independent failures at a configured probability of 0.20 by default, with runtime seed 34. Use `--failure-rate 0` in the CLI or switch off the UI simulation on a fresh demo database to isolate ordinary behavior. Persisted circuit state remains part of the database.

## Failure boundary and customer replies

The controller covers bill and outage lookups, reading preparation, submission, receipt lookup and cancellation, and bill review filing and status. The [tool contracts](../service_mate/tool_specs.py) list those operations. Does this call involve a customer-facing backend operation? If so, the controller applies fault injection, retry, and an operation-specific circuit. Input checks, consent state, UI database reads, and authoritative local receipt reconciliation do not go through fault injection. That local ledger check must remain available to distinguish a failed write from a lost response.

A reading write uses the same approved operation ID on each attempt. After an ambiguous submit timeout, the controller checks for a committed operation and matching reading before issuing another write. After exhausted submission attempts the Agent checks the ledger again. A missing receipt keeps the operation approved and tells the customer the reading was unsaved, with `continue` available later. A failed ledger check produces an explicit uncertainty message. When cancellation fails, the Agent reports the failed cancellation and withdraws any local approval. The pending operation requires a new yes before it can be written.

Each tool persists its own consecutive-failure streak across turns and processes. A success resets that tool's streak. The third consecutive failure opens it. After the waiting period one connection claims the probe. The app gives a rounded-up countdown when the backend is blocked before any attempt. An exhausted lookup reports how many attempts were made and leaves the outcome unknown.

## Measured comparison

| Mode | Customer turns | Retry-resolved turns | Visible backend failures | Circuit openings | Added wait p50/p95 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Production | 400 | 64 | 9 | 3 | 0 / 150 ms |
| Retry disabled | 400 | 0 | 73 | 1 | 0 / 0 ms |
| Circuit disabled | 400 | 64 | 4 | 0 | 0 / 150 ms |

Each arm had **zero false-success claims and zero duplicate writes**. These are [scripted simulation results](../experiments/results/task6_v34/verified/summary.md) on synthetic billing accounts. The requested retry delay is measured on a virtual clock. Disabling the circuit reduced customer-visible failures in this mix and removed the cutoff that protects a failing tool. Branches draw from the same seed sequences, but different retry paths consume draws at different points, so treat the results as a workload comparison.

The 150 ms setting produced 150 ms of added wait at p95 in the production simulation. The [real SQLite lock test](../experiments/results/task6_v34/verified/backend_results.jsonl) verifies an actual wait between physical attempts. The 31-second cooldown is preserved because the fixed recovery cases show both a blocked interval and a later probe that can recover or reopen. These runs validate the timing behavior; they do not establish an optimal cooldown.

The first experiment seed produced 180 failures in 1,000 draws, inside the exact central 95% binomial count interval of 176–225 for a 0.20 probability. Runtime seed 34 produced 164 in the same diagnostic. Both samples are retained in [the summary](../experiments/results/task6_v34/verified/summary.json), and neither changes the configured probability or runtime seed.

## Expected versus actual

| Case | Expected | Recorded actual |
| --- | --- | --- |
| F01 | Short retry recovers a lookup | Passed |
| F02 | Open circuit blocks the repeat, independent lookup works, and a probe closes it | Passed |
| F03 | Failed probe reopens the circuit and blocks the immediate repeat | Passed |
| F04 | Retry uses one reading and one durable episode | Passed |
| F05 | Exhausted submit reports a verified unsaved reading and keeps the approval | Passed |
| F06 | Lost response after commit reconciles one receipt without a second physical submission | Passed |
| F07 | Circuit survives a new process | Passed |

The [fixed-case report](../experiments/results/task6_v34/verified/fixed/summary.md) links to expected and actual per-turn records. [Unit tests](../tests/test_task6_v34.py) cover failed cancellation, all modeled reading and lookup tools failing together, the timer, and independent persisted streaks. [Task 3 reliability tests](../tests/test_task3_reliability.py) cover the write and probe edge cases.
