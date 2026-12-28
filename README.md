# commute-tracker

Measures how long the drive between home (droga Hrabska, Falenty Nowe) and work (Warsaw Financial Center) takes, **every 10 minutes, every day**, together with the weather, and builds a profile per weekday.

Google Maps only shows a wide "typically 28 min to 1 h 10 min" range. This project collects real live-traffic samples, so after a few weeks you can see the actual median and the bad-day (p90) time for each 10-minute departure slot, per weekday, per route, and in rain vs dry weather.

## How it works

```
GitHub Actions (cron */10)  ->  commute/collect.py  ->  TomTom Routing API (live traffic, 3 routes)
                                        |           ->  Open-Meteo (current weather)
                                        v
                               data/YYYY-MM.csv  (committed back to the repo)

GitHub Actions (weekly)     ->  commute/analyze.py ->  reports/*.png + reports/summary.md
                            ->  commute/model.py   ->  reports/model.md
```

Each run asks for both directions (home -> work and work -> home), so the raw data has both directions at every time of day. The report then shows what matters for a commute:

- **morning, home -> work:** departures 05:00-11:00
- **afternoon, work -> home:** departures 13:00-21:00

The windows are set in `DIRECTIONS` at the top of `commute/analyze.py`.

Every chart is drawn in two looks: **viridis** in `reports/` and the original **classic** look (blue heatmap, distinct colour per weekday) in `reports/classic/`. Both are set in `THEMES` in `commute/analyze.py`.

The home point is the street (droga Hrabska), not a house number, so the exact address is never in the code or data.

### Routes

Every TomTom request asks for the fastest route **plus up to two alternatives** (still one request). Each route is labelled by its two longest roads, for example `S8 + Aleje Jerozolimskie` or `Żwirki i Wigury + DW634`. The main charts use the route that was fastest at that moment (`route_rank` 0). The report adds a chart and a table comparing the route variants, including how often each one was the fastest.

### Weather and calendar

- **Weather** comes from Open-Meteo (free, no key) for the midpoint of the trip, once per run.
- **Calendar flags** (`commute/calendar_pl.py`): Polish public holidays, bridge days (a working day between a holiday and a weekend) and Mazowieckie school breaks. Holidays and bridge days are left out of the weekday stats. **Add the next school year to `SCHOOL_BREAKS` when MEN publishes it** (usually in May).

The report shows the median peak-hour travel time in dry weather, rain and snow.

### Model

`python -m commute.model` trains a gradient-boosting model (scikit-learn) on weekday, time of day, holiday/bridge day, school break, precipitation, snowfall and "below freezing". It tests on the last 20% of days and compares with the simple "median for this weekday and slot" baseline. The result goes to `reports/model.md`, including which features matter most. It needs at least 14 days of data.

Predict a single trip:

```bash
python -m commute.model --depart "2026-12-01 08:00" --direction to_work --precip 1.5
```

### Columns in `data/*.csv`

| Column | Meaning |
|---|---|
| `timestamp_utc`, `timestamp_local` | when the sample was taken (local = Europe/Warsaw) |
| `date`, `weekday`, `slot` | local date, `Mon`..`Sun`, time rounded to the nearest 10 min |
| `direction` | `to_work` or `to_home` |
| `route_rank` | 0 = fastest at that moment, 1-2 = alternatives |
| `route_label`, `route_roads` | two longest roads; up to four, `|`-separated |
| `travel_min` | TomTom best estimate with live traffic |
| `no_traffic_min` | same route with empty roads |
| `historic_min` | TomTom's historical average for this time |
| `live_min` | live traffic incidents estimate |
| `delay_min` | delay caused by traffic |
| `length_km` | route length |
| `temp_c`, `precip_mm`, `rain_mm`, `snow_cm`, `weather_code`, `cloud_pct`, `wind_kmh` | current weather (Open-Meteo) |

Runs can start a minute or two late, and a sample can be skipped after a network error. That is why every row keeps its real timestamp and the analysis groups by the rounded `slot`.

## Setup (about 10 minutes)

1. **TomTom API key.** Create a free account at developer.tomtom.com and copy the default API key. The free plan covers the Routing API with no credit card.
2. **Add secrets** in *Settings -> Secrets and variables -> Actions*:
   - `TOMTOM_API_KEY` (required)
   - `HOME_COORDS` and `WORK_COORDS` as `lat,lon` (optional; defaults are droga Hrabska and WFC).
3. **Run it once by hand**: *Actions -> collect -> Run workflow*. A new file `data/YYYY-MM.csv` should appear.
4. After two weeks, run *Actions -> report -> Run workflow* (it also runs every Monday) and open `reports/summary.md` and `reports/model.md`.

## Scheduling (cron-job.org)

GitHub's own `schedule:` trigger turned out to run only 2-5 times a day instead of every 10 minutes, so `collect` is started from outside:

- **cron-job.org** (free) sends this request every 10 minutes:
  - `POST https://api.github.com/repos/OndrejMarvan/commute-tracker/actions/workflows/collect.yml/dispatches`
  - headers `Authorization: Bearer <token>`, `Accept: application/vnd.github+json`, `X-GitHub-Api-Version: 2022-11-28`, `Content-Type: application/json`
  - body `{"ref":"main"}`
- The token is a **fine-grained personal access token** limited to this repo (and its sister repo) with only **Actions: Read and write**. GitHub answers `204 No Content` when the run is queued.
- A run fails (and GitHub sends an email) only when the TomTom key is missing or rejected. A one-off network error just skips that sample with a warning.
- The weekly `report` still uses GitHub's own schedule, which is fine for once a week.

## Costs and limits

- **TomTom:** 2 requests every 10 min (alternatives come in the same request) = 288 a day, about 8,900 a month. The free Routing API allowance is 20,000 a month.
- **Open-Meteo:** 144 calls a day, far below its free limit (non-commercial use).
- **GitHub Actions:** free and unlimited on a **public** repo. On a **private** repo the free plan includes roughly 2,000 Linux minutes a month, and every run counts as at least 1 minute, so a 24/7 schedule (~4,300 runs) would not fit. For a private repo, limit the cron-job.org schedule, for example to weekdays 05:00-20:00.

## Publishing on Kaggle

```bash
python -m commute.export_kaggle          # builds kaggle_export/ (CSV + metadata + data card)
kaggle datasets create -p kaggle_export  # first upload; later: kaggle datasets version -p kaggle_export -m "update"
```

**Before the first upload, check TomTom's developer terms** on storing and republishing data from their API. The dataset is derived from TomTom routing results, and the metadata licence is left as `other` until that is clear. Weather from Open-Meteo is CC BY 4.0 and only needs attribution.

## Local use

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python -m pytest -q
TOMTOM_API_KEY=... python -m commute.collect   # one manual sample
python -m commute.analyze                       # charts + summary from data/
python -m commute.model                         # model report
```

Try the whole pipeline on fake data (never in the real `data/` folder):

```bash
python scripts/make_fake_data.py /tmp/fake
COMMUTE_DATA_DIR=/tmp/fake/data COMMUTE_REPORT_DIR=/tmp/fake/reports python -m commute.analyze
COMMUTE_DATA_DIR=/tmp/fake/data COMMUTE_REPORT_DIR=/tmp/fake/reports python -m commute.model
```
