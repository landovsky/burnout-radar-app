"""Streamlit dashboard for burnout cycle detection."""

import pandas as pd
import numpy as np
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import streamlit as st

from my_period.scoring import load_metrics, compute_scores, get_status

st.set_page_config(page_title="my-period", page_icon="🔋", layout="wide")
st.title("🔋 Burnout Cycle Dashboard")

# Known illness episodes for overlay
ILLNESS_EPISODES = [
    ("2026-03-12", "2026-03-15"),
    ("2026-04-04", "2026-04-06"),
]


@st.cache_data(ttl=300)
def load_all():
    df = load_metrics()
    scores = compute_scores(df)
    return df, scores


df, scores = load_all()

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
    """Add shaded regions for known illness episodes."""
    for start, end in ILLNESS_EPISODES:
        fig.add_vrect(x0=start, x1=end, fillcolor="#F44336", opacity=0.1,
                      line_width=0, annotation_text="sick", annotation_position="top left",
                      annotation_font_size=10, annotation_font_color="#F44336")


# --- Burnout Score (hero chart) ---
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
    # Threshold lines
    fig.add_hline(y=25, line_dash="dot", line_color="#4CAF50", annotation_text="Green", annotation_position="right")
    fig.add_hline(y=50, line_dash="dot", line_color="#FF9800", annotation_text="Elevated", annotation_position="right")
    fig.add_hline(y=75, line_dash="dot", line_color="#F44336", annotation_text="High", annotation_position="right")
    add_illness_bands(fig)
    fig.update_layout(height=300, yaxis_range=[0, 100], hovermode="x unified",
                      margin=dict(l=20, r=20, t=20, b=20))
    fig.update_yaxes(title_text="Score (0-100)")
    st.plotly_chart(fig, width="stretch")

# --- Sub-score breakdown ---
st.subheader("Score Breakdown")
sub_scores = ["hrv_score", "hr_score", "sleep_debt_score", "sleep_quality_score", "activity_score"]
sub_labels = {"hrv_score": "HRV", "hr_score": "Resting HR", "sleep_debt_score": "Sleep Debt",
              "sleep_quality_score": "Sleep Quality", "activity_score": "Activity"}
sub_colors = {"hrv_score": "#2196F3", "hr_score": "#F44336", "sleep_debt_score": "#7C4DFF",
              "sleep_quality_score": "#FF9800", "activity_score": "#4CAF50"}

fig = go.Figure()
for col in sub_scores:
    if col in scores.columns:
        s = scores[col].dropna()
        if not s.empty:
            fig.add_trace(go.Scatter(
                x=s.index, y=s, mode="lines", name=sub_labels[col],
                line=dict(width=2, color=sub_colors[col]),
            ))
add_illness_bands(fig)
fig.update_layout(height=350, yaxis_range=[0, 100], hovermode="x unified")
fig.update_yaxes(title_text="Sub-score (0-100)")
st.plotly_chart(fig, width="stretch")

st.markdown("---")

# --- KPI cards ---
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


kpi_cols = st.columns(6)
with kpi_cols[0]:
    kpi("HRV (RMSSD)", "hrv_rmssd", ".1f")
with kpi_cols[1]:
    kpi("Resting HR", "resting_hr", ".0f", invert=True)
with kpi_cols[2]:
    kpi("Sleep", "sleep_duration_min", ".0f")
with kpi_cols[3]:
    kpi("Sleep Efficiency", "sleep_efficiency", ".0f")
with kpi_cols[4]:
    kpi("Steps", "steps", ",.0f")
with kpi_cols[5]:
    kpi("Active Min", "active_minutes", ".0f")

st.markdown("---")

# --- Chart 1: HRV + Resting HR ---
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

# --- Chart 2: Sleep duration + efficiency ---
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

    if "sleep_efficiency" in df.columns:
        fig.add_trace(
            go.Scatter(x=df.index, y=df["sleep_efficiency"], mode="lines+markers",
                       name="Efficiency %", line=dict(width=2, color="#FF9800"),
                       marker=dict(size=5)),
            secondary_y=True,
        )

    add_illness_bands(fig)
    fig.update_layout(title="Sleep Duration & Efficiency", height=400, hovermode="x unified")
    fig.update_yaxes(title_text="Hours", secondary_y=False)
    fig.update_yaxes(title_text="Efficiency %", range=[50, 100], secondary_y=True)
    st.plotly_chart(fig, width="stretch")

# --- Chart 3: Sleep stages stacked ---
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

# --- Chart 4: Activity ---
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
