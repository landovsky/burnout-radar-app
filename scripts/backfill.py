"""Resilient Fitbit backfill — skips days already synced, retries on failure, resumable."""

import sqlite3
import time
from datetime import date, timedelta

from my_period.connectors.fitbit import sync_day
from my_period.db import DB_PATH

FULL_METRIC_COUNT = 15  # A fully synced day has up to 15 metrics (11 original + breathing_rate, skin_temp_deviation, spo2_avg, spo2_min)
MIN_METRIC_COUNT = 12   # Below this, re-sync the day (missing new metrics)


def get_synced_dates() -> dict[str, int]:
    """Return {date_str: metric_count} for all existing Fitbit data."""
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute(
        "SELECT date, COUNT(*) FROM daily_metrics WHERE source='fitbit' GROUP BY date"
    )
    result = {row[0]: row[1] for row in cur.fetchall()}
    conn.close()
    return result


def backfill(start: date, end: date):
    synced = get_synced_dates()
    current = start
    total = (end - start).days + 1
    done = 0
    skipped = 0
    errors = []

    while current <= end:
        ds = current.isoformat()
        count = synced.get(ds, 0)

        if count >= MIN_METRIC_COUNT:
            skipped += 1
            current += timedelta(days=1)
            done += 1
            continue

        try:
            label = "partial" if count > 0 else "missing"
            print(f"[{done+1}/{total}] {ds} ({label}, {count} metrics)...", flush=True)
            sync_day(current)
            done += 1
            print(f"  OK", flush=True)
        except Exception as e:
            err_msg = str(e)[:120]
            errors.append((ds, err_msg))
            done += 1
            print(f"  FAILED: {err_msg}", flush=True)

            # Back off on rate limit or timeout
            if "429" in err_msg or "rate" in err_msg.lower():
                print("  Rate limited — waiting 60s...", flush=True)
                time.sleep(60)
            elif "timeout" in err_msg.lower() or "Timeout" in err_msg:
                print("  Timeout — waiting 10s...", flush=True)
                time.sleep(10)
            else:
                time.sleep(1)

        current += timedelta(days=1)

    print(f"\nDone. Synced {done - skipped} days, skipped {skipped} (already complete).")
    if errors:
        print(f"\n{len(errors)} failures:")
        for ds, msg in errors:
            print(f"  {ds}: {msg}")
        print("\nRe-run this script to retry failed dates.")


if __name__ == "__main__":
    end = date.today()
    start = end - timedelta(days=365)
    print(f"Backfilling {start} to {end} ({(end - start).days + 1} days)")
    backfill(start, end)
