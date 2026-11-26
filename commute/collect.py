"""Collect one travel-time sample per direction from the TomTom Routing API.

Run every 10 minutes (GitHub Actions cron). Each run appends rows to
data/YYYY-MM.csv. Only the Python standard library is used, so the job
starts fast and needs no installs.

Environment variables:
    TOMTOM_API_KEY   required
    HOME_COORDS      "lat,lon" of home   (default: droga Hrabska, Falenty Nowe)
    WORK_COORDS      "lat,lon" of work   (default: Warsaw Financial Center)
"""

from __future__ import annotations

import csv
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

TZ = ZoneInfo("Europe/Warsaw")
DATA_DIR = Path(__file__).resolve().parent.parent / "data"

DEFAULT_HOME = "52.1365,20.9398"  # droga Hrabska, Falenty Nowe (street, not a house)
DEFAULT_WORK = "52.2334194,21.0016208"  # Warsaw Financial Center, Emilii Plater 53

API_URL = "https://api.tomtom.com/routing/1/calculateRoute/{locs}/json"

FIELDS = [
    "timestamp_utc",
    "timestamp_local",
    "date",
    "weekday",
    "slot",
    "direction",
    "travel_min",
    "no_traffic_min",
    "historic_min",
    "live_min",
    "delay_min",
    "length_km",
]


def round_to_slot(dt: datetime, minutes: int = 10) -> str:
    """Round a local datetime to the nearest slot, e.g. 07:34 -> '07:30'."""
    total = dt.hour * 60 + dt.minute + dt.second / 60
    slot = int(round(total / minutes) * minutes) % (24 * 60)
    return f"{slot // 60:02d}:{slot % 60:02d}"


def fetch_route(origin: str, destination: str, key: str, retries: int = 3) -> dict:
    params = {
        "key": key,
        "traffic": "true",
        "travelMode": "car",
        "routeType": "fastest",
        "departAt": "now",
        "computeTravelTimeFor": "all",
    }
    url = API_URL.format(locs=f"{origin}:{destination}") + "?" + urllib.parse.urlencode(params)
    last_err: Exception | None = None
    for attempt in range(retries):
        try:
            with urllib.request.urlopen(url, timeout=20) as resp:
                return json.load(resp)
        except (urllib.error.URLError, TimeoutError) as err:
            last_err = err
            time.sleep(2 * (attempt + 1))
    raise RuntimeError(f"TomTom request failed after {retries} tries: {last_err}")


def summary_to_row(summary: dict, direction: str, now_utc: datetime) -> dict:
    local = now_utc.astimezone(TZ)

    def minutes(field: str) -> float | str:
        value = summary.get(field)
        return round(value / 60, 2) if value is not None else ""

    return {
        "timestamp_utc": now_utc.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "timestamp_local": local.strftime("%Y-%m-%d %H:%M:%S"),
        "date": local.strftime("%Y-%m-%d"),
        "weekday": local.strftime("%a"),
        "slot": round_to_slot(local),
        "direction": direction,
        "travel_min": minutes("travelTimeInSeconds"),
        "no_traffic_min": minutes("noTrafficTravelTimeInSeconds"),
        "historic_min": minutes("historicTrafficTravelTimeInSeconds"),
        "live_min": minutes("liveTrafficIncidentsTravelTimeInSeconds"),
        "delay_min": minutes("trafficDelayInSeconds"),
        "length_km": round(summary.get("lengthInMeters", 0) / 1000, 2),
    }


def append_rows(rows: list[dict], now_utc: datetime) -> Path:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    path = DATA_DIR / f"{now_utc.astimezone(TZ):%Y-%m}.csv"
    new_file = not path.exists()
    with path.open("a", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDS)
        if new_file:
            writer.writeheader()
        writer.writerows(rows)
    return path


def main() -> int:
    key = os.environ.get("TOMTOM_API_KEY")
    if not key:
        print("TOMTOM_API_KEY is not set", file=sys.stderr)
        return 1
    home = os.environ.get("HOME_COORDS") or DEFAULT_HOME
    work = os.environ.get("WORK_COORDS") or DEFAULT_WORK

    now_utc = datetime.now(timezone.utc)
    rows, errors = [], []
    for direction, (a, b) in {"to_work": (home, work), "to_home": (work, home)}.items():
        try:
            data = fetch_route(a, b, key)
            rows.append(summary_to_row(data["routes"][0]["summary"], direction, now_utc))
        except Exception as err:  # keep the other direction even if one fails
            errors.append(f"{direction}: {err}")

    if rows:
        path = append_rows(rows, now_utc)
        for r in rows:
            print(f"{r['timestamp_local']} {r['direction']:8s} {r['travel_min']} min -> {path.name}")
    for e in errors:
        print(e, file=sys.stderr)
    return 0 if rows else 1


if __name__ == "__main__":
    sys.exit(main())
