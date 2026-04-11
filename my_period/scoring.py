"""Burnout proximity scoring engine — v2 (evidence-based).

Computes a composite burnout score from Fitbit metrics using personal
baselines and rolling windows. Calibrated against peer-reviewed thresholds.

Detects both sharp crashes (episode 1 pattern) and slow grinds (episode 2 pattern).

References:
  - Prather 2015: <5h sleep → 4.50x cold risk, 5-6h → 4.24x (n=164, viral challenge)
  - Cohen 2009: efficiency <92% → 5.50x cold risk (n=153, viral challenge)
  - Bjorvatn 2023: sleep debt >2h → 2.32x cold risk (n=1023, cross-sectional)
  - Mishra 2020: RHR anomaly detection → 1-9 day lead (n=5262, COVID; +2 bpm threshold
    is our operationalization, not an explicit paper finding)
  - Plews 2013: ln(RMSSD) CV flattening → overreaching (elite athletes, n<20;
    15-20% RMSSD drop threshold extrapolated to general population)
  - Respiratory rate: +2 breaths/min heuristic from wearable clinical practice,
    supported by Massaroni 2019 review (RR = most sensitive vital sign for deterioration)
  - Smarr 2020: skin temp z-score deviation → 1-3 day lead (n>3300, COVID;
    our °C thresholds are extrapolated from their z-score approach)
"""

import pandas as pd
import numpy as np
from sqlalchemy import select

from my_period.db import engine, daily_metrics

PERSONAL_SLEEP_NEED = 450  # 7.5 hours in minutes — adjustable per user
BASELINE_MIN_DAYS = 7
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


def _expanding_baseline(series: pd.Series) -> pd.Series:
    """Expanding median shifted by 1 day to avoid lookahead."""
    return series.expanding(min_periods=BASELINE_MIN_DAYS).median().shift(1).bfill()


