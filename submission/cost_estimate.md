# Cost estimate

- **Run:** 2026-12-07, run log `logs/runs.jsonl` (98 AI calls over four evaluation runs). Figures below are from the final run `run_20261207_113156` (12 calls per model).
- **Default model:** `gpt-6-luna` (OpenAI). The comparison model is `gpt-4.1-mini`.
- **Prices** (standard tier, USD per 1 million tokens). Read on 2026-12-07 from
  <https://developers.openai.com/api/docs/pricing> (where platform.openai.com/docs/pricing redirects):

| Model | Input | Cached input | Output |
| --- | --- | --- | --- |
| gpt-6-luna | 0.10 | 0.01 | 0.50 |
| gpt-4.1-mini | 0.40 | 0.10 | 1.60 |

## Tokens and cost per question

One question is one product: one AI call with the changed items, their numbers and their 2026 remarks.

| Model | Avg tokens in | Avg tokens out | Cost per question (calculated) | Avg cost in the run log | Avg / slowest seconds |
| --- | --- | --- | --- | --- | --- |
| gpt-6-luna | 8,473 | 2,110 | 8,473 × 0.10 / 1M + 2,110 × 0.50 / 1M = **USD 0.00190** | USD 0.001903 | 13.8 / 21.5 |
| gpt-4.1-mini | 8,474 | 492 | 8,474 × 0.40 / 1M + 492 × 1.60 / 1M = **USD 0.00418** | USD 0.004178 | 6.7 / 11.9 |

The calculation agrees with the run log to within 1 % (the log prices each call by its own token counts). Cached-input
discounts were not counted, so the real bill can be lower.

`gpt-6-luna` is cheaper per question even though it writes more, because its input price is a quarter of
`gpt-4.1-mini`'s and the input (about 8,500 tokens) is most of each question. It also found more reasons
(see `evaluation.md`), so it is the default.

## Per month

The volume assumption: 12 products, and price questions cluster after the year-end and mid-year price updates.
Assume 3 buyers each ask about every product for about 10 distributors in the busy month, and re-ask after each
data refresh:
12 products × 10 distributors × 1.5 (re-asks) ≈ **180 questions in a busy month** (fewer in quiet months).

| Model | Busy month (180 questions) | Whole year (about 600 questions) |
| --- | --- | --- |
| gpt-6-luna | USD 0.34 | USD 1.14 |
| gpt-4.1-mini | USD 0.75 | USD 2.51 |

The comparison and the raw reasons need no AI and cost nothing. A page refresh reuses the cached answer and makes
no new call. The daily cap `DAILY_COST_CAP_USD` (default USD 2.00, about 1,000 questions) stops runaway spending;
after it, the rule-based answer is shown. Every call is priced, even without prices in the settings: known models
use the published prices above, unknown models deliberately high prices.

## Users and load

It is a single-user desktop program. Loading all files takes 5.4 s once; each answer without AI takes about 0.1 s,
and with AI about 14 s (slowest 21.5 s, timeout 30 s). Several buyers can each run their own copy; the limit is the
OpenAI account's rate limit, far above this volume.
