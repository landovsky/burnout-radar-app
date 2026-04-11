# Burnout Cycle Detector — Concept

## The Problem

The user operates in natural health/energy cycles lasting 2-8 weeks. Within each cycle:

- Variable sleep quality and duration
- Fluctuating depression and energy levels (correlated with sleep but offset)
- High-energy phases involve late-night coding, energy overextension
- Eventually leads to getting sick, which forces rest and resets the cycle

**The goal is not to change this pattern** — it's an accepted mode of operation. The goal is to **detect approaching burnout early** and trigger a graceful reset instead of crashing into illness.

## Key Insight

Self-awareness degrades exactly when it's needed most. The solution must be **systems that notice for you** and **a pre-built off-ramp** that feels like a strategic choice, not a failure.

## Detection Approaches Considered

1. **Passive data from existing behavior** — git commit timestamps as a sleep/energy proxy, screen time, message reply latency
2. **Canary rituals** — single binary checks that degrade predictably (flexibility, appetite for going outside, etc.)
3. **Physiological signals** — HRV (drops with nervous system overload), resting HR (creeps up with stress), sleep stage ratios (deep/REM degrade before subjective tiredness)
4. **Environmental forcing functions** — physical tokens, scheduled circuit-breaker events, enlisting another person

## Graceful Reset Protocol

A "maintenance window" — a pre-planned 2-3 day controlled rest period triggered by a threshold rule (e.g., "3 nights of <6h sleep in past 7 days"). Framed as scheduled downtime, not failure.

## Architecture

```
Connectors (Fitbit, Git, ...)
    │
    ▼
SQLite (daily_metrics: date × source × metric → value)
    │
    ▼
Scoring Engine (rolling averages, baseline deviation, composite burnout score)
    │
    ▼
Streamlit Dashboard + Notifications
```

## Data Sources

### Fitbit (implemented)
- Sleep: duration, efficiency, stages (deep/light/REM/wake minutes)
- Heart: resting heart rate
- HRV: daily RMSSD — likely the single best physiological burnout predictor
- Activity: steps, active minutes, sedentary minutes

### Git commits (planned)
- Commit count per day
- Latest commit hour (proxy for late-night coding)
- Coding velocity patterns

## Scoring (planned)

To be informed by actual data patterns. Initial approach:
- 7-day rolling averages for HRV, sleep efficiency, resting HR
- Deviation from personal baseline (not population norms)
- Composite "burnout proximity" score
- Threshold-based alerts
