# Task 5 monthly cost

The base workload assumes 200,000 customers, a daily contact rate of 1.5%, 30 days per month and 1 simultaneous request per replica.

Hosted figures apply published rates to the observed local token counts for all call purposes, including token counting. They are an equivalent workload estimate. Cloud server-hours use observed local provider duration as a proxy and assume serial service. The always-on estimate rounds up to whole servers at average load and applies the listed monthly cap and idle minimum.

| Configuration | Volume | Turns/month | GPT-5.4 mini | Claude Haiku 5.5 | Server-hours | Metered compute | Always-on servers | Always-on fleet |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| qwen-baseline | 0.5× | 67,500 | $170.08 | $22.40 | 163.9 | $20.48 | 1 | $84.00 |
| qwen-baseline | 1× | 135,000 | $340.17 | $44.80 | 327.7 | $40.96 | 1 | $84.00 |
| qwen-baseline | 2× | 270,000 | $680.33 | $89.60 | 655.4 | $81.93 | 1 | $84.00 |
| qwen-cache | 0.5× | 67,500 | $167.84 | $22.14 | 116.9 | $14.62 | 1 | $84.00 |
| qwen-cache | 1× | 135,000 | $335.68 | $44.28 | 233.9 | $29.24 | 1 | $84.00 |
| qwen-cache | 2× | 270,000 | $671.36 | $88.55 | 467.8 | $58.47 | 1 | $84.00 |

Published prices (USD)

- GPT-5.4 mini charges USD 0.75 per million input tokens and USD 4.50 per million output tokens. Accessed 2026-12-11. [Provider pricing](https://developers.openai.com/api/docs/models/gpt-5.4-mini)
- Claude Haiku 5.5 charges USD 0.10 per million input tokens and USD 0.50 per million output tokens. Accessed 2026-12-11. [Provider pricing](https://platform.claude.com/docs/en/about-claude/pricing)
- DigitalOcean regular CPU-Optimized Droplet, 4 vCPUs and 8 GiB RAM costs USD 0.12500 per hour, capped at USD 84.00 per month. Accessed 2026-12-11. [Provider pricing](https://www.digitalocean.com/pricing/droplets)

The audit file names, hashes and per-turn values are recorded in [cost.json](cost.json).
