# Cost estimate

- **Run:** 2026-12-07, run log `logs/runs.jsonl` (26 AI calls: 14 with `gpt-6-luna`, 12 with `gpt-4.1-mini`).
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
| gpt-6-luna | 8,998 | 1,878 | 8,998 × 0.10 / 1M + 1,878 × 0.50 / 1M = **USD 0.00184** | USD 0.001857 | 11.0 / 16.8 |
| gpt-4.1-mini | 8,956 | 509 | 8,956 × 0.40 / 1M + 509 × 1.60 / 1M = **USD 0.00440** | USD 0.004398 | 7.0 / 14.4 |

The calculation agrees with the run log to within 1 % (the log prices each call by its own token counts). Cached-input
discounts were not counted, so the real bill can be lower.

`gpt-6-luna` is cheaper per question even though it writes more, because its input price is a quarter of
`gpt-4.1-mini`'s and the input (about 9,000 tokens) is most of each question. It also found more reasons
(see `evaluation.md`), so it is the default.

## Per month

The volume assumption: 12 products, and price questions cluster after the year-end and mid-year price updates.
Assume 3 buyers each ask about every product for about 10 distributors in the busy month, and re-ask after each
data refresh:
12 products × 10 distributors × 1.5 (re-asks) ≈ **180 questions in a busy month** (fewer in quiet months).

| Model | Busy month (180 questions) | Whole year (about 600 questions) |
| --- | --- | --- |
| gpt-6-luna | USD 0.33 | USD 1.10 |
| gpt-4.1-mini | USD 0.79 | USD 2.64 |

The comparison and the raw reasons need no AI and cost nothing. A page refresh reuses the cached answer and makes
no new call. The daily cap `DAILY_COST_CAP_USD` (default USD 2.00, about 1,000 questions) stops runaway spending;
after it, the rule-based answer is shown.

## Users and load

It is a single-user desktop program. Loading all files takes 5.4 s once; each answer without AI takes about 0.1 s,
and with AI about 11 s (slowest 17 s, timeout 30 s). Several buyers can each run their own copy; the limit is the
OpenAI account's rate limit, far above this volume.
