"""Burnout proximity scoring engine.

Computes a composite burnout score from Fitbit metrics using personal
baselines and rolling windows. Designed to detect both sharp crashes
(episode 1 pattern) and slow grinds (episode 2 pattern).
"""

import pandas as pd
import numpy as np
from sqlalchemy import select

from my_period.db import engine, daily_metrics

BASELINE_DAYS = 30
ROLLING_DAYS = 3


def load_metrics() -> pd.DataFrame:
    """Load all Fitbit metrics as a date-indexed wide DataFrame."""
    with engine.connect() as conn:
        rows = conn.execute(
            select(daily_metrics.c.date, daily_metrics.c.metric, daily_metrics.c.value)
            .where(daily_metrics.c.source == "fitbit")
            .order_by(daily_metrics.c.date)
        ).fetchall()
    df = pd.DataFrame(rows, columns=["date", "metric", "value"])
    df["date"] = pd.to_datetime(df["date"])
    return df.pivot_table(index="date", columns="metric", values="value").sort_index()


def compute_scores(df: pd.DataFrame) -> pd.DataFrame:
    """Compute burnout sub-scores and composite score.

    Returns a DataFrame indexed by date with columns:
      - hrv_score: 0-100, higher = worse (HRV dropping)
      - hr_score: 0-100, higher = worse (resting HR rising)
      - sleep_debt_score: 0-100, higher = worse (short sleep accumulating)
      - sleep_quality_score: 0-100, higher = worse (efficiency dropping)
      - activity_score: 0-100, higher = worse (sedentary pattern)
      - burnout_score: 0-100 weighted composite
    """
    scores = pd.DataFrame(index=df.index)

    # --- HRV score (strongest signal) ---
    # Compare 3-day rolling avg to 30-day baseline median
    if "hrv_rmssd" in df.columns:
        hrv = df["hrv_rmssd"]
        hrv_rolling = hrv.rolling(ROLLING_DAYS, min_periods=1).mean()
        hrv_baseline = hrv.expanding(min_periods=7).median()
        # Shift baseline by 1 to avoid lookahead
        hrv_baseline = hrv_baseline.shift(1).bfill()
        # % deviation below baseline, clamped to [0, 1]
        hrv_dev = ((hrv_baseline - hrv_rolling) / hrv_baseline).clip(0, 1)
        # Scale: 15% drop = 50 score, 40% drop = 100
        scores["hrv_score"] = (hrv_dev / 0.40 * 100).clip(0, 100)
    else:
        scores["hrv_score"] = np.nan

    # --- Resting HR score ---
    # Rising HR = stress accumulation
    if "resting_hr" in df.columns:
        hr = df["resting_hr"]
        hr_rolling = hr.rolling(ROLLING_DAYS, min_periods=1).mean()
        hr_baseline = hr.expanding(min_periods=7).median()
        hr_baseline = hr_baseline.shift(1).bfill()
        # % deviation above baseline
        hr_dev = ((hr_rolling - hr_baseline) / hr_baseline).clip(0, 1)
        # Scale: 3% rise = 50 score, 8% rise = 100
        scores["hr_score"] = (hr_dev / 0.08 * 100).clip(0, 100)
    else:
        scores["hr_score"] = np.nan

    # --- Sleep debt score ---
    # Count nights under 6h (360 min) in rolling 7-day window
    if "sleep_duration_min" in df.columns:
        short = (df["sleep_duration_min"] < 360).astype(float)
        short_count = short.rolling(7, min_periods=1).sum()
        # 2 short nights = 40, 3 = 60, 4+ = 80-100
        scores["sleep_debt_score"] = (short_count / 5 * 100).clip(0, 100)
    else:
        scores["sleep_debt_score"] = np.nan

    # --- Sleep quality score ---
    # Efficiency dropping below personal baseline
    if "sleep_efficiency" in df.columns:
        eff = df["sleep_efficiency"]
        eff_rolling = eff.rolling(ROLLING_DAYS, min_periods=1).mean()
        eff_baseline = eff.expanding(min_periods=7).median()
        eff_baseline = eff_baseline.shift(1).bfill()
        eff_dev = ((eff_baseline - eff_rolling) / eff_baseline).clip(0, 1)
        # Scale: 5% drop = 50, 15% drop = 100
        scores["sleep_quality_score"] = (eff_dev / 0.15 * 100).clip(0, 100)
    else:
        scores["sleep_quality_score"] = np.nan

    # --- Activity score ---
    # Sustained low activity = energy depletion
    if "steps" in df.columns:
        steps = df["steps"]
        steps_rolling = steps.rolling(ROLLING_DAYS, min_periods=1).mean()
        steps_baseline = steps.expanding(min_periods=7).median()
        steps_baseline = steps_baseline.shift(1).bfill()
        steps_dev = ((steps_baseline - steps_rolling) / steps_baseline).clip(0, 1)
        # Scale: 40% drop = 50, 80% drop = 100
        scores["activity_score"] = (steps_dev / 0.80 * 100).clip(0, 100)
    else:
        scores["activity_score"] = np.nan

    # --- Composite burnout score ---
    # Weighted average: HRV heaviest, then sleep debt, then HR, then quality + activity
    weights = {
        "hrv_score": 0.30,
        "hr_score": 0.15,
        "sleep_debt_score": 0.25,
        "sleep_quality_score": 0.15,
        "activity_score": 0.15,
    }
    score_cols = [c for c in weights if c in scores.columns]
    w = pd.Series({c: weights[c] for c in score_cols})

    sub = scores[score_cols]
    # Only compute where we have at least 2 sub-scores
    valid = sub.notna().sum(axis=1) >= 2
    weighted_sum = sub.fillna(0).mul(w).sum(axis=1)
    weight_sum = sub.notna().mul(w).sum(axis=1)
    scores["burnout_score"] = np.where(valid, weighted_sum / weight_sum, np.nan)

    return scores


def get_status(score: float) -> tuple[str, str]:
    """Return (label, color) for a burnout score."""
    if score < 25:
        return "Green", "#4CAF50"
    elif score < 50:
        return "Elevated", "#FF9800"
    elif score < 75:
        return "High", "#F44336"
    else:
        return "Critical", "#B71C1C"
