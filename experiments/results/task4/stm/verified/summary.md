# Task 4 short-term memory comparison

[Source results](results.jsonl).

MODEL_NOT_INSTALLED: Model qwen2.5:3b is missing. Run 'ollama pull qwen2.5:3b'.

| Case | Policy | Window | Estimated tokens | Ollama tokens | First service | Recent area (scripted) | Recent area (Ollama) | Durable last service |
| --- | --- | ---: | ---: | ---: | --- | --- | --- | --- |
| P01 | full | — | 189 | — | True | True | — | True |
| P01 | recency | 2 | 101 | — | False | True | — | True |
| P01 | recency | 4 | 189 | — | True | True | — | True |
| P01 | recency | 6 | 189 | — | True | True | — | True |
| P01 | recency | 8 | 189 | — | True | True | — | True |
| P01 | relevance | 2 | 101 | — | False | True | — | True |
| P01 | relevance | 4 | 189 | — | True | True | — | True |
| P01 | relevance | 6 | 189 | — | True | True | — | True |
| P01 | relevance | 8 | 189 | — | True | True | — | True |
| P01 | summary | 2 | 112 | — | False | True | — | True |
| P01 | summary | 4 | 189 | — | True | True | — | True |
| P01 | summary | 6 | 189 | — | True | True | — | True |
| P01 | summary | 8 | 189 | — | True | True | — | True |
| P04 | full | — | 290 | — | True | True | — | True |
| P04 | recency | 2 | 98 | — | False | True | — | True |
| P04 | recency | 4 | 191 | — | False | True | — | True |
| P04 | recency | 6 | 290 | — | True | True | — | True |
| P04 | recency | 8 | 290 | — | True | True | — | True |
| P04 | relevance | 2 | 93 | — | False | True | — | True |
| P04 | relevance | 4 | 187 | — | False | True | — | True |
| P04 | relevance | 6 | 290 | — | True | True | — | True |
| P04 | relevance | 8 | 290 | — | True | True | — | True |
| P04 | summary | 2 | 112 | — | False | True | — | True |
| P04 | summary | 4 | 204 | — | False | True | — | True |
| P04 | summary | 6 | 290 | — | True | True | — | True |
| P04 | summary | 8 | 290 | — | True | True | — | True |
