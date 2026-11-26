from datetime import datetime, timezone

from commute.collect import round_to_slot, summary_to_row, TZ


def test_round_to_slot():
    assert round_to_slot(datetime(2026, 12, 1, 7, 34, tzinfo=TZ)) == "07:30"
    assert round_to_slot(datetime(2026, 12, 1, 7, 35, tzinfo=TZ)) == "07:40"
    assert round_to_slot(datetime(2026, 12, 1, 23, 56, tzinfo=TZ)) == "00:00"


def test_summary_to_row_local_time_and_minutes():
    summary = {
        "lengthInMeters": 18500,
        "travelTimeInSeconds": 2700,
        "trafficDelayInSeconds": 900,
        "noTrafficTravelTimeInSeconds": 1500,
        "historicTrafficTravelTimeInSeconds": 2400,
        "liveTrafficIncidentsTravelTimeInSeconds": 2650,
    }
    # 06:58 UTC on 1 Dec = 07:58 in Warsaw (CET)
    row = summary_to_row(summary, "to_work", datetime(2026, 12, 1, 6, 58, tzinfo=timezone.utc))
    assert row["timestamp_local"] == "2026-12-01 07:58:00"
    assert row["weekday"] == "Tue"
    assert row["slot"] == "08:00"
    assert row["travel_min"] == 45.0
    assert row["delay_min"] == 15.0
    assert row["length_km"] == 18.5


def test_missing_fields_stay_blank():
    row = summary_to_row({"travelTimeInSeconds": 600}, "to_home",
                         datetime(2026, 7, 1, 15, 0, tzinfo=timezone.utc))
    assert row["historic_min"] == ""
    assert row["timestamp_local"].endswith("17:00:00")  # CEST in summer
