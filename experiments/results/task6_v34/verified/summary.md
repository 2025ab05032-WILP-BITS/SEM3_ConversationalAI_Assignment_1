# V34 unreliable backend results

Scripted customer turns with seeded injected failures. Retry wait is elapsed simulation time from requested waits.

| Mode | Turns | Retry-resolved turns | Visible failures | Openings | Wait p50/p95 ms | False successes | Duplicates |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| production | 400 | 64 | 9 | 3 | 0/150.0 | 0 | 0 |
| no_retry | 400 | 0 | 73 | 1 | 0/0 | 0 | 0 |
| no_circuit | 400 | 64 | 4 | 0 | 0/150.0 | 0 | 0 |

## Production tool attempts

| Tool | Attempts | Logical calls | Injected failures | Observed rate | Attempts/call |
| --- | ---: | ---: | ---: | ---: | ---: |
| cancel_reading | 24 | 20 | 4 | 16.7% | 1.20 |
| file_bill_review | 0 | 0 | 0 | — | — |
| get_bill | 100 | 80 | 21 | 21.0% | 1.25 |
| get_bill_review | 0 | 0 | 0 | — | — |
| get_outage | 86 | 80 | 14 | 16.3% | 1.07 |
| get_reading_receipt | 98 | 80 | 18 | 18.4% | 1.23 |
| prepare_reading | 104 | 80 | 24 | 23.1% | 1.30 |
| submit_reading | 72 | 60 | 12 | 16.7% | 1.20 |

First experiment seed (1): 180/1000 failures. Central 95% binomial count interval: [176, 225].
Runtime seed (34): 164/1000 failures in the same diagnostic (outside the interval).

[Fixed F01–F07 expected-versus-actual results](fixed/summary.md).
[Real SQLite lock results](backend_results.jsonl).
[Raw simulated turns](results.jsonl).
