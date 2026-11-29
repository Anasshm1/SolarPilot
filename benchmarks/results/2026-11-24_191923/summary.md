# Bill reading benchmark – 2026-11-24 19:20

| Model | Provider | Bill fields correct | kWh correct | Edge cases | Valid JSON | Errors | Median time (s) | Tokens in / out | Cost per bill ($) | Cost per 1,000 bills ($) |
|---|---|---|---|---|---|---|---|---|---|---|
| gemini-3.5-flash-lite | google | 35% | 1/3 | 85% | 4/6 | 2 | 1.7 | 1598 / 164 | 0.0009 | 0.89 |
| gemini-4-hydrogen | google | 0% | 0/3 | 0% | 0/6 | 6 | – | – | – | – |

Rule: cheapest model with every kWh correct, at least 90% of bill fields correct, no errors and a median time of 15 s or less.
Suggested model: none meets the rule.

Errors:
- gemini-3.5-flash-lite: google: API error 503: This model is currently experiencing high demand. Spikes in demand are usually temporary. Please try again later.
- gemini-4-hydrogen: google: API error 503: This model is currently experiencing high demand. Spikes in demand are usually temporary. Please try again later.
