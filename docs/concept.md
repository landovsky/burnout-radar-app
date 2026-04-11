# Burnout Radar — Concept

Personal burnout cycle detector that tracks physiological signals to predict approaching burnout before it crashes into illness.

## Phase 1: The Problem

### What happens

The user operates in natural energy cycles lasting 2–8 weeks:

- High-energy phases involve late-night coding, overextension, accumulated sleep debt
- Energy and self-awareness degrade gradually, then sharply
- The cycle ends in upper respiratory infection (sore throat, runny nose) which forces rest
- Rest resets the cycle; the pattern repeats

**The goal is not to eliminate the pattern** — it's an accepted mode of operation. The goal is to **detect approaching burnout 3–5 days early** and trigger a graceful 2–3 day "maintenance window" instead of crashing into illness.

### Key insight

Self-awareness degrades exactly when it's needed most. The solution must be a system that notices for you and provides a pre-built off-ramp that feels like a strategic choice, not a failure.

### Known illness episodes (ground truth)

- **2026-03-12 to 2026-03-15** — Sharp crash. HRV dropped 50→22 (-43%), resting HR climbed 63→71, sleep collapsed to 3.8h
- **2026-04-04 to 2026-04-06** — Slow grind. HRV depressed for ~10 days, chronic short sleep, near-zero activity

Both patterns ended in sore throat + runny nose. Both showed detectable Fitbit signal changes 3–5 days before symptoms.

### TODO
- [ ] Collect more illness episode dates from user's history (backfilling 12 months of data)
- [ ] Git commit connector — commit timestamps as late-night coding proxy

---

## Phase 2: Research

Peer-reviewed literature confirms that wearable-derived signals predict URI onset and that recurring burnout carries real long-term health costs. Full research docs in `docs/research/`.

### Acute illness prediction (days before)

| Signal | Threshold | Effect | Key study |
|---|---|---|---|
| Sleep <6h/night | Hard danger | 4.5x cold risk | Prather 2015 (n=164, viral challenge) |
| Sleep efficiency <92% | Independent risk | 5.5x cold risk | Cohen 2009 (n=153, viral challenge) |
| Sleep debt >2h | Cumulative | 2–4x infection risk | Bjorvatn 2023 (n=1,023) |
| Resting HR +2–4 bpm | Sustained 2+ days | 1–9 day lead time | Mishra 2020 (Nature Biomed Eng) |
| HRV (RMSSD) ≥15–20% below baseline | Sustained | 2–4 day lead time | Plews 2013, Togo 2009 |
| Autonomic divergence (RHR↑ + RMSSD↓) | Simultaneous | Strongest combined signal | Quer 2021 (n=30k Fitbit) |
| Respiratory rate +2 breaths/min | Above baseline | 1–3 day lead time | Nitzan 2020, Massaroni 2019 |
| Skin temperature deviation | Above baseline | 1–3 day lead time | Smarr 2020 |
| HRV CV flattening | Low day-to-day variation | Weeks (overreaching) | Plews 2013 |

### Long-term health implications

- Burnout predicts cardiovascular disease dose-dependently over 10 years (Ahola 2017)
- Burnout predicts type 2 diabetes, CHD, mortality <45 (Salvagioni 2017, 61 studies)
- Each unrecovered cycle increases allostatic load — cumulative stress burden (McEwen 1998, Grossi 2015)
- Early intervention shortens burnout recovery by 20–40% (Perski 2017)
- Sleep regularity is a stronger mortality predictor than sleep duration (Windred 2024, n=60k)

### Recommended new metrics (from research)

| Metric | Why | Available from Fitbit |
|---|---|---|
| Sleep Regularity Index (SRI) | Stronger mortality predictor than duration | Yes (computable from sleep times) |
| HRV coefficient of variation | Flattened CV = overreaching even when average looks OK | Yes (derived from RMSSD) |
| Deep sleep % trend | Declines before total duration drops | Yes |
| Respiratory rate | Independent 1–3 day illness lead signal | Yes (API added) |
| Skin temperature deviation | Sub-clinical fever detection | Yes (API added) |
| SpO2 | Respiratory illness detection | Yes (API added) |
| HRV 90-day trend slope | Long-term autonomic health trajectory | Yes (derived) |

