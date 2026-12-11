# Task 4 token budget comparison

[Source results](results.jsonl).

| Policy | Estimated tokens | Estimated budget | Protected parts retained |
| --- | ---: | ---: | --- |
| priority | 296 | 324 | True |
| oldest | 296 | 324 | True |
| blind | 329 | 324 | False |

| Live policy | Prompt tokens | Budget | Protected parts | Valid expected plan |
| --- | ---: | ---: | --- | --- |
| priority | 1315 | 1384 | True | True |
| oldest | 1315 | 1384 | True | True |
| blind | 758 | 1384 | False | False |

| Target | Repeat | Observed prompt tokens | Latency ms |
| ---: | ---: | ---: | ---: |
| 1024 | 1 | 1072 | 9657.0 |
| 1024 | 2 | 1072 | 421.0 |
| 1024 | 3 | 1072 | 469.0 |
| 2048 | 1 | 1996 | 18078.0 |
| 2048 | 2 | 1996 | 7407.0 |
| 2048 | 3 | 1996 | 8218.0 |
| 4096 | 1 | 4042 | 39219.0 |
| 4096 | 2 | 4042 | 14422.0 |
| 4096 | 3 | 4042 | 23891.0 |
| 8192 | 1 | 8145 | 85250.0 |
| 8192 | 2 | 8145 | 18250.0 |
| 8192 | 3 | 8145 | 21172.0 |
