# Hypotheses: FROZEN 2026-11-25

Status: **FROZEN** on 2026-11-25, using the spec Ryan supplied (it replaces the earlier
draft). Do not edit the specs below. Any change or extra variant goes in "Variants
tried" and counts as a trial.

What had been seen when this was frozen: the descriptive fair-value output from
model.py (coefficients, fair value, z through 2026-11-20). No backtest P&L had been
computed for any period.

Sign convention: USDCAD up = CAD weaker. Implementation choices are in
notes/decisions.md.

## Framing: a four-factor view of one FX pair

| Factor | Measure | Role |
|---|---|---|
| **Value** | Gap between spot and the rolling fair value (residual z) | The signal |
| **Momentum** | CTA trend proxy: signs of 13w, 26w and 52w USDCAD returns | Filter, and a 13w momentum benchmark |
| **Carry** | 3m rate differential (US DTB3 vs CA TB.CDN.90D.MID) | In every strategy's P&L |
| **Dollar** | log EURUSD | Inside the fair value; excludes CAD, unlike DTWEXBGS |

**Key question:** when does value work, and when do momentum or risk-off override it?

## Fair value (model.py)

Weekly (Friday), rolling 156-week OLS, using only data published by each Friday. The
monthly series is lagged to its release date.

    log USDCAD = a + b1·(US2y − CA2y)
                   + b2·[(US10y − US2y) − (CA10y − CA2y)]
                   + b3·log WTI
                   + b4·log BCNE (BoC non-energy commodities, M.BCNE)
                   + b5·log EURUSD
                   + e

The fair value at week t applies the coefficients estimated on weeks t−156..t−1 to
the drivers observed at t. The residual e_t is therefore out-of-sample.

## H1: Value reverts (primary test)

**Signal.** z_t = e_t / standard deviation of the previous 156 out-of-sample residuals
(minimum 52).

**Entry.**
- Primary: |z| ≥ 2. Comparison: |z| ≥ 1.
- z ≥ +threshold: short USDCAD (USD rich). z ≤ −threshold: long USDCAD.

**Exit.** When z crosses 0, or after 13 weeks, whichever comes first.

**Expected.** Positive net P&L. Gaps close.

**Why it might fail.**
- Fair value moves toward spot (reflexivity), so the gap closes without spot P&L.
- Breaks in the drivers.
- Signals cluster in crises, e.g. 2020: z was about +4 before the top.

## H2: Filters improve value (each tested on and off)

Filters act at **entry only**: a blocked signal is not taken. Exits are unchanged.

| Filter | Definition | What it blocks |
|---|---|---|
| **F1 Positioning crowded** | Leveraged-fund net CAD position ÷ open interest (CFTC TFF 090741, dated to the Friday release), z-scored over 156 weeks | Long-CAD entries (short USDCAD) when z_pos > +1.5. Short-CAD entries when z_pos < −1.5. |
| **F2 CTA trend** | Trend score = mean of the signs of the 13w, 26w and 52w USDCAD returns, in [−1, +1] | Entries whose direction is opposite to a score of ±1, i.e. all three horizons trending against the trade |
| **F3 Risk-off** | Credit spread above its trailing 156-week 80th percentile, computed with data to t−1. HY OAS is the intended measure, but FRED only has it from 2023-11, so Moody's Baa−10y (BAA10Y) is used; see decisions.md | Short-USDCAD (long-CAD) entries. CAD is a risk-on currency and the USD wins in risk-off. |

**Expected.** Each filter raises the net Sharpe vs unfiltered H1 by cutting the
"value run over by trend or risk-off" losses.

## Variants counted (one family, Holm-adjusted at 5%)

| # | Variant |
|---|---|
| 1 | \|z\| ≥ 2, no filters (**primary**) |
| 2 | \|z\| ≥ 1, no filters |
| 3 | \|z\| ≥ 2 + F1 |
| 4 | \|z\| ≥ 2 + F2 |
| 5 | \|z\| ≥ 2 + F3 |
| 6 | \|z\| ≥ 2 + F1 + F2 + F3 |
| 7-10 | Same filter set (F1, F2, F3, all three) on \|z\| ≥ 1 |

That gives 10 counted variants. The deflated Sharpe also counts 10 trials.

## Descriptive (no trade, no P&L)

- **D1 Driver regimes.** Rolling betas and the per-period summary of which drivers
  matter (model.py outputs).
- **D2 The 1.47 tops.** Were the tops of 2016, 2020 and 2025 ≥2σ extremes vs fair value?
  (model.py)
- **D3 Gap-closure decomposition.** When |z| falls, how much came from spot moving vs
  fair value moving? (backtest stage)

## H0: the null

Fair value explains USDCAD (in-window R² 0.85-0.90) but does not trade after costs.
The reasons, if it fails:
- Fair value chases spot.
- Signals are rare and cluster in crises.
- The holdout has very low statistical power.

## Protocol

