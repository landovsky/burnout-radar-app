"""Sync today's Fitbit data and git commits."""

from datetime import date

from my_period.connectors.fitbit import sync_day
from my_period.connectors.git import sync_day as sync_git_day


if __name__ == "__main__":
    today = date.today()
    print(f"Syncing Fitbit data for {today}...")
    sync_day(today)
    print("Syncing git commits...")
    sync_git_day(today)
    print("Done.")
