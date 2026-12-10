# Bill Review workflow comparison

Interpreter: scripted.

Scripted results use controlled plans and do not measure LLM accuracy.

| Feature | Cases | Resolved/expected | Mean turns to first resolution | Duplicates | False claims | Turn latency p50/p95 ms | LLM calls | Input/output tokens |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| off | 30 | 0/18 | — | 0 | 0 | 0.0/16.0 | 0 | 0/0 |
| on | 30 | 18/18 | 2.33 | 0 | 0 | 16.0/31.0 | 0 | 0/0 |

Resolution requires every expected filing or status outcome and a scoped matching request row.

[Raw comparison](results.jsonl) · [Feature on](on/summary.md) · [Feature off](off/summary.md).
