"""Streamlit dashboard for burnout cycle detection."""

import pandas as pd
import numpy as np
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import streamlit as st

from my_period.scoring import (
    load_metrics, compute_scores, compute_long_term,
    check_maintenance_trigger, get_status,
)

st.set_page_config(page_title="Burnout Radar", page_icon="🔋", layout="wide")
st.title("🔋 Burnout Radar")

ILLNESS_EPISODES = [
    ("2025-09-12", "2025-09-16"),  # URI: runny nose, sore throat
    ("2025-10-19", "2025-10-25"),  # URI: severe sore throat ~1 week
    ("2025-10-28", "2025-10-30"),  # Depression peak (non-URI crash)
    ("2026-03-12", "2026-03-15"),  # URI: sore throat, runny nose
    ("2026-04-04", "2026-04-06"),  # URI: sore throat, runny nose
]


@st.cache_data(ttl=300)
def load_all():
    df = load_metrics()
    scores = compute_scores(df)
    long_term = compute_long_term(df)
    return df, scores, long_term


df, scores, long_term = load_all()

if df.empty:
    st.warning("No data yet. Run a Fitbit sync first.")
    st.stop()

ROLLING_WINDOW = st.sidebar.slider("Rolling average window (days)", 3, 14, 7)
st.sidebar.markdown("---")
st.sidebar.markdown(f"**Data range:** {df.index.min().date()} → {df.index.max().date()}")
st.sidebar.markdown(f"**Days with data:** {len(df)}")


def rolling(series: pd.Series) -> pd.Series:
    return series.rolling(ROLLING_WINDOW, min_periods=2).mean()


def add_illness_bands(fig):
    for start, end in ILLNESS_EPISODES:
        fig.add_vrect(x0=start, x1=end, fillcolor="#F44336", opacity=0.1,
                      line_width=0, annotation_text="sick", annotation_position="top left",
                      annotation_font_size=10, annotation_font_color="#F44336")


# ════════════════════════════════════════════════════════════════
# MAINTENANCE WINDOW ALERT
# ════════════════════════════════════════════════════════════════
triggers = check_maintenance_trigger(scores, df)
if len(triggers) >= 2:
    st.error(f"🚨 **MAINTENANCE WINDOW RECOMMENDED** — {len(triggers)} triggers active:")
    for t in triggers:
        st.markdown(f"  - {t}")
    st.markdown("*Consider taking a 2–3 day rest period to prevent illness.*")
elif len(triggers) == 1:
    st.warning(f"⚠️ **1 burnout signal active:** {triggers[0]}")

# ════════════════════════════════════════════════════════════════
# BURNOUT SCORE (hero)
# ════════════════════════════════════════════════════════════════
st.subheader("Burnout Proximity Score")

latest_score = scores["burnout_score"].dropna().iloc[-1] if scores["burnout_score"].notna().any() else 0
status_label, status_color = get_status(latest_score)

cols = st.columns([1, 3])
with cols[0]:
    st.markdown(
        f"<div style='text-align:center; padding:20px;'>"
        f"<span style='font-size:64px; font-weight:bold; color:{status_color}'>{latest_score:.0f}</span>"
        f"<br><span style='font-size:20px; color:{status_color}'>{status_label}</span>"
        f"</div>",
        unsafe_allow_html=True,
    )

with cols[1]:
    fig = go.Figure()
    bs = scores["burnout_score"].dropna()
    fig.add_trace(go.Scatter(
        x=bs.index, y=bs, mode="lines", name="Burnout Score",
        line=dict(width=3, color="#FF5722"),
        fill="tozeroy", fillcolor="rgba(255,87,34,0.15)",
    ))
    fig.add_hline(y=25, line_dash="dot", line_color="#4CAF50", annotation_text="Green", annotation_position="right")
    fig.add_hline(y=50, line_dash="dot", line_color="#FF9800", annotation_text="Elevated", annotation_position="right")
    fig.add_hline(y=75, line_dash="dot", line_color="#F44336", annotation_text="High", annotation_position="right")
    add_illness_bands(fig)
    fig.update_layout(height=300, yaxis_range=[0, 100], hovermode="x unified",
                      margin=dict(l=20, r=20, t=20, b=20))
    fig.update_yaxes(title_text="Score (0-100)")
    st.plotly_chart(fig, width="stretch")

