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


LEGEND_HORIZONTAL = dict(
    orientation="h", yanchor="bottom", y=1.02, xanchor="left", x=0,
)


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
    fig.add_hline(y=40, line_dash="dot", line_color="#FFC107", annotation_text="Watch", annotation_position="right")
    fig.add_hline(y=55, line_dash="dot", line_color="#FF9800", annotation_text="Elevated", annotation_position="right")
    fig.add_hline(y=75, line_dash="dot", line_color="#F44336", annotation_text="High", annotation_position="right")
    add_illness_bands(fig)
    fig.update_layout(height=300, yaxis_range=[0, 100], hovermode="x unified",
                      margin=dict(l=20, r=20, t=30, b=20), legend=LEGEND_HORIZONTAL)
    fig.update_yaxes(title_text="Score (0-100)")
    st.plotly_chart(fig, width="stretch")

with st.expander("What is this?"):
    st.markdown("""
Composite score (0–100) estimating how close you are to a burnout crash, based on 9 physiological
sub-scores weighted by research evidence. Higher = more danger.

- **0–25 Green:** Normal operating range. No action needed.
- **25–40 Watch:** Early signs of stress accumulation. Stay aware.
- **40–55 Elevated:** Multiple signals active. Consider lightening your load.
- **55–75 High:** Strong burnout pattern. Maintenance window recommended.
- **75–100 Critical:** Illness likely within days without intervention.

Thresholds calibrated via backtest against 5 known illness episodes: detects 4/4 URIs at the Watch threshold, 3/4 at Elevated.

Red shaded bands mark known illness episodes. The score typically climbs 3–5 days before symptoms appear.
""")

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
fig.update_layout(height=350, yaxis_range=[0, 100], hovermode="x unified", legend=LEGEND_HORIZONTAL)
fig.update_yaxes(title_text="Sub-score (0-100)")
st.plotly_chart(fig, width="stretch")

with st.expander("What are these sub-scores?"):
    st.markdown("""
Each sub-score (0–100) measures one dimension of burnout risk. They combine into the composite score above.

| Sub-score | What it measures | Key threshold |
|---|---|---|
| **HRV** | RMSSD drop from your personal baseline | 15% drop = warning, 30% = danger (Plews 2013) |
| **HRV Variability** | Day-to-day HRV variation flattening | Low variation = autonomic fatigue even if average looks OK |
| **Resting HR** | Rise above your personal baseline | +2 bpm sustained = meaningful signal (Mishra 2020) |
| **Sleep Debt** | Cumulative sleep deficit over 7 days | 2h debt = 2–4x infection risk (Bjorvatn 2023) |
| **Sleep Efficiency** | % of time in bed actually asleep | <92% = 5.5x cold risk (Cohen 2009) |
| **Deep Sleep** | Decline in deep sleep percentage | Drops before total duration does — early warning |
| **Activity** | Step count drop + spike-crash patterns | Sudden drop after overexertion flags crash risk |
| **Resp. Rate** | Rise in breathing rate | +2 breaths/min = 1–3 day illness lead (Nitzan 2020) |
| **Skin Temp** | Deviation above baseline | Sub-clinical fever detection (Smarr 2020) |

When both HRV and Resting HR fire simultaneously (**autonomic divergence**), the score gets a bonus — this combined signal is the strongest predictor (Quer 2021, n=30k).
""")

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
    delta_fmt = fmt if fmt.startswith("+") else f"+{fmt}"
    st.metric(label, f"{val:{fmt}}", delta=f"{delta:{delta_fmt}}" if delta is not None else None, delta_color=delta_color)


