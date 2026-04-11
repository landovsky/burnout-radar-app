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

| Signal | Threshold | Effect | Key study | Notes |
|---|---|---|---|---|
| Sleep <5h/night | Hard danger | 4.50x cold risk (CI 1.08–18.69) | Prather 2015 (n=164, viral challenge) | 5–6h = 4.24x; ref group >7h |
| Sleep efficiency <92% | Independent risk | 5.50x cold risk (CI 2.08–14.48) | Cohen 2009 (n=153, viral challenge) | Ref group ≥98%; diary-based |
| Sleep debt >2h | Cumulative | 2.32x cold, 3.88x pneumonia | Bjorvatn 2023 (n=1,023) | Cross-sectional, self-reported |
| Resting HR anomaly | Sustained deviation | 1–9 day lead time | Mishra 2020 (n=5262, COVID) | +2 bpm threshold is our extrapolation |
| HRV (RMSSD) drop | ≥15–20% below baseline | 2–4 day lead (extrapolated) | Plews 2013 (elite athletes, n<20) | Used ln(RMSSD); general pop threshold extrapolated |
| Autonomic divergence | RHR↑ + RMSSD↓ simultaneous | Improved AUC for detection | Quer 2021 DETECT (n=30k, COVID) | "Strongest combined signal" is our synthesis |
| Respiratory rate | +2 breaths/min above baseline | 1–3 day lead time | Massaroni 2019 review | +2 threshold is wearable-industry heuristic |
| Skin temperature | Deviation above baseline | 1–3 day lead time | Smarr 2020 (n>3300, COVID) | Paper used z-scores; °C thresholds extrapolated |
| HRV CV flattening | Low day-to-day variation | Weeks (overreaching) | Plews 2013 (elite athletes) | Validated for non-functional overreaching |

### Long-term health implications

- Burnout predicts all-cause mortality, HR 1.35 for <45 age group, 10-year prospective study (Ahola 2010)
- Burnout predicts type 2 diabetes, CHD, hospitalization (Salvagioni 2017, meta-analysis of 61 prospective studies)
- Each unrecovered cycle increases allostatic load — cumulative stress burden (McEwen 1998, Grossi 2015)
- Early intervention facilitates burnout recovery (Perski 2017, qualitative; no formal RCT quantification)
- Sleep regularity is a stronger mortality predictor than sleep duration (Windred 2024, n=60k, UK Biobank)

### Recommended new metrics (from research)

| Metric | Why | Available from Fitbit |
|---|---|---|
| Sleep Consistency (SRI proxy) | Regularity stronger mortality predictor than duration | Yes (duration variability proxy; formal SRI needs epoch data) |
| HRV coefficient of variation | Flattened CV = overreaching even when average looks OK | Yes (derived from RMSSD) |
| Deep sleep % trend | Declines before total duration drops | Yes |
| Respiratory rate | Independent 1–3 day illness lead signal | Yes (API added) |
| Skin temperature deviation | Sub-clinical fever detection | Yes (API added) |
| SpO2 | Respiratory illness detection | Yes (API added) |
| HRV 90-day trend slope | Long-term autonomic health trajectory | Yes (derived) |

### TODO
- [x] Verify key study thresholds against PubMed (exact sample sizes, CIs) — see docs/research/research-verification.md
- [x] Backtest scoring engine against known illness episodes (4/4 URIs detected, tuned weights + multi-signal boost)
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

### Scoring engine v2 (implemented)

Evidence-based composite burnout score (0–100) with 9 sub-scores, autonomic divergence bonus, and maintenance window trigger. Uses expanding personal baselines and 3-day rolling windows.

| Sub-score | Weight | Threshold | Source |
|---|---|---|---|
| HRV (RMSSD deviation) | 0.20 | 15% drop = 50, 30% = 100 | Plews 2013 |
| HRV CV (flattening) | 0.05 | 30% CV reduction = 50, 60% = 100 | Plews 2013 |
| Resting HR | 0.10 | +2 bpm = 50, +5 bpm = 100 | Mishra 2020 |
| Sleep debt (cumulative) | 0.20 | 2h debt = 40, 5h = 100 (rolling 7d) | Bjorvatn 2023 |
| Sleep efficiency | 0.10 | <92% = danger (absolute threshold) | Cohen 2009 |
| Deep sleep % trend | 0.05 | 20% relative decline = 50, 40% = 100 | — |
| Activity (+ spike-crash) | 0.10 | 40% step drop = 50; acute:chronic >1.5 then <0.7 | — |
| Respiratory rate | 0.10 | +1 breath/min = 50, +2 = 100 | Nitzan 2020 |
| Skin temperature | 0.10 | +0.3°C = 50, +0.6°C = 100 | Smarr 2020 |
| **Autonomic divergence** | bonus | Both HRV + HR scores >40 → +√(HRV×HR), cap 20 | Quer 2021 |

### Dashboard v2 (implemented)

Streamlit dashboard with: maintenance window trigger alert, composite burnout score hero, sub-score breakdown with 8 KPI cards, HRV+HR chart, sleep charts (duration + efficiency + stages), respiratory rate + skin temp chart, activity chart, illness episode overlays (5 episodes). Long-term section: 30-day HRV average, 90-day HRV slope, recovery completeness %, Sleep Regularity Index.

### Maintenance window protocol

A pre-planned 2–3 day controlled rest period triggered when **2+ of these are true simultaneously**:

- HRV ≥15% below baseline for 2+ days
- Sleep debt >2h (rolling 7-day)
- Resting HR +2 bpm above baseline for 2+ days
- Sleep efficiency <92% for 2+ nights
- Respiratory rate +2 breaths/min above baseline

Framed as scheduled downtime, not failure.

### TODO
- [x] Recalibrate scoring engine with evidence-based thresholds
- [x] Add breathing rate, skin temp, SpO2 to scoring engine
- [x] Add HRV CV (coefficient of variation) sub-score
- [x] Add cumulative sleep debt calculation (need − actual)
- [x] Add autonomic divergence bonus weighting
- [x] Add deep sleep % trend tracking
- [x] Implement Sleep Regularity Index
- [x] Add long-term dashboard layer (90-day HRV slope, SRI, cycle tracking)
- [x] Add recovery completeness metric (HRV return-to-baseline after episodes)
- [x] Implement maintenance window trigger logic
- [x] Add spike-crash activity detection (acute:chronic workload ratio)
- [ ] Add maintenance window notification (Telegram or desktop push)
- [ ] Build git commit connector (late-night coding proxy)
- [ ] Backtest scoring engine against all known illness episodes
- [ ] Automated daily Fitbit sync (cron job)