# ════════════════════════════════════════════════════════════════
# SUB-SCORE BREAKDOWN
# ════════════════════════════════════════════════════════════════
st.subheader("Score Breakdown")
sub_scores = [
    "hrv_score", "hrv_cv_score", "hr_score", "sleep_debt_score",
    "sleep_quality_score", "deep_sleep_score", "activity_score",
    "resp_rate_score", "temp_score",
]
sub_labels = {
    "hrv_score": "HRV", "hrv_cv_score": "HRV Variability", "hr_score": "Resting HR",
    "sleep_debt_score": "Sleep Debt", "sleep_quality_score": "Sleep Efficiency",
    "deep_sleep_score": "Deep Sleep", "activity_score": "Activity",
    "resp_rate_score": "Resp. Rate", "temp_score": "Skin Temp",
}
sub_colors = {
    "hrv_score": "#2196F3", "hrv_cv_score": "#03A9F4", "hr_score": "#F44336",
    "sleep_debt_score": "#7C4DFF", "sleep_quality_score": "#FF9800",
    "deep_sleep_score": "#1A237E", "activity_score": "#4CAF50",
    "resp_rate_score": "#009688", "temp_score": "#E91E63",
}

fig = go.Figure()
for col in sub_scores:
    if col in scores.columns:
        s = scores[col].dropna()
        if not s.empty and s.max() > 0:
            fig.add_trace(go.Scatter(
                x=s.index, y=s, mode="lines", name=sub_labels.get(col, col),
                line=dict(width=2, color=sub_colors.get(col, "#999")),
            ))
add_illness_bands(fig)
fig.update_layout(height=350, yaxis_range=[0, 100], hovermode="x unified")
fig.update_yaxes(title_text="Sub-score (0-100)")
st.plotly_chart(fig, width="stretch")

st.markdown("---")

# ════════════════════════════════════════════════════════════════
# TODAY'S VITALS
# ════════════════════════════════════════════════════════════════
st.subheader("Today's Vitals")
latest = df.iloc[-1]
prev = df.iloc[-2] if len(df) > 1 else latest


def kpi(label, metric, fmt=".0f", invert=False):
    if metric not in df.columns:
        return
    val = latest.get(metric)
    prev_val = prev.get(metric)
    if pd.isna(val):
        return
    delta = None
    if not pd.isna(prev_val) and prev_val != 0:
        delta = val - prev_val
    delta_color = "inverse" if invert else "normal"
    st.metric(label, f"{val:{fmt}}", delta=f"{delta:+{fmt}}" if delta is not None else None, delta_color=delta_color)


kpi_cols = st.columns(8)
with kpi_cols[0]:
    kpi("HRV (RMSSD)", "hrv_rmssd", ".1f")
with kpi_cols[1]:
    kpi("Resting HR", "resting_hr", ".0f", invert=True)
with kpi_cols[2]:
    kpi("Sleep (min)", "sleep_duration_min", ".0f")
with kpi_cols[3]:
    kpi("Efficiency %", "sleep_efficiency", ".0f")
with kpi_cols[4]:
    kpi("Deep Sleep", "sleep_deep_min", ".0f")
with kpi_cols[5]:
    kpi("Steps", "steps", ",.0f")
with kpi_cols[6]:
    kpi("Resp. Rate", "breathing_rate", ".1f", invert=True)
with kpi_cols[7]:
    kpi("Skin Temp", "skin_temp_deviation", "+.1f", invert=True)

st.markdown("---")

# ════════════════════════════════════════════════════════════════
# CHART 1: HRV + Resting HR
# ════════════════════════════════════════════════════════════════
if "hrv_rmssd" in df.columns or "resting_hr" in df.columns:
    fig = make_subplots(specs=[[{"secondary_y": True}]])

    if "hrv_rmssd" in df.columns:
        fig.add_trace(
            go.Scatter(x=df.index, y=df["hrv_rmssd"], mode="markers", name="HRV (RMSSD)",
                       marker=dict(size=6, opacity=0.4, color="#2196F3")),
            secondary_y=False,
        )
        fig.add_trace(
            go.Scatter(x=df.index, y=rolling(df["hrv_rmssd"]), mode="lines", name=f"HRV {ROLLING_WINDOW}d avg",
                       line=dict(width=3, color="#2196F3")),
            secondary_y=False,
        )

    if "resting_hr" in df.columns:
        fig.add_trace(
            go.Scatter(x=df.index, y=df["resting_hr"], mode="markers", name="Resting HR",
                       marker=dict(size=6, opacity=0.4, color="#F44336")),
            secondary_y=True,
        )
        fig.add_trace(
            go.Scatter(x=df.index, y=rolling(df["resting_hr"]), mode="lines", name=f"Resting HR {ROLLING_WINDOW}d avg",
                       line=dict(width=3, color="#F44336")),
            secondary_y=True,
        )

    add_illness_bands(fig)
    fig.update_layout(title="Heart Rate Variability & Resting Heart Rate", height=400, hovermode="x unified")
    fig.update_yaxes(title_text="HRV (ms)", secondary_y=False)
    fig.update_yaxes(title_text="Resting HR (bpm)", secondary_y=True)
    st.plotly_chart(fig, width="stretch")

