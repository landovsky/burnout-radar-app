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
    import time as _time

    row = _get_tokens()
    access_token = _refresh_if_needed(row)
    with httpx.Client(timeout=30) as client:
        resp = client.get(
            f"{API_BASE}{path}",
            headers={"Authorization": f"Bearer {access_token}"},
        )
        # Handle rate limiting with proper backoff using Fitbit headers
        if resp.status_code == 429:
            reset_secs = int(resp.headers.get("Fitbit-Rate-Limit-Reset", "3600"))
            print(f"  ⏳ Rate limited. Waiting {reset_secs}s for reset...", flush=True)
            _time.sleep(reset_secs + 5)
            # Retry once after waiting
            resp = client.get(
                f"{API_BASE}{path}",
                headers={"Authorization": f"Bearer {access_token}"},
            )
        # Retry transient server errors (5xx) with backoff
        if resp.status_code >= 500:
            for attempt in range(3):
                wait = 10 * (attempt + 1)
                print(f"  ⚠️ {resp.status_code} from Fitbit API, retrying in {wait}s (attempt {attempt + 1}/3)...", flush=True)
                _time.sleep(wait)
                resp = client.get(
                    f"{API_BASE}{path}",
                    headers={"Authorization": f"Bearer {access_token}"},
                )
                if resp.status_code < 500:
                    break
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


# ── Single-day sync functions (kept for individual day updates) ──────────

def sync_sleep(d: date):
    data = _api_get(f"/1.2/user/-/sleep/date/{d.isoformat()}.json")
    if not data.get("sleep"):
        return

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


# ── Batch/range sync functions (use date-range API endpoints) ────────────
# These dramatically reduce API calls: 1 call per 30-day chunk instead of
# 1 call per day. Fitbit allows up to 30-day ranges for most endpoints.

def _date_chunks(start: date, end: date, chunk_days: int = 30):
    """Yield (chunk_start, chunk_end) pairs covering start..end."""
    current = start
    while current <= end:
        chunk_end = min(current + timedelta(days=chunk_days - 1), end)
        yield current, chunk_end
        current = chunk_end + timedelta(days=1)


def sync_sleep_range(start: date, end: date):
    """Sync sleep data for a date range using the range endpoint."""
    data = _api_get(f"/1.2/user/-/sleep/date/{start.isoformat()}/{end.isoformat()}.json")
    if not data.get("sleep"):
        return

    # Group sleep logs by date, pick longest per day
    by_date: dict[str, list] = {}
    for entry in data["sleep"]:
        ds = entry.get("dateOfSleep", "")
        if ds:
            by_date.setdefault(ds, []).append(entry)

    with engine.begin() as conn:
        for ds, entries in by_date.items():
            d = date.fromisoformat(ds)
            main_sleep = max(entries, key=lambda s: s.get("duration", 0))
            metrics = {
                "sleep_duration_min": main_sleep.get("duration", 0) / 60000,
                "sleep_efficiency": main_sleep.get("efficiency", 0),
            }
            stages = main_sleep.get("levels", {}).get("summary", {})
            for stage in ("deep", "light", "rem", "wake"):
                if stage in stages:
                    metrics[f"sleep_{stage}_min"] = stages[stage].get("minutes", 0)

            for metric, value in metrics.items():
                _upsert_metric(conn, d, metric, value)


def sync_heart_range(start: date, end: date):
    """Sync resting HR for a date range."""
    data = _api_get(f"/1/user/-/activities/heart/date/{start.isoformat()}/{end.isoformat()}.json")
    activities = data.get("activities-heart", [])

    with engine.begin() as conn:
        for entry in activities:
            ds = entry.get("dateTime", "")
            resting_hr = entry.get("value", {}).get("restingHeartRate")
            if ds and resting_hr:
                _upsert_metric(conn, date.fromisoformat(ds), "resting_hr", resting_hr)


def sync_hrv_range(start: date, end: date):
    """Sync HRV RMSSD for a date range."""
    data = _api_get(f"/1/user/-/hrv/date/{start.isoformat()}/{end.isoformat()}.json")
    hrv_entries = data.get("hrv", [])

    with engine.begin() as conn:
        for entry in hrv_entries:
            ds = entry.get("dateTime", "")
            daily_rmssd = entry.get("value", {}).get("dailyRmssd")
            if ds and daily_rmssd:
                _upsert_metric(conn, date.fromisoformat(ds), "hrv_rmssd", daily_rmssd)


