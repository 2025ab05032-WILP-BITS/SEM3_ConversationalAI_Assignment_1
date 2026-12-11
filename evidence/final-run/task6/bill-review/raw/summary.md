# Bill Review workflow comparison

Interpreter: scripted.

Scripted results use controlled plans and do not measure LLM accuracy.

| Feature | Cases | Resolved/expected | Mean turns to first resolution | Duplicates | False claims | Turn latency p50/p95 ms | LLM calls | Input/output tokens |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| off | 10 | 0/6 | — | 0 | 0 | 0.0/16.0 | 0 | 0/0 |
| on | 10 | 6/6 | 2.33 | 0 | 0 | 31.0/32.0 | 0 | 0/0 |

Resolution requires every expected filing or status outcome and a scoped matching request row.

[Raw comparison](results.jsonl) · [Feature on](on/summary.md) · [Feature off](off/summary.md).
