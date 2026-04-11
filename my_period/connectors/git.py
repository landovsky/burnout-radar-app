"""Git commit connector — extracts daily coding patterns from local git repos.

Metrics produced:
  - git_commits: number of commits that day (across all repos)
  - git_latest_hour: hour (0-23) of the latest commit (proxy for late-night coding)
"""

import subprocess
from datetime import date, timedelta
from pathlib import Path

from sqlalchemy import select

from my_period.db import engine, daily_metrics

# Repos to scan — auto-discovered from ~/git/ if empty
REPOS: list[str] = []
GIT_SCAN_DIR = Path.home() / "git"

SOURCE = "git"


def _upsert_metric(conn, d: date, metric: str, value: float):
    existing = conn.execute(
        select(daily_metrics).where(
            daily_metrics.c.date == d,
            daily_metrics.c.source == SOURCE,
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
                date=d, source=SOURCE, metric=metric, value=value
            )
        )


def _git_log_day(repo_path: str, d: date) -> list[dict]:
    """Get commits for a specific day from a git repo.

    Uses two separate git commands to avoid output interleaving issues.
    """
    after = (d - timedelta(days=1)).isoformat()
    before = (d + timedelta(days=1)).isoformat()

    try:
        # Get commit hashes and times
        result = subprocess.run(
            [
                "git", "log", "--all",
                f"--after={after}", f"--before={before}",
                "--format=%aI",
            ],
            cwd=repo_path,
            capture_output=True, text=True, timeout=10,
        )
        if result.returncode != 0:
            return []
    except (subprocess.TimeoutExpired, FileNotFoundError):
        return []

    lines = [l.strip() for l in result.stdout.strip().split("\n") if l.strip()]
    if not lines:
        return []

    commits = []
    for iso_date in lines:
        try:
            hour = int(iso_date[11:13])
        except (ValueError, IndexError):
            hour = 0
        commits.append({"hour": hour})

    return commits


def sync_day(d: date, repos: list[str] | None = None):
    """Sync git commit metrics for a single day across all configured repos."""
    repo_list = repos or REPOS
    if not repo_list and GIT_SCAN_DIR.is_dir():
        repo_list = [
            str(p) for p in GIT_SCAN_DIR.iterdir()
            if p.is_dir() and (p / ".git").is_dir()
        ]
    if not repo_list:
        return

    all_commits = []
    for repo in repo_list:
        if not Path(repo).is_dir():
            continue
        all_commits.extend(_git_log_day(repo, d))

    if not all_commits:
        return

    commit_count = len(all_commits)
    latest_hour = max(c["hour"] for c in all_commits)

    with engine.begin() as conn:
        _upsert_metric(conn, d, "git_commits", float(commit_count))
        _upsert_metric(conn, d, "git_latest_hour", float(latest_hour))


def sync_range(start: date, end: date, repos: list[str] | None = None):
    """Sync git metrics for a date range."""
    current = start
    while current <= end:
        sync_day(current, repos)
        current += timedelta(days=1)