kpi_items = [
    ("HRV (RMSSD)", "hrv_rmssd", ".1f", False),
    ("Resting HR", "resting_hr", ".0f", True),
    ("Sleep (min)", "sleep_duration_min", ".0f", False),
    ("Efficiency %", "sleep_efficiency", ".0f", False),
    ("Deep Sleep", "sleep_deep_min", ".0f", False),
    ("Steps", "steps", ",.0f", False),
    ("Resp. Rate", "breathing_rate", ".1f", True),
    ("Skin Temp", "skin_temp_deviation", "+.1f", True),
]
# Filter to only KPIs that have data, then lay out in rows of 3
active_kpis = [
    (label, metric, fmt, invert) for label, metric, fmt, invert in kpi_items
    if metric in df.columns and not pd.isna(latest.get(metric))
]
for i in range(0, len(active_kpis), 3):
    row = active_kpis[i:i + 3]
    cols = st.columns(len(row), gap="medium")
    for col, (label, metric, fmt, invert) in zip(cols, row):
        with col:
            kpi(label, metric, fmt, invert=invert)

with st.expander("What are these vitals?"):
    st.markdown("""
Today's readings from your Fitbit, with change from yesterday shown as delta.

- **HRV (RMSSD):** Heart rate variability in milliseconds. Higher = better recovery and stress resilience. Your nervous system's "battery level."
- **Resting HR:** Lowest sustained heart rate. Rising HR often precedes illness by 1–9 days.
- **Sleep (min):** Total sleep duration. Below 360 min (6h) puts you at 4.5x cold risk.
- **Efficiency %:** Time asleep vs time in bed. Below 92% is an independent infection risk factor.
- **Deep Sleep:** Restorative sleep stage. Tends to decline before total sleep does — an early warning.
- **Steps:** Daily activity. Watch for spike-crash patterns (high activity followed by sudden drop).
- **Resp. Rate:** Breathing rate during sleep. Rises 1–3 days before respiratory illness.
- **Skin Temp:** Deviation from your baseline. Positive values suggest sub-clinical inflammation.
""")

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
    fig.update_layout(title="Heart Rate Variability & Resting Heart Rate", height=400, hovermode="x unified", legend=LEGEND_HORIZONTAL)
    fig.update_yaxes(title_text="HRV (ms)", secondary_y=False)
    fig.update_yaxes(title_text="Resting HR (bpm)", secondary_y=True)
    st.plotly_chart(fig, width="stretch")

    with st.expander("What am I looking at?"):
        st.markdown("""
**HRV (blue)** and **Resting HR (red)** are the two strongest wearable-derived illness predictors.

- When HRV drops and HR rises simultaneously (**autonomic divergence**), illness risk peaks. This pattern was validated in 30,000 Fitbit users (Quer 2021).
- HRV reflects vagal nerve tone — the brake pedal of your nervous system. Lower HRV = less capacity to regulate inflammation.
- Resting HR rises as your body fights stress or early infection. A sustained +2 bpm above your baseline is meaningful (Mishra 2020).
- The rolling average smooths daily noise. Watch for sustained multi-day trends, not single-day dips.
""")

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
    fig.update_layout(title="Sleep Duration & Efficiency", height=400, hovermode="x unified", legend=LEGEND_HORIZONTAL)
    fig.update_yaxes(title_text="Hours", secondary_y=False)
    fig.update_yaxes(title_text="Efficiency %", range=[50, 100], secondary_y=True)
    st.plotly_chart(fig, width="stretch")

    with st.expander("What am I looking at?"):
        st.markdown("""
**Sleep duration** (bars) and **sleep efficiency** (orange line) are independent infection risk factors.

- **6h danger line:** Sleeping <6h/night makes you 4.5x more likely to catch a cold after viral exposure (Prather 2015, n=164).
- **92% efficiency threshold:** Below 92% efficiency = 5.5x cold risk, independent of duration (Cohen 2009, n=153). You can sleep 8h and still be at risk if you're tossing and turning.
- **Cumulative sleep debt** matters more than single bad nights. The scoring engine tracks rolling 7-day debt against your personal need (~7.5h).
""")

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
    fig.update_layout(barmode="stack", title="Sleep Stages", height=350, hovermode="x unified", legend=LEGEND_HORIZONTAL)
    fig.update_yaxes(title_text="Minutes")
    st.plotly_chart(fig, width="stretch")

    with st.expander("What am I looking at?"):
        st.markdown("""
Breakdown of time spent in each sleep stage.

- **Deep sleep** (dark blue) is the most restorative stage — critical for immune function, tissue repair, and growth hormone release. A declining deep sleep % often appears before total sleep drops, making it an early warning signal.
- **REM** (purple) supports memory consolidation and emotional regulation. Reduced REM correlates with cognitive burnout.
- **Light sleep** (light blue) is transitional — normal to have the most here.
- **Wake** (yellow) time during the night. Increasing wake time drives efficiency down.
""")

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
    fig.update_layout(title="Respiratory Rate & Skin Temperature", height=350, hovermode="x unified", legend=LEGEND_HORIZONTAL)
    if has_resp:
        fig.update_yaxes(title_text="Breaths/min", secondary_y=False)
    if has_temp:
        fig.update_yaxes(title_text="Temp deviation (°C)", secondary_y=True)
    st.plotly_chart(fig, width="stretch")

    with st.expander("What am I looking at?"):
        st.markdown("""
Both are early inflammation markers that change before you feel sick.

- **Breathing rate** rises 1–3 days before respiratory illness onset (Nitzan 2020). A +2 breaths/min increase above your baseline is a strong signal.
- **Skin temperature deviation** measures how far your nightly skin temp is from your personal norm. Positive deviations indicate sub-clinical fever — your body fighting something before symptoms appear (Smarr 2020).
- These signals complement HRV/HR — when all four diverge simultaneously, illness probability is very high.
""")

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
    fig.update_layout(title="Activity", height=400, hovermode="x unified", legend=LEGEND_HORIZONTAL)
    fig.update_yaxes(title_text="Steps", secondary_y=False)
    fig.update_yaxes(title_text="Active minutes", secondary_y=True)
    st.plotly_chart(fig, width="stretch")

    with st.expander("What am I looking at?"):
        st.markdown("""
Daily step count and active minutes track your physical activity patterns.

- **Spike-crash detection:** The scoring engine watches for a high-activity period (acute:chronic ratio >1.5) followed by a sudden drop (<0.7). This "overreach then collapse" pattern is a classic burnout precursor.
- **Sustained low activity** (steps well below your baseline for several days) often accompanies the prodromal phase of illness — your body is already fighting something.
- Active minutes combine fairly active + very active minutes from Fitbit's classification.
""")

