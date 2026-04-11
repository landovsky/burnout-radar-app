"""Resilient Fitbit backfill using batch range endpoints.

Uses 30-day date-range API calls instead of per-day calls.
~84 total API calls for 365 days instead of ~2,555.
"""

from datetime import date, timedelta

from my_period.connectors.fitbit import sync_range_batch


if __name__ == "__main__":
    end = date.today()
    start = end - timedelta(days=365)
    print(f"Backfilling {start} to {end} ({(end - start).days + 1} days)")
    print(f"Using batch range endpoints (~7 API calls per 30-day chunk)")
    sync_range_batch(start, end)
    print("\nDone.")