def sync_activity_range(start: date, end: date):
    """Sync activity for a date range. Activity endpoint only supports single-day,
    so we use the time series endpoints for steps and active minutes."""
    # Steps time series
    steps_data = _api_get(f"/1/user/-/activities/steps/date/{start.isoformat()}/{end.isoformat()}.json")
    steps_list = steps_data.get("activities-steps", [])

    # Active minutes (fairly + very)
    fairly_data = _api_get(f"/1/user/-/activities/minutesFairlyActive/date/{start.isoformat()}/{end.isoformat()}.json")
    very_data = _api_get(f"/1/user/-/activities/minutesVeryActive/date/{start.isoformat()}/{end.isoformat()}.json")
    fairly_list = {e["dateTime"]: float(e["value"]) for e in fairly_data.get("activities-minutesFairlyActive", [])}
    very_list = {e["dateTime"]: float(e["value"]) for e in very_data.get("activities-minutesVeryActive", [])}

    # Sedentary
    sed_data = _api_get(f"/1/user/-/activities/minutesSedentary/date/{start.isoformat()}/{end.isoformat()}.json")
    sed_list = {e["dateTime"]: float(e["value"]) for e in sed_data.get("activities-minutesSedentary", [])}

    with engine.begin() as conn:
        for entry in steps_list:
            ds = entry.get("dateTime", "")
            val = entry.get("value", "0")
            if ds and val != "0":
                d = date.fromisoformat(ds)
                _upsert_metric(conn, d, "steps", float(val))
                active = fairly_list.get(ds, 0) + very_list.get(ds, 0)
                if active > 0:
                    _upsert_metric(conn, d, "active_minutes", active)
                sed = sed_list.get(ds, 0)
                if sed > 0:
                    _upsert_metric(conn, d, "sedentary_minutes", sed)


def sync_breathing_rate_range(start: date, end: date):
    """Sync breathing rate for a date range."""
    data = _api_get(f"/1/user/-/br/date/{start.isoformat()}/{end.isoformat()}.json")
    br_entries = data.get("br", [])

    with engine.begin() as conn:
        for entry in br_entries:
            ds = entry.get("dateTime", "")
            breathing_rate = entry.get("value", {}).get("breathingRate")
            if ds and breathing_rate:
                _upsert_metric(conn, date.fromisoformat(ds), "breathing_rate", breathing_rate)


def sync_skin_temperature_range(start: date, end: date):
    """Sync skin temperature for a date range."""
    data = _api_get(f"/1/user/-/temp/skin/date/{start.isoformat()}/{end.isoformat()}.json")
    temp_entries = data.get("tempSkin", [])

    with engine.begin() as conn:
        for entry in temp_entries:
            ds = entry.get("dateTime", "")
            nightly_relative = entry.get("value", {}).get("nightlyRelative")
            if ds and nightly_relative is not None:
                _upsert_metric(conn, date.fromisoformat(ds), "skin_temp_deviation", nightly_relative)


def sync_spo2_range(start: date, end: date):
    """Sync SpO2 for a date range."""
    data = _api_get(f"/1/user/-/spo2/date/{start.isoformat()}/{end.isoformat()}.json")
    # Range endpoint returns a list directly
    entries = data if isinstance(data, list) else data.get("value", []) if isinstance(data.get("value"), list) else []

    with engine.begin() as conn:
        for entry in entries:
            ds = entry.get("dateTime", "")
            value = entry.get("value", {})
            if ds and isinstance(value, dict):
                d = date.fromisoformat(ds)
                if "avg" in value:
                    _upsert_metric(conn, d, "spo2_avg", value["avg"])
                if "min" in value:
                    _upsert_metric(conn, d, "spo2_min", value["min"])


def sync_range_batch(start: date, end: date):
    """Sync all Fitbit data using batch range endpoints.

    Uses 30-day chunks to stay within API limits.
    ~7 API calls per chunk instead of ~7 per day.
    For 365 days: ~84 calls instead of ~2,555.
    """
    range_syncs = [
        ("sleep", sync_sleep_range),
        ("heart", sync_heart_range),
        ("hrv", sync_hrv_range),
        ("activity", sync_activity_range),  # uses 4 API calls internally
        ("breathing_rate", sync_breathing_rate_range),
        ("skin_temp", sync_skin_temperature_range),
        ("spo2", sync_spo2_range),
    ]

    for chunk_start, chunk_end in _date_chunks(start, end, chunk_days=30):
        print(f"\n── Chunk {chunk_start} to {chunk_end} ──", flush=True)
        for name, sync_fn in range_syncs:
            try:
                print(f"  {name}...", end=" ", flush=True)
                sync_fn(chunk_start, chunk_end)
                print("OK", flush=True)
            except Exception as e:
                err = str(e)[:100]
                print(f"FAILED: {err}", flush=True)


def sync_range(start: date, end: date):
    """Sync all Fitbit data for a date range (inclusive). Legacy per-day method."""
    current = start
    while current <= end:
        print(f"Syncing Fitbit data for {current.isoformat()}...")
        sync_day(current)
        current += timedelta(days=1)