# ════════════════════════════════════════════════════════════════
# CHART 2: Sleep duration + efficiency
# ════════════════════════════════════════════════════════════════
if "sleep_duration_min" in df.columns:
    fig = make_subplots(specs=[[{"secondary_y": True}]])

    fig.add_trace(
        go.Bar(x=df.index, y=df["sleep_duration_min"] / 60, name="Sleep (hours)",
               marker_color="#7C4DFF", opacity=0.5),
        secondary_y=False,
    )
    fig.add_trace(
        go.Scatter(x=df.index, y=rolling(df["sleep_duration_min"]) / 60, mode="lines",
                   name=f"Sleep {ROLLING_WINDOW}d avg", line=dict(width=3, color="#7C4DFF")),
        secondary_y=False,
    )
    # 6h danger line
    fig.add_hline(y=6, line_dash="dash", line_color="#F44336", annotation_text="6h danger",
                  annotation_position="right", secondary_y=False)

    if "sleep_efficiency" in df.columns:
        fig.add_trace(
            go.Scatter(x=df.index, y=df["sleep_efficiency"], mode="lines+markers",
                       name="Efficiency %", line=dict(width=2, color="#FF9800"),
                       marker=dict(size=5)),
            secondary_y=True,
        )
        # 92% threshold from Cohen 2009
        fig.add_hline(y=92, line_dash="dash", line_color="#FF9800", annotation_text="92% threshold",
                      annotation_position="right", secondary_y=True)

    add_illness_bands(fig)
    fig.update_layout(title="Sleep Duration & Efficiency", height=400, hovermode="x unified")
    fig.update_yaxes(title_text="Hours", secondary_y=False)
    fig.update_yaxes(title_text="Efficiency %", range=[50, 100], secondary_y=True)
    st.plotly_chart(fig, width="stretch")

# ════════════════════════════════════════════════════════════════
# CHART 3: Sleep stages stacked
# ════════════════════════════════════════════════════════════════
stage_cols = ["sleep_deep_min", "sleep_light_min", "sleep_rem_min", "sleep_wake_min"]
available_stages = [c for c in stage_cols if c in df.columns]
if available_stages:
    fig = go.Figure()
    colors = {"sleep_deep_min": "#1A237E", "sleep_light_min": "#64B5F6",
              "sleep_rem_min": "#AB47BC", "sleep_wake_min": "#FFCA28"}
    labels = {"sleep_deep_min": "Deep", "sleep_light_min": "Light",
              "sleep_rem_min": "REM", "sleep_wake_min": "Wake"}
    for col in available_stages:
        fig.add_trace(go.Bar(x=df.index, y=df[col], name=labels[col],
                             marker_color=colors[col]))
    add_illness_bands(fig)
    fig.update_layout(barmode="stack", title="Sleep Stages", height=350, hovermode="x unified")
    fig.update_yaxes(title_text="Minutes")
    st.plotly_chart(fig, width="stretch")

# ════════════════════════════════════════════════════════════════
# CHART 4: Respiratory rate + Skin temperature
# ════════════════════════════════════════════════════════════════
has_resp = "breathing_rate" in df.columns and df["breathing_rate"].notna().sum() > 3
has_temp = "skin_temp_deviation" in df.columns and df["skin_temp_deviation"].notna().sum() > 3

if has_resp or has_temp:
    fig = make_subplots(specs=[[{"secondary_y": True}]])

    if has_resp:
        fig.add_trace(
            go.Scatter(x=df.index, y=df["breathing_rate"], mode="lines+markers",
                       name="Breathing Rate", line=dict(width=2, color="#009688"),
                       marker=dict(size=4)),
            secondary_y=False,
        )
        fig.add_trace(
            go.Scatter(x=df.index, y=rolling(df["breathing_rate"]), mode="lines",
                       name=f"Resp {ROLLING_WINDOW}d avg", line=dict(width=3, color="#009688")),
            secondary_y=False,
        )

    if has_temp:
        fig.add_trace(
            go.Scatter(x=df.index, y=df["skin_temp_deviation"], mode="lines+markers",
                       name="Skin Temp (Δ°C)", line=dict(width=2, color="#E91E63"),
                       marker=dict(size=4)),
            secondary_y=True,
        )

    add_illness_bands(fig)
    fig.update_layout(title="Respiratory Rate & Skin Temperature", height=350, hovermode="x unified")
    if has_resp:
        fig.update_yaxes(title_text="Breaths/min", secondary_y=False)
    if has_temp:
        fig.update_yaxes(title_text="Temp deviation (°C)", secondary_y=True)
    st.plotly_chart(fig, width="stretch")

