# Task 4 live prompt budget split

| Audit | Turn | system_rules | saved_preferences | long_term | history | tool_outputs | current_turn | repair | Evictions |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| ollama.audit.jsonl | 1 | 1036 | 1 | 51 | 1 | 1 | 189 | 1 | {"long_term_count": 5, "history_count": 6, "history_turns": [7, 8, 9, 10, 11, 12], "tool_outputs_count": 0, "tool_output_indexes": []} |
| ollama.audit.jsonl | 2 | 1036 | 1 | 51 | 1 | 1 | 189 | 1 | {"long_term_count": 5, "history_count": 6, "history_turns": [7, 8, 9, 10, 11, 12], "tool_outputs_count": 0, "tool_output_indexes": []} |
| ollama.audit.jsonl | 3 | 1036 | — | — | — | — | — | — | {"blind_truncated_chars": 2429} |

## Observed p95 by part

- system_rules · 1036 tokens
- saved_preferences · 1 tokens
- long_term · 51 tokens
- history · 1 tokens
- tool_outputs · 1 tokens
- current_turn · 189 tokens
- repair · 1 tokens
