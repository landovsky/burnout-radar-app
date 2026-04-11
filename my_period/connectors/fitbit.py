import base64
from datetime import date, datetime, timedelta, timezone

import httpx
from sqlalchemy import select

from my_period.config import FITBIT_CLIENT_ID, FITBIT_CLIENT_SECRET, FITBIT_TOKEN_URL
from my_period.db import engine, tokens, daily_metrics

API_BASE = "https://api.fitbit.com"


def _get_tokens():
    with engine.connect() as conn:
        row = conn.execute(select(tokens).where(tokens.c.provider == "fitbit")).first()
    if not row:
        raise RuntimeError("Fitbit not connected. Visit /auth/login first.")
    return row


def _refresh_if_needed(row):
    if row.expires_at and row.expires_at.replace(tzinfo=timezone.utc) > datetime.now(timezone.utc):
        return row.access_token

    basic = base64.b64encode(f"{FITBIT_CLIENT_ID}:{FITBIT_CLIENT_SECRET}".encode()).decode()
    with httpx.Client() as client:
        resp = client.post(
            FITBIT_TOKEN_URL,
            headers={
                "Authorization": f"Basic {basic}",
                "Content-Type": "application/x-www-form-urlencoded",
            },
            data={
                "grant_type": "refresh_token",
                "refresh_token": row.refresh_token,
            },
        )
        resp.raise_for_status()
        data = resp.json()

    expires_at = datetime.now(timezone.utc) + timedelta(seconds=data["expires_in"])
    with engine.begin() as conn:
        conn.execute(
            tokens.update()
            .where(tokens.c.provider == "fitbit")
            .values(
                access_token=data["access_token"],
                refresh_token=data["refresh_token"],
                expires_at=expires_at,
            )
        )
    return data["access_token"]


def _api_get(path: str) -> dict:
    row = _get_tokens()
    access_token = _refresh_if_needed(row)
    with httpx.Client() as client:
        resp = client.get(
            f"{API_BASE}{path}",
            headers={"Authorization": f"Bearer {access_token}"},
        )
        resp.raise_for_status()
        return resp.json()


def _upsert_metric(conn, d: date, metric: str, value: float):
    existing = conn.execute(
        select(daily_metrics).where(
            daily_metrics.c.date == d,
            daily_metrics.c.source == "fitbit",
            daily_metrics.c.metric == metric,
        )
    ).first()
    if existing:
        conn.execute(
            daily_metrics.update()
            .where(daily_metrics.c.id == existing.id)
            .values(value=value)
        )
    else:
        conn.execute(
            daily_metrics.insert().values(
                date=d, source="fitbit", metric=metric, value=value
            )
        )


def sync_sleep(d: date):
    data = _api_get(f"/1.2/user/-/sleep/date/{d.isoformat()}.json")
    if not data.get("sleep"):
        return

    # Use the main (longest) sleep log
    main_sleep = max(data["sleep"], key=lambda s: s.get("duration", 0))

    metrics = {
        "sleep_duration_min": main_sleep.get("duration", 0) / 60000,
        "sleep_efficiency": main_sleep.get("efficiency", 0),
    }

    stages = main_sleep.get("levels", {}).get("summary", {})
    for stage in ("deep", "light", "rem", "wake"):
        if stage in stages:
            metrics[f"sleep_{stage}_min"] = stages[stage].get("minutes", 0)

    with engine.begin() as conn:
        for metric, value in metrics.items():
            _upsert_metric(conn, d, metric, value)


def sync_heart(d: date):
    data = _api_get(f"/1/user/-/activities/heart/date/{d.isoformat()}/1d.json")
    activities = data.get("activities-heart", [])
    if not activities:
        return

    resting_hr = activities[0].get("value", {}).get("restingHeartRate")
    if resting_hr:
        with engine.begin() as conn:
            _upsert_metric(conn, d, "resting_hr", resting_hr)


def sync_hrv(d: date):
    data = _api_get(f"/1/user/-/hrv/date/{d.isoformat()}.json")
    hrv_entries = data.get("hrv", [])
    if not hrv_entries:
        return

    daily_rmssd = hrv_entries[0].get("value", {}).get("dailyRmssd")
    if daily_rmssd:
        with engine.begin() as conn:
            _upsert_metric(conn, d, "hrv_rmssd", daily_rmssd)


def sync_activity(d: date):
    data = _api_get(f"/1/user/-/activities/date/{d.isoformat()}.json")
    summary = data.get("summary", {})

    metrics = {}
    if "steps" in summary:
        metrics["steps"] = summary["steps"]
    if "veryActiveMinutes" in summary:
        metrics["active_minutes"] = summary["veryActiveMinutes"] + summary.get("fairlyActiveMinutes", 0)
    if "sedentaryMinutes" in summary:
        metrics["sedentary_minutes"] = summary["sedentaryMinutes"]

    with engine.begin() as conn:
        for metric, value in metrics.items():
            _upsert_metric(conn, d, metric, value)


def sync_breathing_rate(d: date):
    data = _api_get(f"/1/user/-/br/date/{d.isoformat()}.json")
    br_entries = data.get("br", [])
    if not br_entries:
        return

    breathing_rate = br_entries[0].get("value", {}).get("breathingRate")
    if breathing_rate:
        with engine.begin() as conn:
            _upsert_metric(conn, d, "breathing_rate", breathing_rate)


def sync_skin_temperature(d: date):
    data = _api_get(f"/1/user/-/temp/skin/date/{d.isoformat()}.json")
    temp_entries = data.get("tempSkin", [])
    if not temp_entries:
        return

    nightly_relative = temp_entries[0].get("value", {}).get("nightlyRelative")
    if nightly_relative is not None:
        with engine.begin() as conn:
            _upsert_metric(conn, d, "skin_temp_deviation", nightly_relative)


def sync_spo2(d: date):
    data = _api_get(f"/1/user/-/spo2/date/{d.isoformat()}.json")
    value = data.get("value", {})
    if not value:
        return

    metrics = {}
    if "avg" in value:
        metrics["spo2_avg"] = value["avg"]
    if "min" in value:
        metrics["spo2_min"] = value["min"]

    if metrics:
        with engine.begin() as conn:
            for metric, val in metrics.items():
                _upsert_metric(conn, d, metric, val)


def sync_day(d: date):
    """Sync all Fitbit data for a single day."""
    sync_sleep(d)
    sync_heart(d)
    sync_hrv(d)
    sync_activity(d)
    sync_breathing_rate(d)
    sync_skin_temperature(d)
    sync_spo2(d)


def sync_range(start: date, end: date):
    """Sync all Fitbit data for a date range (inclusive)."""
    current = start
    while current <= end:
        print(f"Syncing Fitbit data for {current.isoformat()}...")
        sync_day(current)
        current += timedelta(days=1)
