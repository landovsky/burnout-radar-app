# Sleep and Immune Function

How sleep duration, efficiency, architecture, and regularity affect susceptibility to upper respiratory infections and long-term health.

## The Core Finding

Sleep is the single most evidence-backed modifiable factor in infection risk. The viral challenge studies — where researchers deliberately expose people to rhinovirus and see who gets sick — provide unusually clean causal evidence.

## Sleep Duration and Infection Risk

### Prather et al. (2015) — The gold standard

164 healthy adults had their sleep objectively measured via wrist actigraphy for 7 nights, then were quarantined and given rhinovirus nasal drops.

| Sleep duration | Odds ratio for developing a cold |
|---|---|
| <5 hours/night | **4.50x** (CI: 1.08–18.69) |
| 5–6 hours/night | **4.24x** (CI: 1.08–16.71) |
| 6–7 hours/night | 1.66x (not significant) |
| >7 hours/night | 1.0 (baseline) |

The critical threshold is **6 hours**. Below it, cold risk roughly quadruples. Notably, sleep fragmentation alone showed no association — it's the total duration that matters.

> Prather AA, Janicki-Deverts D, Hall MH, Cohen S. "Behaviorally assessed sleep and susceptibility to the common cold." *Sleep*, 2015; 38(9):1353–1359.
> [PubMed](https://pubmed.ncbi.nlm.nih.gov/26118561/) · [PMC](https://pmc.ncbi.nlm.nih.gov/articles/PMC4531403/)

### Cohen et al. (2009) — Sleep efficiency matters independently

153 healthy adults, 14-day sleep diaries, then rhinovirus challenge.

- <7 hours sleep: **OR 2.94** (CI: 1.18–7.30) vs ≥8 hours
- Sleep efficiency <92%: **OR 5.50** (CI: 2.08–14.48) vs ≥98%

Sleep efficiency was actually the stronger predictor — even people sleeping "enough" hours but with poor efficiency (lots of waking) had dramatically elevated risk.

> Cohen S, Doyle WJ, Alper CM, Janicki-Deverts D, Turner RB. "Sleep habits and susceptibility to the common cold." *Archives of Internal Medicine*, 2009; 169(1):62–67.
> [PubMed](https://pubmed.ncbi.nlm.nih.gov/19139325/)

### Prather & Leung (2016) — Population-scale confirmation

22,726 adults from NHANES. Self-reported ≤5 hours/night was associated with OR 1.28 for head/chest cold and OR 1.82 for infections generally. Smaller effect sizes than viral challenge studies (expected for observational data), but massive sample confirms the direction.

> Prather AA, Leung CW. "Association of insufficient sleep with respiratory infection among adults in the United States." *JAMA Internal Medicine*, 2016; 176(6):850–852.
> [PMC](https://pmc.ncbi.nlm.nih.gov/articles/PMC4899278/)

### Robinson et al. (2021) — Meta-analysis

Systematic review of 9 studies (66,229 participants). Pooled OR for short sleep vs normal: **1.30** (CI: 1.19–1.42). This is a conservative floor — it includes large observational studies that dilute the effect.

> Robinson CH, et al. "The relationship between duration and quality of sleep and upper respiratory tract infections: a systematic review." *Family Practice*, 2021; 38(6):802–810.
> [PMC](https://pmc.ncbi.nlm.nih.gov/articles/PMC8656143/)

## Sleep Debt Accumulation

### Bjorvatn et al. (2023) — Sleep debt predicts specific infections

1,023 general practice patients. Sleep debt defined as the gap between self-reported sleep need and actual duration.

Odds ratios for >2 hours of sleep debt (vs no debt):

| Infection type | OR |
|---|---|
| Common cold | 1.67 |
| **Throat infection** | **2.58** |
| Ear infection | 2.84 |
| Pneumonia/bronchitis | **3.97** |
| Influenza-like illness | 2.66 |
| GI infection | 2.80 |

Dose-response for flu-like illness: 22.5% (no debt) → 31.9% (moderate) → 46.2% (>2h debt).

This is directly relevant to burnout-triggered sore throats — throat infections showed one of the highest odds ratios.

> Bjorvatn B, et al. "Self-reported short and long sleep duration, sleep debt and insomnia are associated with several types of infections." *Sleep Medicine: X*, 2023.
> [PMC](https://pmc.ncbi.nlm.nih.gov/articles/PMC10200965/)

### Besedovsky, Lange & Born (2012) — How modest restriction compounds

Even reducing sleep from 8h to 6h for just 8 days elevated pro-inflammatory cytokines and weakened adaptive immunity. The immune damage is cumulative — it doesn't plateau like subjective sleepiness does.

Van Dongen et al. (2003) showed this in cognitive performance: subjects restricted to 6h/night had deficits that grew linearly over 14 days with no plateau, yet they were largely unaware of their impairment.

> Besedovsky L, Lange T, Born J. "Sleep and immune function." *Pflügers Archiv*, 2012; 463(1):121–137.
> [PMC](https://pmc.ncbi.nlm.nih.gov/articles/PMC3256323/)

> Van Dongen HPA, et al. "The cumulative cost of additional wakefulness." *Sleep*, 2003; 26(2):117–126.

## Sleep Architecture: Deep Sleep and REM

### Irwin (2015) — Why deep sleep specifically matters

Deep slow-wave sleep (SWS) drives growth hormone and prolactin release while suppressing cortisol. This creates the hormonal environment for adaptive immune memory formation. In a study of hepatitis A vaccination, the amount of slow-wave activity on the night after vaccination predicted the number of antigen-specific T-helper cells measured **one year later**.

Late-night REM sleep correlates with a 70% increase in IL-6 and soluble IL-6 receptor, suggesting REM regulates inflammatory signaling.

Sleep loss shifts the Th1/Th2 immune balance toward Th2 responses (reduced interferon-gamma, increased IL-10), which weakens anti-viral defense specifically.

> Irwin MR. "Why sleep is important for health: a psychoneuroimmunology perspective." *Annual Review of Psychology*, 2015; 66:143–172.
> [PMC](https://pmc.ncbi.nlm.nih.gov/articles/PMC4961463/)

**Practical implication:** Declining deep sleep percentage — even when total duration looks adequate — is an early warning of degrading immune preparedness.

## Sleep Regularity

### Phillips et al. (2017) — Introducing the Sleep Regularity Index

Defined the Sleep Regularity Index (SRI): the probability that any two time points 24 hours apart have the same sleep/wake state. Scores 0–100, higher = more regular.

Irregular sleepers (SRI <65) had worse cardiometabolic profiles, higher depression scores, and lower academic performance, even when total sleep duration was adequate.

> Phillips AJK, et al. "Irregular sleep/wake patterns are associated with poorer academic performance and delayed circadian and sleep/wake timing." *Scientific Reports*, 2017; 7:3216.

### Windred et al. (2024) — Regularity beats duration

UK Biobank accelerometry sub-study (~60,000 participants). **Sleep regularity was a stronger predictor of all-cause mortality than sleep duration** after covariate adjustment.

> Windred DP, et al. *Sleep*, 2024.

**Practical implication:** SRI is computable from Fitbit sleep/wake times and should be tracked as a first-class metric alongside duration and efficiency.

## Objective vs Self-Reported Sleep

### Spiegel et al. (2023) — Only objective measurement predicts immune outcomes

Meta-analysis of sleep and vaccination antibody response (n=808). Objectively measured short sleep (<6h) robustly predicted decreased antibody response. Self-reported short sleep did **not** reach significance.

> Spiegel K, et al. "A meta-analysis of the associations between insufficient sleep duration and antibody response to vaccination." *Current Biology*, 2023; 33(5):998–1005.
> [PubMed](https://pubmed.ncbi.nlm.nih.gov/36917932/)

**Practical implication:** Using Fitbit actigraphy data (not subjective logging) is the right approach. Consumer wearables show reasonable agreement with research-grade actigraphy for duration, wake-after-sleep-onset, and efficiency.

## Summary of Thresholds

| Metric | Threshold | Effect | Evidence |
|---|---|---|---|
| Duration <6h/night | Hard danger | ~4.5x cold risk | Strong (viral challenge) |
| Duration <7h/night | Warning | ~3x cold risk | Strong (viral challenge) |
| Efficiency <92% | Independent risk | ~5.5x cold risk | Strong (viral challenge) |
| Sleep debt >2h | Accumulated risk | 2–4x infection risk | Moderate (cross-sectional) |
| 6h/night for 8+ days | Cumulative damage | Measurable immune impairment | Moderate (lab) |
| Deep sleep declining | Early warning | Impaired immune memory | Moderate (mechanistic) |
| SRI <60–65 | Long-term risk | Mortality predictor | Strong (UK Biobank, n=60k) |
