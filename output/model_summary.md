> **Audit corrections (2026-11-26, notes/audit_response.md).** The text below is kept as it was written.
> - "The dollar factor has taken over / dominant since 2019" is **withdrawn** (C4). Over 2019-26, mean absolute standardised betas are WTI 0.52, spread 0.52, EURUSD 0.47. With correlated drivers there is no clean ranking. What the data do show: oil's raw beta fell (−0.16 → −0.06), EURUSD's turned more negative, and the spread's is the most stable.
> - The "+1.7% FV change over 52 weeks" uses today's frozen betas. The actual rolling FV rose 2.35%.
> - Tariff, WCS and ownership explanations are context from the literature, not tested here.

# Fair-value model: review round 1 (run 2026-11-25, data to 2026-11-20)

All fair values are out-of-sample: the betas for week t are fitted on weeks before t
only.

The model: log USDCAD on the US-CA 2y spread, log WTI and log EURUSD. Non-energy
commodities and the curve slope were dropped because their signs were unstable.

**Recommended spec for the backtest: (b), rolling 260 weeks.** Its full outputs are
fair_value*, residual_z.png, rolling_betas.png, tops_147.csv and latest_*.csv. The
four-spec comparison is in spec_comparison.csv and spec_comparison.png.

## Spec comparison

| | (a) 156w | **(b) 260w** | (c) expanding | (d) 260w, no EURUSD |
|---|---|---|---|---|
| Fair value today (spot 1.4323) | 1.417 | **1.417** | 1.389 | 1.411 |
| Gap / z today | +1.1% / +1.0 | **+1.1% / +0.9** | +3.1% / +1.8 | +1.5% / +1.0 |
| z at 2016 top (max ±8w) | +0.4 (1.3) | **+0.8 (1.7)** | +2.1 (2.1) | +1.0 (1.7) |
| z at 2020 top (max ±8w) | +4.5 (4.8) | **+2.0 (2.1)** | −1.1 (2.0) | +1.5 (2.1) |
| z at 2025 top (max ±8w) | −0.3 (0.6) | **−0.8 (0.4)** | +0.6 (2.1) | −0.9 (−0.1) |
| Weeks \|z\| ≥ 1 / 1.5 / 2 (of 829, 2011+) | 244 / 122 / 58 | **303 / 152 / 71** | 650 / 501 / 354 | 358 / 196 / 96 |
| Residual sd, half-life (2011+) | 1.9%, 6w | **2.5%, 10w** | 2.9%, 13w | 2.9%, 12w |
| Oil beta: right-sign significant % / sign flips | 72% / 4 | **83% / 2** | 100% / 0 | 69% / 8 |
| EURUSD beta: wrong-sign significant % | 10% | **6%** | — | n/a |
| Spot share of gap closure, 2005-22* | 53% | 24% | 22% | −5% |

*Gap-closure decomposition: an episode starts at |z| ≥ 1 and ends when z crosses 0 or
after 13 weeks. On average, (b) closes a 1.6% gap with 0.4% from spot moving and 1.2%
from fair value moving toward spot. The spot part is effectively a value trade's gross
return, so this measures returns in train and validate. It was **not** used to choose
the spec.

## What the specs say

**Today.** CAD is about 1% cheap, z ≈ +0.9 to +1.0 in (a), (b) and (d). That is
mildly cheap, well short of 2σ.

The earlier "at fair value" reading came from the wrong-signed commodity term. Over the
past 52 weeks, spec (b) puts the change in fair value at +1.7%, vs +1.6% for spot:

| Driver | Effect on fair value |
|---|---|
| 2y spread, 107 → 144bp | +2.2% |
| Weaker EURUSD | +0.9% |
| Oil +50% | −1.4% |

**The tops.** No spec makes all three tops 2σ extremes.
- **2016:** z +0.4 to +1.0 (only expanding reaches 2.1). The oil collapse explained the
  level.
- **2020:** about 2σ in (b) and (d). The +4.5 in (a) comes from a 3-year window with no
  stress episode in it.
- **2025:** z was **negative** in every spec except expanding. Rates (the BoC had cut
  to 3%, Fed at 4.25-4.5%) and the strong USD of Jan 2025 explain the 1.45-1.46 top.

**How much tariff premium does EURUSD absorb? None. It works the other way.**
- Without EURUSD, the 2025 gaps are *more* negative: −4.5% by May-June 2025 vs −1.7%
  in (b).
- The spring 2025 USDCAD fall was the broad USD sell-off (EURUSD 1.03 → 1.17), not CAD
  re-rating.
- So in a rates + oil + USD model there's no visible 2025 tariff premium. ING's 2-4%
  came from a short-term model with equities and other inputs. Ours suggests the
  premium was small or already in rates: the BoC cut because of the tariff shock.

## The 2019 cluster (16 weeks with |z| ≥ 2 in (b), Aug-Dec 2019)

**A driver moved; spot didn't follow.** From Apr 26 to Sep 6 2019:

| | Change |
|---|---|
| Spot | −2.2% |
| Fair value | −5.9% |
| z | +0.5 → +2.5 |

Breaking down the fair-value move:
- **2y spread, +0.73 → +0.04pp: −7.4%.** The Fed cut three times (Jul, Sep, Oct 2019)
  and the US 2y fell from 2.5% to 1.6%, while the BoC held at 1.75% (CA 2y ≈ 1.5%).
- Oil: +1.0%. EURUSD: +0.1%.
- Window/beta drift: +0.3%.

**Not a window artifact.**
- The betas barely moved (spread beta 0.107 → 0.108).
- The cluster appears in all four specs, including the expanding window: 13, 16, 35
  and 20 weeks.

**Not WCS / Alberta curtailment.**
- The WCS discount blew out to $46 in Nov 2018. Curtailment (Jan 2019) cut it to
  $8-13 for all of 2019.
- The cluster starts 7 months later, in August.
- A narrower discount would argue for a *stronger* CAD, i.e. a negative z, not a
  positive one.

**Likely story.** The market treated the Fed's 2019 cuts as insurance during the
US-China trade-war escalation (risk-off supports the USD). It also expected the BoC to
follow; the BoC turned dovish in Oct 2019. So the narrower spread didn't translate into
CAD strength.

This is a case where the **level** relationship with the spread overstated the
exchange-rate response. It is a known weakness of rate-differential models: the BoC's
2016 staff note (SAN 2016-2) found they lose to the random walk.

The gap closed mainly by fair value drifting back, not by spot falling. Spot was still
1.31-1.32 in Jan 2020 before COVID.

## Recommendation: spec (b), rolling 260 weeks

Full reasoning is in notes/decisions.md #23.

- **Most stable coefficients.** Spread and oil are never significant with the wrong
  sign from 2011 on, and oil has fewer sign flips.
- **A 5-year window spans roughly a policy cycle,** so fair value is a slower anchor
  that chases spot less. 2020 reads as about 2σ rather than 4.8σ.
- **(c) is a broken anchor** (stale oil betas, multi-year one-sided z). **(d) leaves
  out a real driver.**
- **Cost.** Burn-in moves fair value's start to 2010, so training signals are
  effectively 2011-16.
- **Power warning.** |z| ≥ 2 was hit in 71 of 829 weeks. In the 2023-26 holdout these
  were 9 weeks in 2023 and 3 in 2026.