| | |
|---|---|
| **Sample** | Train 2005-2016 (fair value starts 2008-02 and z 2009-02 because of burn-in). Validate 2017-2022. Holdout 2023-01 → 2026-11, run once, at the end, after Ryan's sign-off. |
| **Timing** | Signal computed from Friday data. Executed at the next business day's DEXCAUS noon rate. |
| **P&L** | Position of +1/−1/0 USDCAD. Costs 2bp per trade (entry or exit), 5bp stress. Weekly carry = (US 3m − CA 3m)/52 when long USDCAD, the reverse when short. |
| **Benchmarks** | Driftless random walk (forecast MSE, Clark-West). Buy-and-hold USDCAD. 13-week momentum (sign of the 13w return, weekly rebalance). |
| **Statistics** | Net Sharpe, hit rate, number of trades, average holding period, maximum drawdown, turnover. Newey-West standard errors. Holm across the 10 variants. Deflated Sharpe. Results split by period and by regime (risk-off vs not, trend vs not). |
| **Power warning** | \|z\| ≥ 2 occurred in only 44 of ~930 weeks from 2009 to 2026 (about 6 distinct episodes) and in 1 holdout week. The primary variant will have almost no holdout trades, so \|z\| ≥ 1 carries most of the evidence. |

## Amendments (before any backtest P&L)

| Date | Change | Basis |
|---|---|---|
| 2026-11-25 (review round 1) | Drivers reduced to **US-CA 2y spread + log WTI + log EURUSD**. Window changed to **rolling 260 weeks** (fair value from 2010-01, z from 2010-12, so training signals are effectively 2011-16). | Fit diagnostics only; see decisions.md #21-23. The fair-value equation above is superseded by this. Everything else is unchanged. |