def compute_scores(df: pd.DataFrame) -> pd.DataFrame:
    """Compute burnout sub-scores and composite score.

    All sub-scores are 0-100, higher = worse.
    """
    scores = pd.DataFrame(index=df.index)

    # ── HRV score (extrapolated from Plews 2013 athlete data; ≥15% drop = warning) ──
    if "hrv_rmssd" in df.columns:
        hrv = df["hrv_rmssd"]
        hrv_rolling = hrv.rolling(ROLLING_DAYS, min_periods=1).mean()
        hrv_baseline = _expanding_baseline(hrv)
        hrv_dev = ((hrv_baseline - hrv_rolling) / hrv_baseline).clip(0, 1)
        # 15% drop = 50, 30% drop = 100
        scores["hrv_score"] = (hrv_dev / 0.30 * 100).clip(0, 100)
    else:
        scores["hrv_score"] = np.nan

    # ── HRV CV score (Plews 2013: flattened CV = overreaching) ──
    if "hrv_rmssd" in df.columns:
        hrv = df["hrv_rmssd"]
        hrv_cv = hrv.rolling(7, min_periods=3).std() / hrv.rolling(7, min_periods=3).mean()
        cv_baseline = _expanding_baseline(hrv_cv)
        # Inverted: low CV relative to baseline = bad (flattening)
        cv_dev = ((cv_baseline - hrv_cv) / cv_baseline).clip(0, 1)
        # 30% CV reduction = 50, 60% = 100
        scores["hrv_cv_score"] = (cv_dev / 0.60 * 100).clip(0, 100)
    else:
        scores["hrv_cv_score"] = np.nan

    # ── Resting HR score (Mishra 2020: +2 bpm sustained = meaningful) ──
    if "resting_hr" in df.columns:
        hr = df["resting_hr"]
        hr_rolling = hr.rolling(ROLLING_DAYS, min_periods=1).mean()
        hr_baseline = _expanding_baseline(hr)
        # Absolute bpm above baseline
        hr_above = (hr_rolling - hr_baseline).clip(0)
        # +2 bpm = 50, +5 bpm = 100
        scores["hr_score"] = (hr_above / 5.0 * 100).clip(0, 100)
    else:
        scores["hr_score"] = np.nan

    # ── Sleep debt score (Bjorvatn 2023: cumulative need − actual) ──
    if "sleep_duration_min" in df.columns:
        daily_debt = (PERSONAL_SLEEP_NEED - df["sleep_duration_min"]).clip(0)
        # Rolling 7-day cumulative debt in hours
        debt_hours = daily_debt.rolling(7, min_periods=1).sum() / 60
        # 2h debt = 40, 5h debt = 100 (Bjorvatn: >2h = 2-4x risk)
        scores["sleep_debt_score"] = (debt_hours / 5.0 * 100).clip(0, 100)
    else:
        scores["sleep_debt_score"] = np.nan

    # ── Sleep efficiency score (Cohen 2009: <92% = 5.5x risk) ──
    if "sleep_efficiency" in df.columns:
        eff = df["sleep_efficiency"]
        eff_rolling = eff.rolling(ROLLING_DAYS, min_periods=1).mean()
        # Absolute threshold: distance below 92%
        below_92 = (92.0 - eff_rolling).clip(0)
        # 92% = 0, 85% = 50, 78% = 100
        scores["sleep_quality_score"] = (below_92 / 14.0 * 100).clip(0, 100)
    else:
        scores["sleep_quality_score"] = np.nan

    # ── Deep sleep trend score ──
    if "sleep_deep_min" in df.columns and "sleep_duration_min" in df.columns:
        deep_pct = df["sleep_deep_min"] / df["sleep_duration_min"] * 100
        deep_pct_rolling = deep_pct.rolling(ROLLING_DAYS, min_periods=1).mean()
        deep_baseline = _expanding_baseline(deep_pct)
        deep_dev = ((deep_baseline - deep_pct_rolling) / deep_baseline).clip(0, 1)
        # 20% relative decline = 50, 40% = 100
        scores["deep_sleep_score"] = (deep_dev / 0.40 * 100).clip(0, 100)
    else:
        scores["deep_sleep_score"] = np.nan

    # ── Activity score (spike-crash + sustained low) ──
    if "steps" in df.columns:
        steps = df["steps"]
        steps_rolling = steps.rolling(ROLLING_DAYS, min_periods=1).mean()
        steps_baseline = _expanding_baseline(steps)
        # Deviation below baseline
        steps_dev = ((steps_baseline - steps_rolling) / steps_baseline).clip(0, 1)
        # 40% drop = 50, 80% drop = 100
        activity_low = (steps_dev / 0.80 * 100).clip(0, 100)

        # Spike-crash: acute (7d) to chronic (28d) ratio
        acute = steps.rolling(7, min_periods=3).mean()
        chronic = steps.rolling(28, min_periods=7).mean()
        ratio = (acute / chronic).fillna(1.0)
        # Flag when ratio was >1.5 recently then dropped below 0.7
        was_spike = ratio.rolling(14, min_periods=1).max() > 1.5
        is_crash = ratio < 0.7
        spike_crash = (was_spike & is_crash).astype(float) * 60

        scores["activity_score"] = activity_low.combine(spike_crash, max).clip(0, 100)
    else:
        scores["activity_score"] = np.nan

    # ── Respiratory rate score (+2 breaths/min wearable heuristic; Massaroni 2019) ──
    if "breathing_rate" in df.columns:
        br = df["breathing_rate"]
        br_rolling = br.rolling(ROLLING_DAYS, min_periods=1).mean()
        br_baseline = _expanding_baseline(br)
        br_above = (br_rolling - br_baseline).clip(0)
        # +1 breath/min = 50, +2 = 100
        scores["resp_rate_score"] = (br_above / 2.0 * 100).clip(0, 100)
    else:
        scores["resp_rate_score"] = np.nan

    # ── Skin temperature score (Smarr 2020: z-score deviation; °C thresholds extrapolated) ──
    if "skin_temp_deviation" in df.columns:
        temp = df["skin_temp_deviation"]
        temp_rolling = temp.rolling(ROLLING_DAYS, min_periods=1).mean()
        temp_baseline = _expanding_baseline(temp)
        temp_above = (temp_rolling - temp_baseline).clip(0)
        # +0.3°C above personal baseline = 50, +0.6°C = 100
        scores["temp_score"] = (temp_above / 0.6 * 100).clip(0, 100)
    else:
        scores["temp_score"] = np.nan

    # ── Autonomic divergence bonus ──
    # When RHR rises AND HRV drops simultaneously, boost the signal
    if "hrv_score" in scores.columns and "hr_score" in scores.columns:
        hrv_s = scores["hrv_score"].fillna(0)
        hr_s = scores["hr_score"].fillna(0)
        # Both must be clearly elevated (>40) for bonus to kick in
        both_elevated = (hrv_s > 40) & (hr_s > 40)
        # Bonus = geometric mean of the two, capped at 20
        divergence_bonus = np.where(
            both_elevated,
            np.sqrt(hrv_s * hr_s).clip(0, 20),
            0
        )
        scores["divergence_bonus"] = divergence_bonus
    else:
        scores["divergence_bonus"] = 0

    # ── Composite burnout score ──
    # Weights tuned via backtest against 5 illness episodes:
    # sleep_debt raised to 0.25 (maxed before every episode, most reliable signal)
    # hrv lowered to 0.15 (strong but sometimes late to respond)
    weights = {
        "hrv_score": 0.15,
        "hrv_cv_score": 0.05,
        "hr_score": 0.10,
        "sleep_debt_score": 0.25,
        "sleep_quality_score": 0.10,
        "deep_sleep_score": 0.05,
        "activity_score": 0.10,
        "resp_rate_score": 0.10,
        "temp_score": 0.10,
    }
    score_cols = [c for c in weights if c in scores.columns]
    w = pd.Series({c: weights[c] for c in score_cols})

    sub = scores[score_cols]
    valid = sub.notna().sum(axis=1) >= 2
    weighted_sum = sub.fillna(0).mul(w).sum(axis=1)
    weight_sum = sub.notna().mul(w).sum(axis=1)
    base_score = np.where(valid, weighted_sum / weight_sum, np.nan)

    # Add divergence bonus
    composite = pd.Series(base_score, index=df.index) + scores["divergence_bonus"]

    # Multi-signal count: track how many sub-scores are simultaneously elevated
    elevated_count = (sub[score_cols] > 40).sum(axis=1)
    scores["elevated_count"] = elevated_count

    # Multi-signal boost: when 4+ sub-scores are >40, add a small boost
    # (backtest: URI #1 and #3 had 4-5 elevated signals but composite was 41-44)
    multi_boost = np.where(elevated_count >= 4, (elevated_count - 3) * 5, 0)
    composite = composite + multi_boost

    scores["burnout_score"] = composite.clip(0, 100)

    return scores


