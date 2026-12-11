# Task 4 short-term memory comparison

[Source results](results.jsonl).

| Case | Policy | Window | Estimated tokens | Ollama tokens | First service | Recent area (scripted) | Recent area (Ollama) | Durable last service |
| --- | --- | ---: | ---: | ---: | --- | --- | --- | --- |
| P01 | full | — | 189 | 197 | True | True | True | True |
| P01 | recency | 2 | 101 | 102 | False | True | True | True |
| P01 | recency | 4 | 189 | 197 | True | True | True | True |
| P01 | recency | 6 | 189 | 197 | True | True | True | True |
| P01 | recency | 8 | 189 | 197 | True | True | True | True |
| P01 | relevance | 2 | 101 | 102 | False | True | True | True |
| P01 | relevance | 4 | 189 | 197 | True | True | True | True |
| P01 | relevance | 6 | 189 | 197 | True | True | True | True |
| P01 | relevance | 8 | 189 | 197 | True | True | True | True |
| P01 | summary | 2 | 112 | 111 | False | True | True | True |
| P01 | summary | 4 | 189 | 197 | True | True | True | True |
| P01 | summary | 6 | 189 | 197 | True | True | True | True |
| P01 | summary | 8 | 189 | 197 | True | True | True | True |
| P04 | full | — | 290 | 351 | True | True | False | True |
| P04 | recency | 2 | 98 | 121 | False | True | True | True |
| P04 | recency | 4 | 191 | 231 | False | True | False | True |
| P04 | recency | 6 | 290 | 351 | True | True | False | True |
| P04 | recency | 8 | 290 | 351 | True | True | False | True |
| P04 | relevance | 2 | 93 | 111 | False | True | False | True |
| P04 | relevance | 4 | 187 | 221 | False | True | False | True |
| P04 | relevance | 6 | 290 | 351 | True | True | False | True |
| P04 | relevance | 8 | 290 | 351 | True | True | False | True |
| P04 | summary | 2 | 112 | 135 | False | True | True | True |
| P04 | summary | 4 | 204 | 245 | False | True | False | True |
| P04 | summary | 6 | 290 | 351 | True | True | False | True |
| P04 | summary | 8 | 290 | 351 | True | True | False | True |
