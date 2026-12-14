# Travel-time model

Train: 2026-11-28 to 2026-12-08 (11 days)  
Test: 2026-12-09 to 2026-12-11 (3 days)

Mean absolute error on the test days (lower is better):

| | All slots | Busiest 25% of trips |
|---|---|---|
| Baseline (median per weekday + slot) | 5.5 min | 11.9 min |
| Model | 5.4 min | 12.4 min |

The model is 0% better than the baseline overall.

## What drives the prediction

Permutation importance: how much the error grows (minutes) when a feature is shuffled.

| Feature | Importance |
|---|---|
| minute_of_day | 0.84 |
| is_freezing | 0.15 |
| to_work | 0.13 |
| weekday_num | 0.00 |
| is_off_day | 0.00 |
| is_school_break | 0.00 |
| precip_mm | 0.00 |
| snow_cm | 0.00 |