def compute_long_term(df: pd.DataFrame) -> pd.DataFrame:
    """Compute long-term health trend metrics.

    Returns a DataFrame indexed by date with columns:
      - hrv_30d_avg: 30-day rolling RMSSD mean
      - hrv_90d_slope: slope of hrv_30d_avg over 90 days (ms per day)
      - sleep_regularity_index: 30-day rolling SRI (0-100)
      - recovery_completeness: HRV as % of all-time best 30d average
    """
    lt = pd.DataFrame(index=df.index)

    if "hrv_rmssd" in df.columns:
        hrv = df["hrv_rmssd"]
        lt["hrv_30d_avg"] = hrv.rolling(30, min_periods=7).mean()

        # 90-day slope: linear regression of 30d avg over 90-day windows
        def rolling_slope(values, index, window=90):
            slopes = pd.Series(np.nan, index=index)
            for i in range(window, len(values)):
                chunk = values[i - window: i]
                valid = ~np.isnan(chunk)
                if valid.sum() < 14:
                    continue
                x = np.arange(len(chunk))[valid]
                y = chunk[valid]
                slope = np.polyfit(x, y, 1)[0]
                slopes.iloc[i] = slope
            return slopes

        lt["hrv_90d_slope"] = rolling_slope(lt["hrv_30d_avg"].values, lt.index)

        # Recovery completeness: current 30d avg as % of best-ever 30d avg
        expanding_max = lt["hrv_30d_avg"].expanding().max()
        lt["recovery_pct"] = (lt["hrv_30d_avg"] / expanding_max * 100).clip(0, 100)

    # Sleep Consistency (duration variability proxy)
    # Note: this is NOT the formal Sleep Regularity Index (Windred 2024) which
    # measures epoch-by-epoch concordance of sleep/wake state across days.
    # Our proxy uses duration variability as a simpler approximation.
    if "sleep_duration_min" in df.columns:
        dur = df["sleep_duration_min"]
        dur_mean = dur.rolling(30, min_periods=7).mean()
        dur_std = dur.rolling(30, min_periods=7).std()
        cv = dur_std / dur_mean
        # Convert to 0-100 scale where 100 = perfectly consistent
        # CV of 0 = 100, CV of 0.4 = 0
        lt["sleep_consistency"] = ((1 - cv / 0.4) * 100).clip(0, 100)

    return lt


