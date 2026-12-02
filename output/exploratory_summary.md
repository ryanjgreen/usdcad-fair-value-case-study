> **Audit corrections (2026-11-26, notes/audit_response.md).** The text below is kept as it was written.
> - **Event study (M7):** "priced the same day" is reworded to **"no detectable post-event drift"**. The "reaction" window spans two noon-to-noon intervals and can't identify immediate pricing. 30 event rows have |spread change| < 1e-8 bp (floating-point noise) but were signed.
> - **Partial cointegration (C3):** the 37% applies to the static full-sample residual. The rolling residual gives 62%, and handling the observation-noise term gives 36-40%.
> - **Walk-forward models:** ML, event and exhaustion results include 2023-24, part of the original holdout (C1). Logistic v1 Sharpe is 0.085 (shown as 0.09).

# Exploratory phase: event drift and a walk-forward model (2011-2024 only)

Run 2026-11-26. Scripts: event_study.py, ml_walkforward.py, build_events.py, data.py.

**Status: exploratory.** The original 2023-26 holdout had already been seen. Every
trial is logged and counted in notes/hypotheses.md. **The fresh final-test window
(2025-01 → 2026-11) was not read:** both scripts hard-cap inputs at 2024-12-31 and
assert it.

## Bottom line

**Neither idea finds anything tradeable.**
1. **No drift after rate surprises.** When a macro release moves the US-CA 2-year
   spread, USDCAD moves with it the same day (about 6-9bp of USDCAD per 1bp of
   spread). It does *not* keep drifting in that direction over the next 1-10 days.
2. **The walk-forward model is a coin flip.** Logistic, ridge and boosted trees on 17
   macro and market features call next week's direction right 49.5-50.6% of the time.
   - After costs and carry, Sharpe is −0.07 to 0.12 over 2013-24. Buy-and-hold USDCAD
     was 0.45 over the same weeks.
   - Allowing for the 15 strategies tried so far, the deflated Sharpe is 0.07-0.20,
     i.e. no evidence of skill.

This is the same answer as the fair-value work, from two other directions. Public
macro information gets into USDCAD the day it's released, and what's left over
week-to-week is close to a random walk.

## Test 1: does USDCAD keep moving after a rate surprise?

**Method**
- **Surprise:** the change in the US-CA 2y spread on the event day (bp), from
  end-of-day yields. + means US yields rose relative to Canada's, which should push
  USDCAD up.
- **Drift:** measured from the first DEXCAUS noon print after the event day, over 1, 3,
  5 and 10 business days. Measuring from after the surprise is known keeps it
  tradeable.
- **Statistic:** the "signed drift" is the average USDCAD move in the surprise's
  direction.
- **Sample:** 2011-2024. Event counts: FOMC 103, BoC 101, US CPI 151, US payrolls 157,
  Canada CPI 131, Canada LFS 142. The Canadian series start in 2012.

**Result: no significant drift for any event type at any horizon.** The best of the 24
tests after Holm adjustment is p = 0.52.

| Event | Signed drift after 1 / 3 / 5 / 10 days (bp of USDCAD) | t-stats | % in surprise direction (1d) |
|---|---|---|---|
| FOMC | −0.6 / +8.7 / +5.6 / +12.0 | −0.1 / 1.1 / 0.6 / 0.8 | 48% |
| BoC | −2.8 / −7.2 / −6.4 / −12.5 | −0.5 / −0.9 / −0.6 / −0.8 | 51% |
| US CPI | +0.3 / +2.5 / +4.9 / −0.5 | 0.1 / 0.4 / 0.5 / −0.0 | 48% |
| US payrolls | +7.3 / **+12.8** / +7.0 / −4.1 | 1.9 / **2.2** / 1.0 / −0.4 | 55% |
| Canada CPI | +1.3 / +5.8 / +12.0 / +8.0 | 0.4 / 1.0 / 1.5 / 0.7 | 52% |
| Canada LFS | **+8.6** / +8.9 / +8.5 / +4.7 | **2.3** / 1.2 / 1.1 / 0.4 | 56% |
| All events (unique days) | +2.5 / +5.0 / +5.4 / +1.5 | 1.3 / 1.6 / 1.4 / 0.3 | 52% |

**Reading it**
- **The same-day reaction is strong.** Regressing the move from the noon print before
  the event to the noon print after it on the surprise gives 6-9bp of USDCAD per 1bp of
  spread, for every event type. The market prices the surprise immediately.
- **The two "hits" don't survive.** Labour-market releases (US payrolls at 3 days,
  Canada LFS at 1 day) show some continuation, with t of about 2.2-2.3. That is the
  kind of result you'd expect 1-2 times in 24 tries by chance; Holm p = 0.52 and 0.61.
  If anything here deserves a follow-up, it's labour-report continuation. It would be
  a new trial, ideally tested on the final window.
- **BoC decisions lean the other way** (partial reversal), but nowhere near
  significant.
- **Limitation:** the surprise is the market's own reaction, not data versus consensus.
  No free consensus history exists. A true surprise measure might behave differently.

**A data bug was caught and fixed.**
- The first run used Canada CPI release dates from Statistics Canada's API, and gave a
  spurious, very significant reversal (t = −7).
