# commute-tracker

Measures how long the drive between home (droga Hrabska, Falenty Nowe) and work (Warsaw Financial Center) takes, **every 10 minutes, every day**, and builds a profile per weekday.

Google Maps only shows a wide "typically 28 min to 1 h 10 min" range. This project collects real live-traffic samples, so after a few weeks you can see the actual median and the bad-day (p90) time for each 10-minute departure slot, per weekday.

## How it works

```
GitHub Actions (cron */10)  ->  commute/collect.py  ->  TomTom Routing API (live traffic)
                                        |
                                        v
                               data/YYYY-MM.csv  (committed back to the repo)

GitHub Actions (weekly)     ->  commute/analyze.py ->  reports/*.png + reports/summary.md
```

Each run asks for both directions (home -> work and work -> home), so the raw data has both directions at every time of day. The report then shows what matters for a commute:

- **morning, home -> work:** departures 05:00-11:00
- **afternoon, work -> home:** departures 13:00-21:00

The windows are set in `DIRECTIONS` at the top of `commute/analyze.py`.

Every chart is drawn in two looks: **viridis** in `reports/` and the original **classic** look (blue heatmap, distinct colour per weekday) in `reports/classic/`. Both are set in `THEMES` in `commute/analyze.py`.

The home point is the street (droga Hrabska), not a house number, so the exact address is never in the code or data.

### Columns in `data/*.csv`

| Column | Meaning |
|---|---|
| `timestamp_utc`, `timestamp_local` | when the sample was taken (local = Europe/Warsaw) |
| `date`, `weekday`, `slot` | local date, `Mon`..`Sun`, time rounded to the nearest 10 min |
| `direction` | `to_work` or `to_home` |
| `travel_min` | TomTom best estimate with live traffic |
| `no_traffic_min` | same route with empty roads |
| `historic_min` | TomTom's historical average for this time |
| `live_min` | live traffic incidents estimate |
| `delay_min` | delay caused by traffic |
| `length_km` | route length |

GitHub cron is not exact (runs often start a few minutes late, and some get skipped under load). That is why every row keeps its real timestamp and the analysis groups by the rounded `slot`.

## Setup (about 10 minutes)

1. **TomTom API key.** Create a free account at developer.tomtom.com and copy the default API key. The free plan covers the Routing API with no credit card.
2. **Create the repo** and push this folder.
3. **Add secrets** in *Settings -> Secrets and variables -> Actions*:
   - `TOMTOM_API_KEY` (required)
   - `HOME_COORDS` and `WORK_COORDS` as `lat,lon` (optional; defaults are droga Hrabska and WFC). Only needed if you want a different point; a secret never shows up in the code or the data.
4. **Run it once by hand**: *Actions -> collect -> Run workflow*. A new file `data/YYYY-MM.csv` should appear.
5. After a week or two, run *Actions -> report -> Run workflow* (it also runs every Monday) and open `reports/summary.md`.

## Costs and limits

- **TomTom:** 2 requests every 10 min = 288 a day, about 8,900 a month. The free Routing API allowance is 20,000 a month.
- **GitHub Actions:** free and unlimited on a **public** repo. On a **private** repo the free plan includes roughly 2,000 Linux minutes a month, and every run counts as at least 1 minute, so a 24/7 schedule (~4,300 runs) would not fit. For a private repo, limit the schedule, for example weekdays 05:00-20:00 Warsaw time:
  ```yaml
  - cron: "*/10 4-18 * * 1-5"   # UTC; shifts by 1 h in summer
  ```
  The data itself (travel minutes) reveals nothing sensitive, and the coordinates live in secrets, so a public repo is the simpler choice.

## Local use

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python -m pytest -q
TOMTOM_API_KEY=... python -m commute.collect   # one manual sample
python -m commute.analyze                       # charts + summary from data/
```

## Ideas for later

- Add weather (rain makes Warsaw traffic noticeably worse) from Open-Meteo, free and no key.
- Compare the S8 vs Al. Jerozolimskie routes by adding a via-point.
- Small model: predict travel time from weekday, slot, school holidays and weather.
- Publish the dataset on Kaggle once there are a few months of data.
