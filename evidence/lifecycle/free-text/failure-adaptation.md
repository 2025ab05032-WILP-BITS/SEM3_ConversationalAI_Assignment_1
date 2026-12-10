# Failure adaptation

Git revision 8459ea74c80e20ee8245ba49aff233218135353b · Ollama model qwen2.5:3b · digest 357c53fb659c5076de1d65ccb0b397446227b71a42be9d1603d46168015c9e4b
Prompt v5 (SHA-256 01ba7881a2049dab25ab1dd1e24b16fa1e2b764e8494c195b414b05a5e762920) · session date 2026-11-21
Token-count cache false · [Unedited audit](failure-adaptation.audit.jsonl) · SHA-256 ab69cfc74be305c98a34b8d80b7a333e437d7fb2fe6dc3844596137349f6009e

## Synthetic CLI conversation

**Turn 1 request**

> Check for outages in North and South. Show my latest bill only if North has an outage.

**ServiceMate reply**

> I couldn’t interpret the request safely. Please rephrase the bill or outage lookup.

## Audit timeline

The audit records intent kinds, tool names and outcome codes. Case details and reply text above come from the synthetic CLI conversation. Tool arguments are outside the audit schema.

| Turn | Stage | Activity | Outcome | Call ID | Input tokens | Output tokens | Elapsed ms |
|---|---|---|---|---|---:|---:|---:|
| 1 | Understand | Agent receives the synthetic request | — | — | — | — | — |
| 1 | Understand | token_count | ok | 746734e0e576488ea2fe3b5be72eca06 | 1224 | 1 | 171 |
| 1 | Understand | token_count | ok | c5f3142c5c5446ffb0560bab342e219e | 1 | 1 | 188 |
| 1 | Understand | token_count | ok | a4b2f675d0e44d07b24bd15bb5cbcb2e | 1 | 1 | 187 |
| 1 | Understand | token_count | ok | 82b0fd7807534daab74c9d6caec4bcab | 1 | 1 | 188 |
| 1 | Understand | token_count | ok | c062478fd7be4fc8a8bd6e6e1d4933fc | 1 | 1 | 156 |
| 1 | Understand | token_count | ok | d8e3e9091e3145a6a942cd9c9bf8aa4d | 21 | 1 | 906 |
| 1 | Understand | token_count | ok | 486748ec57f64e68a59bfee44aa04dda | 1 | 1 | 219 |
| 1 | Understand | token_count | ok | c9f42093114f489489f8b8d0baaa5fe6 | 44 | 1 | 860 |
| 1 | Understand | token_count | ok | a3103154dfe5421781553474d9c1cae8 | 1 | 1 | 140 |
| 1 | Understand | token_count | ok | 3f98dddaea574329a6b7c8e7836a16a6 | 1 | 1 | 141 |
| 1 | Understand | token_count | ok | 720cafaa42dc428fa178bcea84b73101 | 1 | 1 | 156 |
| 1 | Understand | token_count | ok | 98a1747888d64c428be02ff3b5d5a77b | 1 | 1 | 156 |
| 1 | Understand | token_count | ok | bae4fb3cbc1f481faa77c844aa72a2b8 | 21 | 1 | 203 |
| 1 | Understand | token_count | ok | f60f5bfee3a241349634a76978bca23f | 1 | 1 | 204 |
| 1 | Understand | interpret | ok | 85f3c9e923644d1c82646b177a1cc875 | 1286 | 58 | 10531 |
| 1 | Plan | Interpretation or adaptation validation | DUPLICATE_KEY | 1:model:1 | — | — | — |
| 1 | Understand | token_count | ok | 8d12cc5bbbfe4ed294c0745aea8adbce | 1224 | 1 | 375 |
| 1 | Understand | token_count | ok | 5fc3b4cb929549b6a3aa88e23c7a3288 | 1 | 1 | 203 |
| 1 | Understand | token_count | ok | 5df92547074e4ed59b976ba792fa6322 | 1 | 1 | 172 |
| 1 | Understand | token_count | ok | e4bbcf45ab714cdcabc76aa65f736d84 | 1 | 1 | 187 |
| 1 | Understand | token_count | ok | bf6e724da4ef4080a6146ab14529c299 | 1 | 1 | 219 |
| 1 | Understand | token_count | ok | 77b3ca2f06684c5fa6269608cf6e1044 | 21 | 1 | 328 |
| 1 | Understand | token_count | ok | 8b9f285fb30b4d56a52057f98967b46e | 5 | 1 | 453 |
| 1 | Understand | token_count | ok | b9bb0c09965242bbb5b7a27b04fbca34 | 46 | 1 | 578 |
| 1 | Understand | token_count | ok | 2da73eaded7e42d0bbb8d3cdd738845d | 1 | 1 | 219 |
| 1 | Understand | token_count | ok | 0004684ce1ee4157aa151a3e907cad3b | 1 | 1 | 203 |
| 1 | Understand | token_count | ok | 7df04c113ced4178bbce70cbcf648012 | 1 | 1 | 219 |
| 1 | Understand | token_count | ok | 848d233b679441618dd39423e938b859 | 1 | 1 | 203 |
| 1 | Understand | token_count | ok | 2ed3aa509e734a55af10a7f07be57d58 | 21 | 1 | 188 |
| 1 | Understand | token_count | ok | 557cb4cc2ce5491181d7efcd3683cfec | 5 | 1 | 218 |
| 1 | Understand | repair | ok | 39479e77b4cb48c0bcb3f4a2c5dd29f7 | 1302 | 58 | 10875 |
| 1 | Plan | Interpretation or adaptation validation | DUPLICATE_KEY | 1:model:2 | — | — | — |
| 1 | Respond | Application renders the customer reply | CLARIFICATION_REQUIRED | — | — | — | 29046 |
| Total | All turns | Measured provider tokens and sum of reply wall times | — | 30 physical LLM calls | 5238 | 144 | 29046 |

A dash means the event supplies no measurement for that column. The token total counts each physical Ollama call once, including token counting and retries. Reply latency covers the whole turn, so it already includes any tool and provider times shown above.

The observed outcome differed from the programmed scenario check.
