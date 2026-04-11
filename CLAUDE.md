# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project

Personal burnout cycle detector ("my-period"). Tracks physiological and behavioral signals over time to detect energy cycle patterns and predict approaching burnout. Single-user app, not multi-tenant.

## Commands

```bash
# Install dependencies
uv sync

# Run the FastAPI server (handles OAuth callbacks)
uv run uvicorn my_period.server:app --port 8000

# Sync Fitbit data (requires completed OAuth flow first)
uv run python -c "from datetime import date; from my_period.connectors.fitbit import sync_range; sync_range(date(2026, 3, 1), date(2026, 4, 10))"
```

## Architecture

**Data flow:** Connectors → SQLite (daily_metrics table) → Scoring engine (TBD) → Streamlit dashboard (TBD)

- `my_period/config.py` — Environment variables and Fitbit API endpoints
- `my_period/db.py` — SQLite schema via SQLAlchemy Core (not ORM). Two tables: `daily_metrics` (date/source/metric/value with unique constraint) and `tokens` (OAuth token storage)
- `my_period/server.py` — FastAPI app handling Fitbit OAuth2 flow (`/auth/login`, `/auth/callback`)
- `my_period/connectors/fitbit.py` — Pulls sleep stages, resting HR, HRV (RMSSD), steps, active minutes. Handles token refresh automatically. All data upserted as rows in `daily_metrics`

**Data model:** `daily_metrics` uses an EAV-style schema: each row is (date, source, metric_name, value). This allows adding new metrics/sources without schema changes. The unique constraint is on (date, source, metric).

## Docs

- `docs/concept.md` — Project concept, problem statement, detection approaches, and planned scoring logic

## Environment

Requires `.envrc` with: `FITBIT_OAUTH_CLIENT_ID`, `FITBIT_OAUTH_CLIENT_SECRET`, `FITBIT_OAUTH_REDIRECT_URL`. Uses ngrok for OAuth redirect during development.

SQLite database lives at `data/my_period.db` — auto-created on first server startup.
