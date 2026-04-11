# Heart Rate Variability and Illness Prediction

How HRV (specifically RMSSD) and resting heart rate serve as early warning signals for acute illness, and what the underlying immune mechanism is.

## Why HRV Matters: The Vagal-Immune Connection

The vagus nerve doesn't just regulate heart rate — it modulates the immune system via the **cholinergic anti-inflammatory pathway**. Higher vagal tone (higher HRV) = better regulated immune response. Lower vagal tone = more inflammation, less immune control.

This isn't a loose correlation. It's a direct neural pathway: vagal efferents release acetylcholine in the spleen and other immune organs, dampening pro-inflammatory cytokine production (TNF-α, IL-1β, IL-6).

When HRV drops, this brake on inflammation weakens.

### Williams et al. (2019) — Meta-analysis confirming the link

51 studies. Robust inverse association between vagally-mediated HRV (RMSSD, HF-HRV) and inflammatory biomarkers. Effect sizes were small-to-medium (d ≈ 0.2–0.4) but highly consistent.

RMSSD is superior to SDNN for immune-relevant monitoring because it isolates parasympathetic activity specifically.

> Williams DP, Koenig J, Carnevali L, et al. "Heart rate variability and inflammation: A meta-analysis of human studies." *Neuroscience & Biobehavioral Reviews*, 2019; 99:206–216.

### Jarczok et al. (2019) — HRV and inflammatory markers

Lower RMSSD is associated with elevated CRP and IL-6 (correlations r = -0.15 to -0.25). Modest but consistent. Chronically low HRV indicates a sustained inflammatory state and reduced immune resilience.

> Jarczok MN, Koenig J, Thayer JF, et al. *Psychoneuroendocrinology*, 2019.

### Thayer et al. (2010) — The neurovisceral integration model

Meta-analytic review linking vagal tone to prefrontal cortex function, emotional regulation, and cardiovascular health. Low resting vagal tone is associated with greater inflammatory markers, poorer glucose regulation, and increased cardiovascular risk.

> Thayer JF, et al. "A meta-analysis of heart rate variability and neuroimaging studies." *Neuroscience & Biobehavioral Reviews*, 2010; 36(2):747–756.

## Pre-Illness Detection from Wearables

### Mishra et al. (2020) — Pre-symptomatic illness detection

32 COVID-positive individuals from ~5,300 smartwatch wearers (Nature Biomedical Engineering).

- **81%** of infected individuals showed detectable alterations in resting HR, steps, or sleep
- **22 of 25** symptomatic cases detectable before or at symptom onset
- **4 cases detected 9+ days** before symptoms
- A simple alert based on **resting HR elevation above personal baseline** detected 63% of cases pre-symptomatically
- Sustained resting HR elevation of roughly **+2–4 bpm** above 7-day rolling baseline was the signal

> Mishra T, Wang M, Metwally AA, et al. "Pre-symptomatic detection of COVID-19 from smartwatch data." *Nature Biomedical Engineering*, 2020; 4:1208–1220.
> [Nature](https://www.nature.com/articles/s41551-020-00640-6)

### Quer et al. (2021) — Fitbit-specific, large scale

~30,000 Fitbit users. Resting HR changes were the single strongest wearable signal. A combined model (RHR + sleep + activity) achieved AUC ~0.80 for detecting illness periods. RHR elevations preceded self-reported symptoms by **1–3 days**.

> Quer G, Radin JM, Gadaleta M, et al. "Wearable sensor data and self-reported symptoms for COVID-19 detection." *Nature Medicine*, 2021.

### Smarr et al. (2020) — Oura ring data

Oura ring users during COVID-19. Skin temperature and HRV changes detected **1–3 days pre-symptom**. HRV (RMSSD) showed a notable decline preceding illness onset, followed by a further drop during active illness.

> Smarr BL, Aschbacher K, Fisher SM, et al. *Scientific Reports*, 2020.

### Togo & Takahashi (2009) — HRV and URI specifically

Small cohort monitored through natural URI episodes. HRV (HF power, closely related to RMSSD) decreased significantly in the **48–72 hours preceding URI symptom onset**, with the nadir at or shortly after symptom onset.

> Togo F, Takahashi M. *Methods of Information in Medicine*, 2009.

### Hall et al. (2018) — HRV predicts vulnerability

~150 healthy adults quarantined and inoculated with rhinovirus. Participants with **lower pre-challenge vagal tone** (lower HRV) were more susceptible to developing clinical illness after exposure. Lower RMSSD predicted higher symptom severity.

This means your HRV level determines how likely you are to get sick *if exposed*. A low-HRV trough is a vulnerability window.

> Hall M, Vasko R, Buysse D, et al. *Brain, Behavior, and Immunity*, 2018.

## The Temperature Connection

For every 1°C rise in body temperature, resting heart rate rises approximately 8–9 bpm (Karjalainen & Viitasalo, 1986). Even sub-clinical immune activation — before conscious fever — produces a detectable HR elevation of 2–5 bpm. This is why resting HR is such a reliable early signal: it detects the immune response before you feel it.

## Respiratory Rate as Complementary Signal

### Nitzan et al. (2020) / Massaroni et al. (2019)

Wearable-derived respiratory rate during sleep is a sensitive early marker of infection and autonomic dysfunction. A baseline drift upward of **>2 breaths/min** above personal baseline can precede symptomatic illness by 1–3 days.

Fitbit provides estimated respiratory rate during sleep — this is a high-value metric to add.

> Nitzan M, et al. *Sensors*, 2020.
> Massaroni C, et al. *Biosensors*, 2019.

## Summary: Detection Thresholds and Lead Times

| Signal | Threshold | Lead Time | Evidence Strength |
|---|---|---|---|
| Resting HR elevation | +2–4 bpm above 7-day baseline, sustained 2+ days | 1–9 days | High (multiple large studies) |
| RMSSD decline | ≥15–20% below personal baseline | 2–4 days | Moderate (consistent direction) |
| RMSSD at personal low | Sustained bottom quartile of personal range | Vulnerability window | Moderate |
| Respiratory rate rise | +2 breaths/min above baseline | 1–3 days | Moderate |
| Multi-signal convergence | RHR up + HRV down + sleep disrupted | 1–3 days | High (AUC ~0.80) |

**Key design principle:** Personal baselines, not population norms. A 7–14 day rolling average is the standard reference. Multi-day sustained deviations are signal; single-day spikes are noise.

**The most important insight:** RHR rising *while* RMSSD drops is called "autonomic divergence" (sympathetic activation + parasympathetic withdrawal). This pattern is the strongest pre-illness signal available from wearables.