- A day-of-event check showed the Canadian 2y didn't move more than usual on those
  "CPI days", unlike every other event type.
- The cause: the API's release timestamps had been overwritten for many months.
- The calendar was rebuilt from StatCan's dated "The Daily" pages, matching
  "Consumer Price Index, <month year>". Every calendar now shows the expected spike in
  2y moves on the event day.

## Test 2: walk-forward prediction of next week's USDCAD

**Setup**
- Each Friday, 17 features known by the close:
  - rate surprises in the past week, separately for US and Canadian events
  - 4w and 13w changes in the US-CA 2y spread
  - EURUSD and USDJPY 4w and 13w momentum
  - oil (4 weeks) and copper (1 month, lagged) returns, each split into "demand" (same
    sign as equities) and "supply" (opposite sign)
  - Baa−10y level and 4w change
  - 3-month change in trade-policy uncertainty and in Canada policy uncertainty
    (release-lagged)
  - the fair-value z from spec (b)
- Models: logistic regression, ridge and a small gradient-boosted tree model. Settings
  were fixed in advance, with no tuning.
- Refit every 13 weeks on an expanding window that uses only outcomes already known.
  Predictions run 2013-2024.
- Trading: always in the market, long or short USDCAD by the predicted sign. Executed
  at the next business day's noon rate, 2bp per trade, carry included. Same mechanics
  as backtest.py.

**Results**

| | Sharpe 2013-16 | 2017-22 | 2023-24 | **All 2013-24** | Hit rate | @5bp | Deflated Sharpe (15 trials) |
|---|---|---|---|---|---|---|---|
| Logistic | −0.25 | 0.41 | −0.26 | **0.09** | 50.6% | 0.00 | 0.17 |
| Ridge | −0.14 | 0.54 | −0.85 | **0.12** | 50.3% | 0.01 | 0.20 |
| Boosted trees | −0.39 | 0.37 | −0.94 | **−0.07** | 49.5% | −0.19 | 0.07 |
| Buy & hold USDCAD | 0.88 | 0.05 | 0.82 | 0.45 | – | – | – |
| 13w momentum | 0.36 | −0.46 | −0.56 | −0.16 | – | – | – |
| Random walk (no position) | 0 | 0 | 0 | 0 | – | – | – |

- **No model beats a coin.** Hit rates are 49.5-50.6%, and none is distinguishable
  from 50% (binomial p ≥ 0.78).
- **The forecasts are worse than the random walk.** Ridge's return forecasts have
  10.8% higher squared error than "no change" over 2013-24, and it loses in every
  sub-period.
- **Costs matter at weekly turnover.** About 5-6.5% of notional went to costs over 12
  years. At 5bp per trade, every model's Sharpe is about 0.
- **The 2017-22 "profits" (Sharpe 0.4-0.5) are the models leaning long USDCAD**
  (60-76% of weeks), in a period where that happened to pay.

**Feature importance** (output/ex_ml_feature_importance.csv) describes what the models
leaned on. It isn't evidence that anything predicts.
- The most stable linear effects:
  - USDJPY momentum, positive at 13 weeks and negative at 4 weeks, with the same sign
    in 100% of refits. In other words, slow dollar trend plus short-term reversal.
  - Changes in credit spreads.
  - The 13-week spread change.
- The fair-value z has the "right" (mean-reverting) sign in 81% of refits, but adds
  nothing out of sample.
- Policy uncertainty (TPU, Canada EPU) and copper rank last.

## Trial count and multiple testing

| | Count |
|---|---|
| Strategy trials so far (for the deflated Sharpe) | **15**: 10 frozen value variants + 2 gap-origin + 3 models |
| Hypothesis tests in Test 1 | 24 (Holm-adjusted); pooled rows not counted separately |

None of the 15 strategies has a deflated Sharpe above 0.2 on its own sample. The
benchmark for "skill" would be above 0.95.

## Data notes

Details are in notes/decisions.md #38-42.

- **Event calendars:** built from the Fed, Bank of Canada, BLS and Statistics Canada,
  2011-2024, with every row sourced.
  - The BoC list is checked against every policy-rate change.
  - Canada LFS and Canada CPI start in 2012 (older StatCan pages use another format).
- **Skipped or substituted:**
  - MOVE index skipped: not freely available.
  - HY OAS excluded: FRED has only 2023+.
  - Copper is monthly (no free daily source).
  - NASDAQ Composite replaces the S&P 500 (FRED keeps only 10 years of the S&P).

## Before the final test (2025-01 → 2026-11)

- Nothing from this phase is a strong candidate. The most defensible single final-test
  choice, decided before looking, would have been either:
  - (a) labour-report continuation (US payrolls / Canada LFS, 1-3 days); or
  - (b) to confirm the null on the fair-value signal and the ridge model.
  **Outcome:** neither was chosen; the final test was never run.
- **Caveat:** 2025-26 overlaps the original holdout, which was seen for the value
  strategy. It is untouched for fitting these models, but not blind in the sense that
  we know what happened in markets.