def check_maintenance_trigger(scores: pd.DataFrame, df: pd.DataFrame) -> list[str]:
    """Check if maintenance window should be triggered.

    Returns list of active trigger reasons. Trigger when 2+ are true.
    Thresholds tuned via backtest (lowered from original to catch URI #1 and #3).
    """
    triggers = []
    recent = 2  # Must be sustained for 2+ days

    if "hrv_score" in scores.columns:
        hrv_recent = scores["hrv_score"].dropna().tail(recent)
        if len(hrv_recent) >= recent and (hrv_recent >= 40).all():
            triggers.append("HRV declining for 2+ days")

    if "hr_score" in scores.columns:
        hr_recent = scores["hr_score"].dropna().tail(recent)
        if len(hr_recent) >= recent and (hr_recent >= 40).all():
            triggers.append("Resting HR elevated for 2+ days")

    if "sleep_debt_score" in scores.columns:
        debt = scores["sleep_debt_score"].dropna().iloc[-1] if scores["sleep_debt_score"].notna().any() else 0
        if debt >= 40:
            triggers.append("Sleep debt >2h (rolling 7-day)")

    if "sleep_quality_score" in scores.columns:
        eff_recent = scores["sleep_quality_score"].dropna().tail(recent)
        if len(eff_recent) >= recent and (eff_recent >= 40).all():
            triggers.append("Sleep efficiency declining for 2+ nights")

    if "resp_rate_score" in scores.columns:
        resp = scores["resp_rate_score"].dropna().tail(recent)
        if len(resp) >= recent and (resp >= 40).all():
            triggers.append("Respiratory rate elevated for 2+ days")

    # Multi-signal rule: 3+ sub-scores >40 is a trigger on its own
    if "elevated_count" in scores.columns:
        ec = scores["elevated_count"].dropna().tail(1)
        if not ec.empty and ec.iloc[-1] >= 3:
            triggers.append(f"{int(ec.iloc[-1])} sub-scores simultaneously elevated")

    return triggers


def get_status(score: float) -> tuple[str, str]:
    """Return (label, color) for a burnout score.

    Thresholds calibrated via backtest against 5 illness episodes:
    - ≥40: catches 4/4 URIs (Watch zone, ~46% FP rate)
    - ≥50: catches 3/4 URIs (Alert zone, ~28% FP rate)
    """
    if score < 25:
        return "Green", "#4CAF50"
    elif score < 40:
        return "Watch", "#FFC107"
    elif score < 55:
        return "Elevated", "#FF9800"
    elif score < 75:
        return "High", "#F44336"
    else:
        return "Critical", "#B71C1C"