| 2026-11-25 (pre-holdout) | **EXPLORATORY variants 11-12: "gap origin" (GO) filter on \|z\|≥2 and \|z\|≥1.** Over the trailing 8 weeks, gap change = Δlog spot − Δlog FV (gap = spot − FV). Enter only if the spot part is more than half of the gap change (Δs₈/Δgap₈ > 0.5). Exits, costs and carry are unchanged. | **In-sample idea, motivated by the 2011-22 episode table** (gaps built by spot overshooting reverted, gaps built by fundamentals didn't). Not part of the confirmatory family. Reported on train, validation and holdout, and counted as trials 11-12. |
| 2026-11-25 (pre-holdout) | No exit changes. A NEMO-anchored spread beta goes to next steps. **Holdout run once, for: \|z\|≥2 no filter (primary), \|z\|≥1 no filter, both GO variants, and benchmarks.** No changes after this run. | Ryan's decision, made before any holdout data was used (decisions.md #34-37). |

## Variants tried (log every run here)

| Date | Variant | Holdout touched? | Result |
|---|---|---|---|
| 2026-11-25 | All 10 frozen variants, spec (b), train 2011-16 + validation 2017-22 | **No** | Nothing significant (Holm p ≥ 0.066). Primary \|z\|≥2: Sharpe +0.34 train / −0.31 validation. \|z\|≥1 no filter: −0.04 / +1.05 (combined 0.47, p 0.11). Filters do not help. Random walk beats the gap forecast at 4w and 13w. See output/backtest_summary.md. |
| 2026-11-25 | Train + validation for exploratory GO variants | No | \|z\|≥2+GO Sharpe 0.10 / 0.08 (combined 0.09). \|z\|≥1+GO −0.04 / 0.96 (combined 0.42). Little better than no filter even in-sample. |
| 2026-11-25 | **HOLDOUT 2023-01 → 2026-11, run ONCE** (after a dry run on 2017-22 data to test the code path): \|z\|≥2, \|z\|≥1, both GO variants, benchmarks | **YES, final** | All four value variants **lost**: Sharpe −0.45 (3 trades), −0.44 (8), −0.33 (3), −0.10 (7). Holm p 0.78; deflated Sharpe 0.05-0.18. Buy-and-hold +0.53, momentum −0.40. H1 not supported; **H0 stands.** No changes after this run. |

## EXPLORATORY PHASE (from 2026-11-26)

The original holdout has been seen, so everything below is exploratory. **The fresh final
test (2025-01 → 2026-11) stays untouched until a final test is explicitly chosen.** (Outcome:
none was chosen; it was never run.)

Running trial count: **strategy trials** (used for the deflated Sharpe) and **hypothesis
tests** (Holm-adjusted within each test family).

| # | Date | Trial | Data used | Counted as | Result |
|---|---|---|---|---|---|
| 1-10 | 2026-11-25 | Frozen value variants (above) | 2011-26 | 10 strategy trials | see above |
| 11-12 | 2026-11-25 | Gap-origin variants (above) | 2011-26 | 2 strategy trials | see above |
| T1 | 2026-11-26 | Event-surprise drift: 6 event types × 4 horizons (1/3/5/10 days) | 2011-24 | 24 hypothesis tests (Holm) | **No drift.** Best Holm p 0.52 (CA LFS, 1 day). Pooled continuation +2.5 to +5bp, t ≤ 1.6. (First run used broken Canada CPI dates and gave a spurious t = −7; calendar fixed and re-run. The broken run is not a separate trial: same test, corrected data.) |
| 13-15 | 2026-11-26 | Weekly walk-forward: logistic, ridge, GBT on 17 features | 2011-24 (predictions 2013-24) | 3 strategy trials (running total **15**) | **Nothing.** Sharpe 0.09 / 0.12 / −0.07, hit rate 49.5-50.6%, ridge MSPE 1.11× random walk, DSR 0.07-0.20. Buy-and-hold 0.45. All three lost in 2023-24. |
| 16-31 | 2026-11-26 | **Part A, range-regime exhaustion:** TD-9 and RSI(15, OHLC4) divergence × {alone, + ADX<20, + FV sign, + both} × {trim, no trim}. Rules fixed in decisions.md #44 before running. | 2011-24 daily | 16 strategy trials (running total 31) | **No edge.** TD9 alone −1.34R/trade (Sharpe −0.72). Best: TD9 + both filters, 7 trades, +0.71R, Sharpe 0.19, DSR 0.05; all profit from one 2011 trade. RSI div: 54/57 skipped by the 0.5 ADR rule; 3 trades, all losses. Buy & hold 0.35. |
| B | 2026-11-26 | **Part B, fair-value diagnostics** (Engle-Granger/ADF, Johansen, ECM half-life, partial cointegration) | 2005-24 | diagnostics, not trials | Full-sample Engle-Granger p 0.22 and Johansen: not cointegrated. 46% of rolling 260w windows cointegrated. ECM 90% closure 2.4y (NEMO 4.5y). Partial cointegration R²_mr 0.37. |
| 32-35 | 2026-11-26 | **Part C, WF2:** logistic / ridge / GBT / RSZ forecast combination, with + relative equity (^GSPC − ^GSPTSE, 4w) | 2011-24 | 4 strategy trials (total 35) | Sharpe 0.10 / 0.16 / −0.22 / 0.22 (combo long 96% of weeks = diluted buy & hold; MSPE 1.00). DSR ≤ 0.10. Relative equity sign opposite to Hau-Rey. |
| 36-39 | 2026-11-26 | **Part D, WF3:** WF2 with daily copper (HG=F), ^GSPC splits, + MOVE level/change | 2011-24 | 4 strategy trials (total 39) | Sharpe −0.05 / 0.25 / 0.06 / 0.28; hit 48.7-51%; ridge MSPE 1.13×RW; DSR ≤ 0.13. |

## INTRADAY / LAB PHASE (from 2026-11-26)

Research window 2011-2022; 2023+ locked. Every lab run is auto-logged in notes/lab_log.csv
(trial numbers continue from 39). This table records the plan; lab_log.csv is the
authoritative record.

| # | Trial | Plan |
|---|---|---|
| (planned, not run) | Part A TD9 re-run on clean data | Postponed; trial numbers 40-41 went to S1-S3 below |
| 40-51 | **signal_lab S1-S3** (decisions #60-64): S1 partial-coint fade, S2 slow value 6m/12m, S3 value/momentum/blend, each base + vol-scaled | **S1 IC 0.11-0.16 (NW t 2.7-3.6, Holm p ≤ 0.008), but only 4 trades** (scaling rule). S2 Sharpe −0.30/−0.32 (structural short in an uptrend). S3: value 0.44, momentum −0.34, blend 0.16. Max DSR 0.28. |
| T1-T6 | IC tests for S1 (1/2/4w) and S2 (3/6/12m) | S1 significant at all 3 horizons; S2 not |
| checks | S1 integrity (decisions #66) | (a) filtered state confirmed; a 1-week parameter leak was fixed; (b) 1/45 refits non-converged → fallback; (c) S1 adds beyond reversal (t 3.25 at 2w with controls) |
| 52 | S1a continuous clip(−z,−2,2), vol-scaled | Sharpe 0.83 (2011-16) / 0.12 (2017-22) / **0.47** combined; DSR 0.26 |
| 53 | S1b threshold, vol-scaled | 0.59 / −0.29 / 0.11; DSR 0.03 |
| 54 | 20d breakout + fair-value 4w direction | 0.22 / −0.11 / 0.04 (unfiltered benchmark −0.01); DSR 0.02 |
| 55 | Part A TD9 + range + FV + trim on Dukascopy (rules unchanged) | 9 trades, +1.08R/trade, Sharpe 0.25; only 3 of 66 signal dates match Yahoo's |
| T-cand | 176 IC tests, 11 families (decisions #69) | **0 Holm-significant**; best t ≈ 2-2.7, mostly inconsistent across halves; faint next-day reversal after USD-index/NOK moves and after hourly shocks |
| GATE | S1 final-test gate (#71) | **NOT MET:** (i) pass, (ii) pass, (iii) fail (2017-22 2w IC t = 1.84). No final test run. |

