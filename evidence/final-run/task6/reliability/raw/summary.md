# V34 unreliable backend results

Scripted customer turns with seeded injected failures. Retry wait is elapsed simulation time from requested waits.

| Mode | Turns | Retry-resolved turns | Visible failures | Openings | Wait p50/p95 ms | False successes | Duplicates |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| production | 300 | 47 | 5 | 2 | 0/150.0 | 0 | 0 |
| no_retry | 300 | 0 | 53 | 1 | 0/0 | 0 | 0 |
| no_circuit | 300 | 46 | 2 | 0 | 0/150.0 | 0 | 0 |

## Production tool attempts

| Tool | Attempts | Logical calls | Injected failures | Observed rate | Attempts/call |
| --- | ---: | ---: | ---: | ---: | ---: |
| cancel_reading | 19 | 15 | 4 | 21.1% | 1.27 |
| file_bill_review | 0 | 0 | 0 | — | — |
| get_bill | 73 | 60 | 13 | 17.8% | 1.22 |
| get_bill_review | 0 | 0 | 0 | — | — |
| get_outage | 65 | 60 | 10 | 15.4% | 1.08 |
| get_reading_receipt | 74 | 60 | 14 | 18.9% | 1.23 |
| prepare_reading | 80 | 60 | 20 | 25.0% | 1.33 |
| submit_reading | 53 | 45 | 8 | 15.1% | 1.18 |

First experiment seed (1): 180/1000 failures. Central 95% binomial count interval: [176, 225].
Runtime seed (34): 164/1000 failures in the same diagnostic (outside the interval).

[Fixed F01–F07 expected-versus-actual results](fixed/summary.md).
[Real SQLite lock results](backend_results.jsonl).
[Raw simulated turns](results.jsonl).