# ════════════════════════════════════════════════════════════════
# LONG-TERM TRENDS
# ════════════════════════════════════════════════════════════════
st.markdown("---")
st.subheader("📈 Long-Term Health Trends")

def target_gauge(label, value, unit, scale_min, minimal, optimal, scale_max, fmt=".0f",
                  higher_is_better=True):
    """Render a horizontal gauge showing current value vs minimal and optimal targets."""
    if value is None or pd.isna(value):
        return

    # Clamp for display
    display_val = max(scale_min, min(scale_max, value))
    pct = (display_val - scale_min) / (scale_max - scale_min) * 100
    pct_min = (minimal - scale_min) / (scale_max - scale_min) * 100
    pct_opt = (optimal - scale_min) / (scale_max - scale_min) * 100

    # Color based on where value sits relative to targets
    if higher_is_better:
        if value >= optimal:
            dot_color = "#4CAF50"
        elif value >= minimal:
            dot_color = "#FF9800"
        else:
            dot_color = "#F44336"
    else:
        if value <= optimal:
            dot_color = "#4CAF50"
        elif value <= minimal:
            dot_color = "#FF9800"
        else:
            dot_color = "#F44336"

    # Distance text
    if higher_is_better:
        if value >= optimal:
            dist_text = "at optimal"
        elif value >= minimal:
            gap = optimal - value
            dist_text = f"{gap:{fmt}} {unit} to optimal"
        else:
            gap = minimal - value
            dist_text = f"{gap:{fmt}} {unit} to minimal"
    else:
        if value <= optimal:
            dist_text = "at optimal"
        elif value <= minimal:
            gap = value - optimal
            dist_text = f"{gap:{fmt}} {unit} to optimal"
        else:
            gap = value - minimal
            dist_text = f"{gap:{fmt}} {unit} to minimal"

    st.markdown(
        f"""
        <div style="margin-bottom: 18px;">
          <div style="display:flex; justify-content:space-between; align-items:baseline; margin-bottom:2px;">
            <span style="font-weight:600; font-size:14px;">{label}</span>
            <span style="font-size:22px; font-weight:700; color:{dot_color}">{value:{fmt}} {unit}</span>
          </div>
          <div style="font-size:11px; text-align:right; color:#888; margin-bottom:4px;">{dist_text}</div>
          <div style="position:relative; height:18px; background:linear-gradient(to right, #F4433644, #FF980044 {pct_min}%, #4CAF5044 {pct_opt}%, #4CAF5044); border-radius:9px; overflow:visible;">
            <!-- Minimal marker -->
            <div style="position:absolute; left:{pct_min}%; top:0; width:2px; height:18px; background:#FF9800;" title="Minimal: {minimal:{fmt}}"></div>
            <!-- Optimal marker -->
            <div style="position:absolute; left:{pct_opt}%; top:0; width:2px; height:18px; background:#4CAF50;" title="Optimal: {optimal:{fmt}}"></div>
            <!-- Current value dot -->
            <div style="position:absolute; left:{pct}%; top:50%; transform:translate(-50%,-50%); width:14px; height:14px; border-radius:50%; background:{dot_color}; border:2px solid white; box-shadow:0 0 3px rgba(0,0,0,0.4);"></div>
          </div>
          <div style="position:relative; height:16px; font-size:10px; color:#aaa; margin-top:1px;">
            <span style="position:absolute; left:0;">{scale_min:{fmt}}</span>
            <span style="position:absolute; left:{pct_min}%; transform:translateX(-50%);">▲ min {minimal:{fmt}}</span>
            <span style="position:absolute; left:{pct_opt}%; transform:translateX(-50%);">▲ opt {optimal:{fmt}}</span>
            <span style="position:absolute; right:0;">{scale_max:{fmt}}</span>
          </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


# Extract current values
_hrv_30d = long_term["hrv_30d_avg"].dropna().iloc[-1] if "hrv_30d_avg" in long_term.columns and long_term["hrv_30d_avg"].notna().any() else None
_hrv_slope = long_term["hrv_90d_slope"].dropna().iloc[-1] if "hrv_90d_slope" in long_term.columns and long_term["hrv_90d_slope"].notna().any() else None
_recovery = long_term["recovery_pct"].dropna().iloc[-1] if "recovery_pct" in long_term.columns and long_term["recovery_pct"].notna().any() else None
_sri = long_term["sleep_consistency"].dropna().iloc[-1] if "sleep_consistency" in long_term.columns and long_term["sleep_consistency"].notna().any() else None

# HRV 30d avg: minimal 30ms (adequate autonomic function), optimal 50ms (strong vagal tone)
target_gauge("HRV 30-day avg", _hrv_30d, "ms",
             scale_min=15, minimal=30, optimal=50, scale_max=70, fmt=".1f")

# HRV 90d slope: minimal 0 (not declining), optimal +0.05 ms/day (improving)
target_gauge("HRV 90-day trend", _hrv_slope, "ms/day",
             scale_min=-0.15, minimal=0.0, optimal=0.05, scale_max=0.15, fmt=".3f")

# Recovery %: minimal 80% (adequate), optimal 95% (near personal best)
target_gauge("Recovery completeness", _recovery, "%",
             scale_min=50, minimal=80, optimal=95, scale_max=100, fmt=".0f")

# Sleep consistency: minimal 65, optimal 80 (proxy for Windred 2024 SRI concept)
target_gauge("Sleep Consistency", _sri, "/100",
             scale_min=30, minimal=65, optimal=80, scale_max=100, fmt=".0f")

with st.expander("What do these gauges mean?"):
    st.markdown("""
Each gauge shows your current value (dot) against two targets: **minimal** (amber line) and **optimal** (green line).

- **HRV 30-day avg:** Your autonomic nervous system's baseline capacity, smoothed over 30 days to filter noise. Minimal 30ms = adequate function; optimal 50ms = strong vagal tone with good stress resilience. Values vary by age — these targets suit an active adult.
- **HRV 90-day trend:** The slope of your 30-day HRV average over 90 days. Positive = your autonomic health is improving. Negative = declining, possibly from accumulated stress cycles. Minimal target is 0 (not getting worse); optimal is +0.05 ms/day (steady improvement).
- **Recovery completeness:** Your current 30-day HRV average as a percentage of your personal best. Tracks whether you fully bounce back after each burnout episode. Persistently below 80% suggests **allostatic load** — cumulative damage from repeated stress cycles without full recovery (McEwen 1998).
- **Sleep Consistency:** How regular your sleep duration is over 30 days, scored 0–100. Inspired by the Sleep Regularity Index (Windred 2024, n=60k) which found regularity is a stronger mortality predictor than duration. Note: the formal SRI measures epoch-by-epoch sleep/wake concordance across days; our metric is a simpler proxy based on duration variability. Below 65 = concerning inconsistency.
""")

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
                          height=300, hovermode="x unified", legend=LEGEND_HORIZONTAL)
        fig.update_yaxes(title_text="RMSSD (ms)")
        st.plotly_chart(fig, width="stretch")

        with st.expander("What am I looking at?"):
            st.markdown("""
Your 30-day rolling HRV average over time — the single best proxy for long-term autonomic health.

- **Upward trends** mean your nervous system is recovering and building resilience.
- **Downward trends** (especially sustained over months) indicate accumulating stress or declining health.
- Dips around illness episodes (red bands) are expected. What matters is whether HRV **returns to or exceeds its previous level** afterward. If each recovery peaks lower than the last, allostatic load is building.
- This is the metric to watch for answering "am I actually getting healthier over time, or slowly burning out?"
""")

# Sleep consistency chart
if "sleep_consistency" in long_term.columns:
    sc = long_term["sleep_consistency"].dropna()
    if not sc.empty and len(sc) > 7:
        fig = go.Figure()
        fig.add_trace(go.Scatter(
            x=sc.index, y=sc, mode="lines", name="Sleep Consistency",
            line=dict(width=3, color="#7C4DFF"),
            fill="tozeroy", fillcolor="rgba(124,77,255,0.1)",
        ))
        fig.add_hline(y=65, line_dash="dash", line_color="#F44336",
                      annotation_text="Concern threshold", annotation_position="right")
        add_illness_bands(fig)
        fig.update_layout(title="Sleep Consistency (regularity of sleep duration)",
                          height=300, yaxis_range=[0, 100], hovermode="x unified", legend=LEGEND_HORIZONTAL)
        fig.update_yaxes(title_text="Score (0-100)")
        st.plotly_chart(fig, width="stretch")

        with st.expander("What am I looking at?"):
            st.markdown("""
How consistent your sleep duration is over 30-day windows. Not the same as the formal Sleep Regularity Index
(which measures epoch-by-epoch sleep/wake concordance), but a simpler proxy based on duration variability.

- **Red dashed line at 65:** Below this, your sleep duration varies significantly night to night — a pattern associated with disrupted circadian rhythms and impaired immune recovery.
- Dips in consistency often precede burnout episodes — late-night coding sessions and erratic schedules are both causes and symptoms of an approaching crash.
- Research context: Windred 2024 (n=60k, UK Biobank) found sleep regularity is a stronger mortality predictor than duration. Their formal SRI uses accelerometer data we don't have, but the principle applies — consistency matters.
- Computed as the inverse of your sleep duration coefficient of variation, scaled 0–100.
""")
