# Frozen final-run configuration

- Source Git revision d4ec9d1d12eebee78fdd7226a9fdc8cc47b911c1
- Freeze time UTC 2026-12-10T21:19:35+00:00
- Default model qwen2.5:3b with digest 357c53fb659c5076de1d65ccb0b397446227b71a42be9d1603d46168015c9e4b
- Comparison model llama3.2:3b with digest a80c4f17acd55265feec403c7aef86be0c25983ab279d83f3bcd3abbcb5b8b72
- Default system prompt v5 effective SHA-256 01ba7881a2049dab25ab1dd1e24b16fa1e2b764e8494c195b414b05a5e762920
- Raw system prompt SHA-256 439f928b85f7caaa9cf91d829b34de4b79ad90dad977c929ef9b84b578810841
- Raw observation prompt SHA-256 442458b2d53d212b8183fc816d0dcbced9571edb098f6f10d527cbcaf318b27d
- Default context 8192 tokens and output limit 512 tokens
- Default short-term memory recency with 6 recent turns
- Long-term relevance, recency and importance weights 0.55, 0.3, 0.15
- ReAct in interactive defaults with fault rate 0.20, seed 34, retry delay 150 ms, failure threshold 3, and circuit reset 31 s
- The application token-count cache is opt-in. The Task 5 cache arm explicitly enables it.
- Fixture-defined modes, faults and comparison settings appear in each recorded command and audit.
- Scripted test-plan dates 2026-10-25, 2026-11-20, 2026-11-21, 2026-11-22, 2026-11-23. Dated CLI sessions use November 20–22, 2026.
- Python 3.12.10, SQLite 3.49.1, Ollama 0.40.21. Hardware and quantization are in [environment.json](environment.json).

The tracked tree was clean at the freeze. The capture uses a fresh runtime directory. Existing local IDE and Streamlit settings and earlier runtime databases sit outside the measured runs.

## Default generation settings

| Purpose | Temperature | Seed | Prediction limit | JSON mode |
|---|---:|---:|---:|---|
| interpret | 0 | 34 | 512 | True |
| react_replan | 0 | 34 | 512 | True |
| repair | 0 | 34 | 512 | True |

## Input fingerprints

| Input | SHA-256 |
|---|---|
| data/seed.json | 77a500312b2135f92517412fb7edb00dc8c0a6c5e826c81e40358698353e3969 |
| data/test_plan_cases.json | 582224bc5f7ad29904ebc4f7ab7555e3db6a1ca69e91fb1881a4aedcff216d29 |
| data/Sample_billing_data_45.csv | ffa05fe8426cb34e9771c8278d510e6bf70f128ae43390f0bf7780e479bc472b |
| data/service_areas_outages.json | 456836dadcadb69bc144e922b8eb6b628963faaca7bc104e138b558f1152a012 |
| data/task4_retrieval_queries.json | a20c8e9347af0d35aef84bf6ae0c99ecf2e76656d65ccdcbcf143beafa9da519 |
| experiments/task2_cases.json | 0248c28913cad9e27f4bf47d999d6bdd9f30421ab19be72b6cc8a3749d3b4ffd |

The full scripted test plan and a three-repeat Ollama cohort contribute to the evidence. The live cohort uses B01, O03, M02, R03, X01, BR01. Recorded study cohorts and repeat counts appear with each experiment. Earlier broad evidence remains under experiments/results.