- **Outcome:** the slide chart set was not needed; the deliverable became a two-page
  note (output/note/), a well-explained "no profit".

---

# Round 2 (2026-11-26): Parts B, C, D

Part A is in output/exhaustion_summary.md.

All runs used 2011-2024 only. Settings were fixed before running (decisions.md #43-48),
and the final-test window was not read.

## Part B: does the fair-value gap mean-revert? (diagnostics.py, spec b, weekly 2005-2024)

| Test | Result |
|---|---|
| Engle-Granger, full sample (constant, no trend) | t = −3.43 vs 5% critical −4.11, **p = 0.22: not cointegrated** |
| ADF on the same residual (constant) | p = 0.01. Misleading: plain ADF critical values are too lenient for an estimated residual |
| Engle-Granger, rolling 260w windows (61 windows) | **46%** cointegrated at 5%; median p = 0.09 |
| Johansen trace (constant, 1 lag) | rank 0 not rejected (41.7 < 47.9): **no cointegration** |
| Error-correction model | α = −0.018 per week (t = −2.8) → half-life 38 weeks; **90% closed in 2.4 years** (NEMO: about 4.5 years) |
| Rolling out-of-sample residual (the trading signal) | half-life 10.5 weeks. Fast because the rolling fair value moves toward spot |
| **Partial cointegration** (AR(1) + random walk) | **R²_mr = 0.37** on the static residual (0.62 on the rolling residual). The mean-reverting part has ρ = 0.66, half-life under 2 weeks |

**For a slide:** *"Only about a third of the week-to-week movement in the USDCAD
fair-value gap is the mean-reverting kind, and that part fades within two weeks. The
rest behaves like a random walk, which is why the gap explains USDCAD but doesn't
trade."*

The ECM speed (90% in about 2.4 years) is the same order as NEMO's 4.5 years. Both say
any reversion runs on a scale of years, not weeks. Because the formal tests don't find
cointegration over the full sample, the ECM half-life is indicative, not a firm
estimate.

## Part C: WF2 = + forecast combination + relative equity (trials 32-35)

| 2013-24 | Logistic | Ridge | GBT | **Combination (RSZ)** | Buy & hold |
|---|---|---|---|---|---|
| Sharpe (2bp, carry) | 0.10 | 0.16 | −0.22 | 0.22 | 0.45 |
| Hit rate | 50.5% | 51.4% | 47.3% | 49.8% | – |
| % weeks long USDCAD | 61% | 57% | 53% | **96%** | 100% |
| MSPE vs random walk | – | 1.12 | – | **1.00** | – |
| Deflated Sharpe (35 trials) | 0.04 | 0.07 | 0.00 | 0.10 | – |

- **The forecast combination behaves like the literature says.** Averaging 18
  one-variable forecasts shrinks the forecast toward the historical drift, so its error
  equals the random walk's (MSPE 1.00, no better and no worse).
- **But that means it is almost always long USDCAD** (96% of weeks). Its Sharpe is
  just a diluted buy-and-hold. No information beyond "USDCAD drifted up in 2011-24".
- **Relative equity (Hau-Rey) has the wrong sign.** A US-over-Canada 4-week
  outperformance is followed by USDCAD *rising*: positive coefficient in 79% of
  refits. Hau-Rey's rebalancing story predicts the opposite. In this sample the equity
  gap behaves like a momentum or risk signal rather than a rebalancing flow.

## Part D: WF3 = daily copper (HG=F), S&P 500 splits, + MOVE (trials 36-39)

All yfinance symbols downloaded: ^MOVE, HG=F, ^GSPC, ^GSPTSE, EWC, SPY, HYG and IEF,
all cached in data/raw/.

| 2013-24 | Logistic | Ridge | GBT | Combination | Buy & hold |
|---|---|---|---|---|---|
| Sharpe | −0.05 | 0.25 | 0.06 | 0.28 | 0.45 |
| Hit rate | 49.5% | 51.0% | 48.7% | 50.5% | – |
| MSPE vs random walk | – | 1.13 | – | 1.00 | – |
| Deflated Sharpe (39 trials) | 0.01 | 0.12 | 0.03 | 0.13 | – |

- **Better inputs don't help.** MOVE's 4-week change ranks 4th of 20 in GBT importance,
  but the out-of-sample results are unchanged: coin-flip hit rates, and forecasts no
  better than "no change".
- **Copper "demand" moves have a stable positive sign** (copper up with equities →
  USDCAD up, 100% of refits). That is the opposite of a terms-of-trade story, so treat
  it as noise or a risk-on dollar effect, not a finding.
- **The MOVE split of Part A** is in the exhaustion summary: high-MOVE regimes are the
  worst for exhaustion trades.

## Running trial count: 39 strategy trials

| Trials | Group |
|---|---|
| 1-10 | Frozen value variants |
| 11-12 | Gap origin |
| 13-15 | Walk-forward v1 |
| 16-31 | Exhaustion |
| 32-35 | WF2 |
| 36-39 | WF3 |

Plus 24 event-study tests. **The highest deflated Sharpe of any trial is 0.20** (ridge,
v1, with 15 trials counted). Under 39 trials nothing comes close to evidence of skill.