# ════════════════════════════════════════════════════════════════
# CHART 5: Activity
# ════════════════════════════════════════════════════════════════
if "steps" in df.columns:
    fig = make_subplots(specs=[[{"secondary_y": True}]])

    fig.add_trace(
        go.Bar(x=df.index, y=df["steps"], name="Steps", marker_color="#4CAF50", opacity=0.5),
        secondary_y=False,
    )
    fig.add_trace(
        go.Scatter(x=df.index, y=rolling(df["steps"]), mode="lines",
                   name=f"Steps {ROLLING_WINDOW}d avg", line=dict(width=3, color="#4CAF50")),
        secondary_y=False,
    )

    if "active_minutes" in df.columns:
        fig.add_trace(
            go.Scatter(x=df.index, y=df["active_minutes"], mode="lines+markers",
                       name="Active min", line=dict(width=2, color="#FF5722"),
                       marker=dict(size=5)),
            secondary_y=True,
        )

    add_illness_bands(fig)
    fig.update_layout(title="Activity", height=400, hovermode="x unified")
    fig.update_yaxes(title_text="Steps", secondary_y=False)
    fig.update_yaxes(title_text="Active minutes", secondary_y=True)
    st.plotly_chart(fig, width="stretch")

# ════════════════════════════════════════════════════════════════
# LONG-TERM TRENDS
# ════════════════════════════════════════════════════════════════
st.markdown("---")
st.subheader("📈 Long-Term Health Trends")

lt_cols = st.columns(4)
with lt_cols[0]:
    if "hrv_30d_avg" in long_term.columns:
        val = long_term["hrv_30d_avg"].dropna()
        if not val.empty:
            st.metric("HRV 30d avg", f"{val.iloc[-1]:.1f} ms")

with lt_cols[1]:
    if "hrv_90d_slope" in long_term.columns:
        slope = long_term["hrv_90d_slope"].dropna()
        if not slope.empty:
            s = slope.iloc[-1]
            direction = "↑" if s > 0 else "↓"
            st.metric("HRV 90d trend", f"{direction} {abs(s):.3f} ms/day")

with lt_cols[2]:
    if "recovery_pct" in long_term.columns:
        rec = long_term["recovery_pct"].dropna()
        if not rec.empty:
            st.metric("Recovery %", f"{rec.iloc[-1]:.0f}%")

with lt_cols[3]:
    if "sleep_regularity" in long_term.columns:
        sri = long_term["sleep_regularity"].dropna()
        if not sri.empty:
            st.metric("Sleep Regularity", f"{sri.iloc[-1]:.0f}/100")

# Long-term HRV trend chart
if "hrv_30d_avg" in long_term.columns:
    fig = go.Figure()
    hrv30 = long_term["hrv_30d_avg"].dropna()
    if not hrv30.empty:
        fig.add_trace(go.Scatter(
            x=hrv30.index, y=hrv30, mode="lines", name="HRV 30d avg",
            line=dict(width=3, color="#2196F3"),
        ))
        add_illness_bands(fig)
        fig.update_layout(title="HRV 30-Day Average (autonomic health trajectory)",
                          height=300, hovermode="x unified")
        fig.update_yaxes(title_text="RMSSD (ms)")
        st.plotly_chart(fig, width="stretch")

# Sleep regularity chart
if "sleep_regularity" in long_term.columns:
    sri = long_term["sleep_regularity"].dropna()
    if not sri.empty and len(sri) > 7:
        fig = go.Figure()
        fig.add_trace(go.Scatter(
            x=sri.index, y=sri, mode="lines", name="Sleep Regularity",
            line=dict(width=3, color="#7C4DFF"),
            fill="tozeroy", fillcolor="rgba(124,77,255,0.1)",
        ))
        fig.add_hline(y=65, line_dash="dash", line_color="#F44336",
                      annotation_text="Risk threshold (Windred 2024)", annotation_position="right")
        add_illness_bands(fig)
        fig.update_layout(title="Sleep Regularity Index (consistency of sleep patterns)",
                          height=300, yaxis_range=[0, 100], hovermode="x unified")
        fig.update_yaxes(title_text="SRI (0-100)")
        st.plotly_chart(fig, width="stretch")
