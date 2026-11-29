# Bill reading benchmark – 2026-11-24 19:36

| Model | Provider | Bill fields correct | kWh correct | Edge cases | Valid JSON | Errors | Median time (s) | Tokens in / out | Cost per bill ($) | Cost per 1,000 bills ($) |
|---|---|---|---|---|---|---|---|---|---|---|
| gemini-3.5-flash-lite | google | 97% | 3/3 | 85% | 6/6 | 0 | 11.7 | 1600 / 166 | 0.0009 | 0.89 |
| gemini-4-hydrogen | google | 0% | 0/3 | 0% | 0/6 | 6 | – | – | – | – |

Rule: cheapest model with every kWh correct, at least 90% of bill fields correct, no errors and a median time of 15 s or less.
Suggested model: **gemini-3.5-flash-lite**

Errors:
- gemini-4-hydrogen: google: API error 429: You exceeded your current quota, please check your plan and billing details. For more information on this error, head to: https://aistudio.google.com/docs/rate-limits. To monitor your current usage, head to: https://ai.dev/rate-limit. 
* Quota exceeded for metric: generativelanguage.googleapis.com/generate_content_free_tier_requests, limit: 20, model: gemini-4-hydrogen, description: Generate content requests per day limit exceeded on Free Tier. See https://aistudio.google.com/docs/rate-limits.
Please retry in 13h26m52.746456879s.