### TODO
- [ ] Verify key study thresholds against PubMed (exact sample sizes, CIs)
- [ ] Backtest scoring engine against known illness episodes once 12-month data is available
- [ ] Establish personal sleep need baseline (likely ~7.5–8h based on current data)

---

## Phase 3: Solution

### Architecture

```
Fitbit API (OAuth2 + auto token refresh)
    │
    ▼
Connectors (sleep, HR, HRV, activity, breathing rate, skin temp, SpO2)
    │
    ▼
SQLite (daily_metrics: date × source × metric → value)
    │
    ▼
Scoring Engine (personal baselines, rolling deviations, composite burnout score)
    │
    ▼
Streamlit Dashboard (acute score + long-term trends) + Notifications (TBD)
```

### Data sources

**Fitbit (implemented)**
- Sleep: duration, efficiency, stages (deep/light/REM/wake minutes)
- Heart: resting heart rate
- HRV: daily RMSSD
- Activity: steps, active minutes, sedentary minutes
- Breathing rate (new — requires `respiratory_rate` scope)
- Skin temperature deviation (new — requires `temperature` scope)
- SpO2 average and minimum (new — requires `oxygen_saturation` scope)

**Git commits (planned)**
- Commit count per day
- Latest commit hour (proxy for late-night coding)

### Scoring engine (implemented, needs recalibration)

Current: v1 with arbitrary thresholds — 5 sub-scores (HRV, HR, sleep debt, sleep quality, activity) weighted into a composite 0–100 burnout score.

Planned recalibration based on research:

| Sub-score | Current | Evidence-based target |
|---|---|---|
| HRV | % deviation, linear scale | ≥15% drop = warning, ≥20% = danger. Add CV (flattening) detection |
| Resting HR | 3% rise = 50, 8% = 100 | +2 bpm sustained 2+ days = meaningful (tighten threshold) |
| Sleep debt | Count nights <6h | Cumulative debt (need − actual), rolling 7 days. Flag efficiency <92% independently |
| Sleep quality | Efficiency vs baseline | Add deep sleep % trend as early warning |
| Activity | Steps vs baseline | Keep + add spike-crash detection (acute:chronic ratio >1.5) |
| **New: Respiratory rate** | — | +2 breaths/min above baseline |
| **New: Skin temperature** | — | Deviation above personal baseline |
| **New: Autonomic divergence** | — | RHR↑ + RMSSD↓ simultaneously = bonus weight |

### Dashboard (implemented, needs expansion)

Current: burnout score trend, sub-score breakdown, KPI cards, HRV/HR chart, sleep charts, activity chart, illness episode overlays.

Planned additions:
- Long-term trend layer (90-day HRV slope, SRI, cycle frequency)
- Recovery completeness tracking (does HRV return to baseline after each episode?)
- Maintenance window trigger alert

### Maintenance window protocol

A pre-planned 2–3 day controlled rest period triggered when **2+ of these are true simultaneously**:

- HRV ≥15% below baseline for 2+ days
- Sleep debt >2h (rolling 7-day)
- Resting HR +2 bpm above baseline for 2+ days
- Sleep efficiency <92% for 2+ nights
- Respiratory rate +2 breaths/min above baseline

Framed as scheduled downtime, not failure.

### TODO
- [ ] Recalibrate scoring engine with evidence-based thresholds
- [ ] Add breathing rate, skin temp, SpO2 to scoring engine
- [ ] Add HRV CV (coefficient of variation) sub-score
- [ ] Add cumulative sleep debt calculation (need − actual)
- [ ] Add autonomic divergence bonus weighting
- [ ] Add deep sleep % trend tracking
- [ ] Implement Sleep Regularity Index
- [ ] Add long-term dashboard layer (90-day HRV slope, SRI, cycle tracking)
- [ ] Add recovery completeness metric (HRV return-to-baseline after episodes)
- [ ] Implement maintenance window trigger + notification (Telegram or desktop)
- [ ] Build git commit connector
- [ ] Backtest scoring engine against all known illness episodes
- [ ] Add spike-crash activity detection (acute:chronic workload ratio)
