# Decisions log

Choices made without asking, with the reason for each. Newest at the bottom.
Each one can be revisited; if a change touches a frozen test, log it as a variant in
hypotheses.md.

## 2026-11-25: Data (step 2)

1. **High-yield spread → Baa−10y for history.** FRED now serves only about 3 years of
   ICE BofA HY OAS (BAMLH0A0HYM2 starts 2023-11-27, a licensing limit). A 2005-26 risk-off
   filter needs history, so the filter uses **BAA10Y** (Moody's Baa minus the 10y
   Treasury, daily since 1986). HY OAS is still pulled (hy_oas) for 2023+ comparison.
   - Both are credit risk-premium measures that blow out in the same episodes (2008,
     2011, 2015-16, 2020, 2022).
2. **US and Canada 10y** were already in data.py, so no change was needed.
3. **Canada 3m T-bill** comes from BoC Valet **TB.CDN.90D.MID**. Carry pairs it with US
   DTB3. DTB3 is quoted on a discount basis, which is a few bp off a yield. That basis
   is accepted.
4. **CFTC TFF CAD** (Socrata gpe5-46if, contract 090741) starts 2006-06.
   - Each report is dated to its release (Tuesday as-of + 3 days = Friday).
   - Measure: net leveraged-fund position ÷ open interest (also asset managers, for
     reference).
   - Holiday weeks release one business day later. That leak is accepted: it affects a
     handful of weeks and is used only as a filter.
5. **COT government-shutdown windows are blanked.** These are report dates with no
   normal release; the backlog came out weeks later:
   - 2013-09-30 → 2013-11-08
   - 2018-12-21 → 2019-03-08
   - 2025-09-30 → 2026-01-23

   The end dates are approximate (when the CFTC caught up). Blanking avoids crediting
   the model with data it couldn't have had.
6. **Monthly release lag = 1 month.** BCPI and CPI for month M are used only from the
   end of month M+1 (e.g. Oct BCNE first used on Nov 30). This is conservative; BCPI
   actually comes out early in the following month. For a level regression the cost of
   a slightly stale value is small, and it guarantees no look-ahead.
7. **New file: data/panel_weekly.csv.**
   - Rows are Fridays.
   - Daily series: Friday value, forward-filled at most 5 business days.
   - Monthly series: release-lagged.
   - COT: last release on or before that Friday, carried forward at most 13 days.

   model.py reads only this file. panel_monthly.csv still uses reference-month stamps
   and is NOT safe for backtesting.

## 2026-11-25: Model (step 3)

8. **Out-of-sample fair value.** The week-t fair value uses betas estimated on weeks
   t−156..t−1, not t−155..t. This makes the residual a genuine "gap vs a model that
   hadn't seen this week". An in-sample residual is mechanically shrunk toward zero.
9. **z scale.** z = residual ÷ standard deviation of the previous 156 out-of-sample
   residuals (shifted one week, minimum 52).
   - The alternative was the in-window regression residual standard deviation. That
     understates real out-of-sample error, inflates z, and would make extremes look
     more extreme.
   - Cost: z only starts 2009-02 (fair value starts 2008-02).
10. **Nominal, not real.** No CPI deflation. Inflation differentials move little within
    a 3-year window, and it avoids another release-lagged series.
11. **Newey-West (12 lags) t-stats** on the rolling betas. Level residuals are highly
    autocorrelated, so plain OLS t-stats would overstate significance.
12. **Standardised betas** (β × sd(x)/sd(y), per window) answer "which driver matters"
    across drivers in different units. Raw betas are reported too.
13. **Tops measured on Friday closes.** The weekly model can't see intra-week highs.
    The DEXCAUS daily highs were:
    - 1.4592 on 2016-01-20
    - 1.4539 on 2020-03-23
    - 1.4601 on 2025-02-03

    These are noon-NY rates. The "1.47" figures are intraday highs from other sources.
    For each top, the max z within ±8 weeks is also reported.
14. **Holdout periods are visible in descriptive outputs.** Coefficients, fair value and
    z for 2023-26 appear in model.py outputs, because "today's fair value" needs them.
    The holdout rule applies to **backtest P&L**, which hasn't been computed.

## 2026-11-25: Spec (step 1)

15. **hypotheses.md replaced and frozen** with Ryan's spec. Dropped from the earlier
    draft:
    - VIX in the fair value
    - EPU-gated value
    - the standalone positioning trade, which is now a filter (F1)
16. **Filter definitions.** The brief named the filters but not their mechanics.
    - All filters act at entry only; exits are not forced.
    - F1 (positioning) blocks entries in the direction of a crowded trade
      (|positioning z| > 1.5).
    - F2 (trend) blocks entries only when all three trend horizons point against the
      trade.
    - F3 (risk-off) blocks only long-CAD entries. In risk-off the USD rallies, so
      short-USDCAD value trades are the ones that get run over.
17. **Execution timing.** The signal comes from Friday data, including end-of-day yields
    and oil, which print after the noon FX fix. The trade is executed at the next
    business day's DEXCAUS. Using Friday's own noon rate would trade on information not
    yet available.
18. **Costs.** 2bp per trade (entry or exit), 5bp stress, as specified.
19. **10 counted variants** for Holm: two thresholds × (no filter, F1, F2, F3, all
    three).

## 2026-11-25: Review round 1 (fit diagnostics only; no backtest P&L computed)

20. **Out-of-sample check (point 1).** This was already the case, so nothing changed.
    The loop fits on rows `[i-W, i)`, which ends at t−1, and predicts row i. An
    independent refit by date reproduces the residuals exactly. For example, for
    2026-11-20 the window is 2021-11-26 … 2026-11-13 (260w spec).
21. **Dropped BCNE and the curve-slope difference.** Reason (fit only):
    - Both betas flipped sign repeatedly across rolling windows, and neither had a
      stable expected sign.
    - BCNE's beta was positive (wrong sign: stronger commodities → weaker CAD) in 2026
      and was adding +1.2% to fair value.
    - Removing them moves today's 156w z from +0.1 to +1.0. The non-energy commodities
      term had been absorbing the gap.
22. **Spec comparison.** The four specs are (a) 156w, (b) 260w, (c) expanding, and
    (d) 260w without EURUSD.
    - Counts of |z| weeks use a common 2011+ sample, the first year all specs have a z.
    - **Gap-closure decomposition uses 2005-2022 only.** The "spot part" of a closure is
      essentially a value trade's gross return. That makes it information about returns
      in train and validate. It was requested and is reported, but it was **not used**
      in the recommendation. The holdout stays untouched.
23. **Recommended backtest spec: (b) spread_2y + log WTI + log EURUSD, rolling 260w.**
    Reasons, all from fit stability and economics:
    - **Most stable betas.**
      - Spread and oil are never significant with the wrong sign from 2011 on;
        (a) has oil wrong-signed in 4% of weeks.
      - EURUSD is wrong-signed 6% of weeks vs 10% for (a).
      - Oil keeps the right sign in 83% of weeks vs 72% for (a), with 2 sign flips vs 4.
    - **Economic sense.**
      - A 5-year window spans roughly one policy cycle, so fair value is a slower
        anchor and less of a moving average of spot. This is the reflexivity worry.
      - (a)'s z of +4.5 to +4.8 in March 2020 reflects a 3-year window that contained
        no stress episode, not a 4σ mispricing. (b) reads about +2.
    - **(c) rejected.** It keeps 2005-14 oil betas forever. z stayed above +2 for 354
      of 829 weeks, with multi-year runs of one sign. That is a broken anchor, not a
      signal.
    - **(d) rejected.** Dropping EURUSD makes the 2025 gaps *more* negative (−4.5% by
      mid-2025): the broad USD sell-off is what pulled USDCAD down. Leaving out the
      dollar factor hides a real driver.
    - **Costs of choosing (b).** It needs 260 weeks of burn-in, so fair value starts
      2010-01 and z starts 2010-12. The train period effectively becomes 2011-16. The
      half-life is longer (about 10 weeks vs 6), which is closer to the "slow
      reversion" literature.
24. **hypotheses.md amended (not re-frozen from scratch).** Drivers and window changed
    per points 21 and 23. The amendment is logged in hypotheses.md under "Amendments".
    Thresholds, filters, costs, splits and variant count are unchanged.

## 2026-11-25: Backtest, train and validation only (holdout NOT run)

25. **Engine mechanics** (backtest.py).
    - The signal is computed on Friday t. The trade executes at the first actual DEXCAUS
      print after t, read from raw/fred_usdcad.csv and not forward-filled.
    - The position is held until the next week's execution.
    - Weekly spot P&L = pos × log(next exec price / this exec price).
    - Carry = pos × (US DTB3 − CA TB.CDN.90D.MID) × days/365, using rates at the
      execution date.
    - Costs: 2bp per entry or exit, so a flip costs 4bp.
    - Exits are checked before entries on the same Friday.
26. **After a 13-week time stop, that direction is disarmed** until |z| drops back
    below the threshold. Otherwise the time stop would just re-enter the next week.
27. **Missing positioning data** (shutdown windows, start of history) means F1 does not
    block.
28. **Hard cap at 2022-12-30.** No price or rate after that date enters P&L, and the
    code asserts it. The last signal week is 2022-12-16 (executed 2022-12-19, held to
    2022-12-27). A position open at the end is marked to market with no exit cost.
29. **The engine runs continuously from 2011-01-07.** Positions can carry across the
    train/validation boundary. Period statistics split by week, and trades by entry
    date.
30. **"Best" variants for the equity chart were chosen on TRAIN Sharpe.** Ties go to the
    variant with fewer filters (F1 never fires at 1σ, so it duplicates no-filter).
31. **Episode table and Engel-West use 2011-22 only.** Outcomes of the holdout |z| ≥ 2
    episodes (2023, 2026) are withheld.
32. **Engel-West "drivers only" fair-value change** = Σ β_t × (x_{t+h} − x_t), with
    betas frozen at t. It separates genuine fundamentals moving from the rolling
    re-estimation (beta drift) that mechanically pulls fair value toward spot.
33. **What has now been SEEN:** P&L for all 10 variants in 2011-22, the trade list, and
    the regime splits. Any exit or spec change made after this point is a new trial,
    and validation is no longer an untouched check for it.

## 2026-11-25: Pre-holdout decisions (Ryan)

34. **No exit changes.** Exits stay at "z crosses 0, or 13 weeks" for every variant,
    as frozen. Decided after seeing the 2011-22 P&L. Not changing them avoids tuning on
    validation.
35. **A NEMO-anchored spread beta goes to "next steps", not this backtest.** This
    means shrinking or capping the spread beta toward ~2% per 100bp (fixes the 2017
    instability). It would be a spec change, and adding it now would be tuning on seen
    data.
36. **Exploratory "gap origin" filter (GO) added before the holdout.** It is motivated
    by the 2011-22 episode table, so it is an in-sample idea. See the hypotheses.md
    amendment.
    - Definition, with gap = log spot − log FV:
      - Δgap₈ = Δs₈ − Δfv₈ over the trailing 8 weeks.
      - spot share = Δs₈ / Δgap₈.
    - Enter only if spot share > 0.5. If Δgap₈ = 0, there's no entry.
    - Δfv uses the real-time out-of-sample fair value at each week (with whatever betas
      that week had), so the filter uses only information available at t.
37. **Holdout scope (Ryan).** Run once, for these variants only:
    - |z|≥2 no filter (primary)
    - |z|≥1 no filter
    - |z|≥2 + GO, and |z|≥1 + GO
    - benchmarks

    The other 8 frozen variants are not run on the holdout. They were dropped on
    train/validation evidence (filters didn't help), which is decided before seeing
    holdout data. For multiple testing, both a Holm adjustment over the 2 confirmatory
    variants and a conservative Bonferroni ×12 (all trials) are reported.

## 2026-11-26: EXPLORATORY phase (Ryan). The original holdout has been seen.

38. **Rules of the phase.**
    - Everything from here is exploratory. Every trial is logged in hypotheses.md and
      counted.
    - **The fresh final test is 2025-01 → 2026-11.** It isn't used until a final test is
      explicitly chosen (outcome: never run). The scripts (event_study.py, ml_walkforward.py) hard-cap all inputs
      at 2024-12-31 and assert it.
    - **Caveat:** the 2025-26 window overlaps the original holdout, which has been seen
      for the value strategy. It is untouched for *fitting* the new models, but the
      researcher knows how 2025-26 went (tariffs, Fed and BoC paths). It is not a
      perfectly blind test.
39. **Event calendars** are in data/events/, rebuilt by build_events.py. Each row has a
    source.
    - **FOMC (114):** federalreserve.gov statement pages. Kept the unscheduled 2020
      actions (03-03, 03-15 → 03-16, 03-23). Dropped non-decision releases: 2019-10-11,
      2020-03-31, 2020-08-27.
    - **BoC (114):** probed the fad-press-release URL for every Tue/Wed 2011-24, plus
      Thursdays in 2012. The 2012-03-08 decision was a Thursday. Added the 2020-03-13
      and 2020-03-27 unscheduled cuts. **Check:** every policy-rate change in Valet
      V39079 falls on, or 1 day after (the effective date), a listed date.
    - **US CPI and payrolls (180 each, 2010-24):** BLS news-release archive file names.
      bls.gov blocks scripts, so these were collected with a web fetcher and stored as
      data. They include the Oct 2013 shutdown dates. No weekend dates, and 176 of 180
      payroll dates are Fridays (the exceptions are holiday Thursdays and the 2013
      shutdown).
    - **Canada CPI (167):** StatCan WDS releaseTime for the never-revised all-items
      index. From 2012 each date is confirmed against that day's "The Daily" title. 2011
      dates are WDS only (older Daily URLs differ). 2011-06-29 was dropped as an
      outlier.
    - **Canada LFS (153, from Apr 2012):** found by scanning "The Daily" titles. LFS
      WDS release times can't be used: all history was re-stamped at the Jan 2025
      rebasing. 2011 to Mar 2012 is missing.
40. **Event surprise** = close-to-close change in the US-CA 2y spread on the event day.
    It uses end-of-day yields (DGS2, BoC 2y benchmark) and is not a consensus-based
    surprise, because no free consensus data exists.
    - When US payrolls and Canada LFS fall on the same day (common), the surprise is
      one number. Pooled tests use unique days.
    - The FX drift starts at the first DEXCAUS noon print *after* the event day, so the
      surprise is fully known first (tradeable).
41. **New series.**
    - USDJPY: DEXJPUS.
    - **NASDAQ Composite as the equity proxy for the demand/supply split.** FRED SP500
      only goes back to 2016-11.
    - **Copper: IMF monthly PCOPPUSDM, lagged one month.** There is no free daily copper
      series from an official source.
    - **MOVE: skipped.** ICE BofA MOVE isn't on FRED and has no free official source.
    - **HY OAS: excluded from the 2011-24 model.** FRED only has it from 2023-11. BAA10Y
      is used instead.
    - TPU: monthly sheet of tpu_web_latest.xlsx. Canada EPU: CANEPUINDXM. Both are
      lagged one month to release.
    - New dependencies: openpyxl (to read the TPU workbook) and scikit-learn.
42. **Walk-forward model choices, all fixed in advance, with no tuning.**
    - Logistic: C=1. Ridge: alpha=10. GBT: 100 trees, depth 2, learning rate 0.05,
      subsample 0.8, seed 0.
    - Features standardised on each training window.
    - Refit every 13 weeks on an expanding window. Training only uses weeks whose
      outcome had finished before the refit Friday (t ≤ refit − 2 weeks).
    - Position = sign of the prediction, always in the market.
    - Predictions start once 104 training weeks exist, i.e. from 2013.
    - **Trial count for the deflated Sharpe = 15:** 10 frozen value variants + 2
      gap-origin variants + 3 models. The event study's 24 tests are Holm-adjusted
      separately; they are hypothesis tests, not strategies.

## 2026-11-26: Exploratory round 2. Settings fixed BEFORE any result (Parts A-D)

43. **Data.**
    - USDCAD daily OHLC comes from **Yahoo CAD=X via yfinance**. Stooq, the first choice,
      now returns a JavaScript bot-check page instead of the CSV. I did not try to get
      around it.
    - Yahoo bars that don't bracket their open/close (116 days, mostly 2005-08) are
      widened to fix that.
    - Yahoo's close differs from the Fed noon rate by a median 0.2% because of timing.
      No day differs by more than 3%.
    - Also from yfinance, cached in data/raw/yf_*.csv: ^MOVE, HG=F, ^GSPC, ^GSPTSE, EWC,
      SPY, HYG, IEF. None failed.
    - New dependency: yfinance. It is an unofficial API; logged as such.
44. **Part A: exhaustion strategy, fixed rules** (exhaustion.py).
    - **Indicators.** ADX(14) uses Wilder smoothing; range regime = ADX < 20 on the
      signal bar. ADR(20) = mean(high − low) over the 20 bars ending at the signal bar.
      RSI(15) uses Wilder smoothing on OHLC4. EMA(12) of closes.
    - **TD Sequential.** Sell count = consecutive closes > close 4 bars earlier.
      - A signal fires only on the bar where the count reaches exactly 9, if perfected:
        (H8 > H6 and H8 > H7) or (H9 > H6 and H9 > H7).
      - There's no deferred perfection, and counts past 9 don't re-trigger until the
        streak breaks. Buys are the mirror.
    - **Pivots for RSI divergence.**
      - A pivot high is a bar whose high is the strict maximum of the 11 bars centred on
        it (5 each side). It is confirmed, and can signal, only 5 bars later: no
        look-ahead.
      - Bearish divergence: the confirmed pivot P2 has high(P2) > high(P1) and
        RSI(P2) < RSI(P1). P1 is the most recent earlier pivot high 20-60 bars before
        P2. Bullish is the mirror with lows.
      - The signal bar is P2 + 5.
    - **Stops.** 3 pips (0.0003) beyond the setup extreme:
      - TD sell: highest high of the 9 setup bars. TD buy: lowest low.
      - RSI: the P2 pivot's high (bearish) or low (bullish).
    - **Entry.** Next bar's open.
      - Skip (and log) if the open is already beyond the stop.
      - Skip (and log) if |entry − stop| > 0.5 × ADR(20) at the signal bar.
    - **Fair-value filter.** Uses the latest spec (b) weekly z known at the signal bar's
      close; a Friday's z is usable from that Friday. Sell only if z > 0, buy only if
      z < 0.
    - **Trade management.**
      - Target = entry ± 2 × ADR(20), measured at the signal bar.
      - When the target trades intraday: trim 50% at the target and move the stop on the
        rest to breakeven. From the next bar, also exit the rest on a daily close back
        through EMA(12).
      - If the stop and target are both touched on the same bar, assume the stop came
        first. An open gapping through the stop or target fills at the open.
    - **No-trim variant.** Same as above with no partial: at the target, the stop goes
      to breakeven and the EMA trail starts on the full position.
    - **Opposite signal.** Any raw, unfiltered opposite TD-9 or RSI divergence exits at
      the next open. There's no flip, one position at a time, and signals during an open
      trade are ignored.
    - **Sizing.** Risk 1% of capital per trade (notional = 1% ÷ stop distance in %).
      - Daily mark-to-market for annual return, Sharpe and drawdown.
      - Costs: 2bp of notional per fill (entry, trim, exit); 5bp stress.
      - Carry: notional × (US 3m − CA 3m) × days/365, in the trade's direction.
    - **Sample.** Signals 2011-01-03 → 2024-12-31. Earlier history is used only to warm
      up the indicators. A trade still open on 2024-12-31 is marked at that close.
    - **Trials: 16** = 2 triggers × {alone, + range, + fair value, + both} × {trim,
      no trim}.
    - **Report-only splits** (not trials): realised-vol regime (20-day realised vol vs
      its trailing 252-day median at entry) and MOVE regime (MOVE vs its trailing
      252-day median at entry).
    - **Sample chart period:** 2018-01 → 2019-12, chosen now.
    - **DSR:** N = all strategy trials to date. Trial-Sharpe variance comes from every
      trial's annualised Sharpe, converted to the strategy's frequency.
45. **Part B: fair-value diagnostics, fixed** (diagnostics.py; tests, not trading trials).
    - **Static cointegrating regression:** log USDCAD on spread, log WTI and log EURUSD,
      weekly 2005-01 → 2024-12, constant and no trend.
    - **Tests:** Engle-Granger (statsmodels coint, constant) and ADF on its residual,
      with AIC lags. The same test on rolling 260w windows, stepped every 13 weeks.
    - **Johansen:** det_order = 0 (constant), k_ar_diff = 1.
    - **ECM:** Δlog USDCAD_t = c + α·e_{t−1} + Σ b·Δx_t + g·Δlog USDCAD_{t−1}.
      Half-life = ln 0.5 / ln(1 + α); 90%-closure = ln 0.1 / ln(1 + α).
    - **Partial cointegration** (Clegg-Krauss): residual = AR(1) + random walk, estimated
      by Kalman MLE (statsmodels UnobservedComponents, level = 'llevel',
      autoregressive = 1). R²_mr = 2σ²_M / (2σ²_M + (1 + ρ)σ²_R). Run on the static
      residual and on the rolling out-of-sample residual (2011-24).
46. **Part C: walk-forward run "WF2"** (4 trials).
    - Features: the 17 existing ones + **rel_eq_4w** = 4-week log return of ^GSPC minus
      that of ^GSPTSE (local currencies). Hau-Rey expected sign: US outperformance →
      USD weaker → negative.
    - Models: logistic, ridge, GBT (same fixed hyper-parameters) + **combo** =
      equal-weight mean of 18 univariate OLS forecasts (each with intercept, as in
      Rapach-Strauss-Zhou), refitted on the same schedule.
47. **Part D: walk-forward run "WF3"** (4 trials). Same as WF2, except:
    - copper becomes 4-week HG=F daily-close returns, split demand/supply by the sign of
      the weekly ^GSPC return (like oil);
    - the oil split uses ^GSPC instead of NASDAQ;
    - add move_level and move_chg_4w (4-week change).
48. **Running trial count:** 15 before this round, then:

    | Trials | Part |
    |---|---|
    | 16-31 | Part A |
    | 32-35 | WF2 |
    | 36-39 | WF3 |

    Total 39.

## 2026-11-26: Intraday phase (Dukascopy) and strategy_lab.py. EXPLORATORY

49. **New lock (Ryan): research window 2011-01-01 → 2022-12-31; 2023 onward is locked.**
    - strategy_lab.py refuses to read 2023+ minutes or bars unless run with --final *and*
      a strategy ID that already has a research run in notes/lab_log.csv, with the exact
      logged config. intraday.py only builds and validates 2011-2022 (2023+ is built only
      with `build --final`).
    - The macro panels (panel_daily/weekly) still contain 2023+ rows. The lab filters them
      out before use (add_context(end)).
    - **Caveat:** 2023-24 was already looked at in earlier exploratory rounds (the
      original holdout, Part A, WF1-3), so the locked window isn't fully blind for those
      ideas. It is untouched for anything built in the lab.
50. **Data source.**
    - Dukascopy 1-minute BID and ASK candles via `dukascopy-python` (Node isn't installed,
      so dukascopy-node/npx can't run).
    - That API serves 1-minute candles only from **2012**, so **2011 comes day by day from
      Dukascopy's public datafeed** (.bi5 files). Its decoding was checked against the API
      on 2015-03-02: identical to 0.0 pips on all 1,440 minutes.
    - Raw files: data/intraday/raw/usdcad_{bid|ask}_YYYY-MM.parquet.
    - New dependencies: dukascopy-python, pyarrow.
51. **Minute file per year:** data/intraday/usdcad_1m_YYYY.parquet, containing bid, ask
    and mid OHLC (mid = average of the bid and ask OHLC), spread in pips, volume, and
    flags. **Nothing is dropped.** The flags are:
    - **flag_weekend (not a live quote):** Fri 17:00 → Sun 17:00 New York, **or** any run
      of 30+ consecutive flat, zero-volume minutes (holiday filler such as Jan 1;
      flag_filler marks these separately). Some years contain filler candles, e.g. 14,191
      weekend minutes in Mar 2013, and all of 2013-01-01 was flat at 0.99215. These are
      excluded from bars, from the spike detector's scale, and from fills.
    - **flag_crossed:** ask < bid.
    - **flag_wide_spread:** spread > 30 pips.
    - **flag_spike:** |1-minute mid move| > 12× the rolling 60-minute median absolute move
      and > 15 pips, with more than half reversed within 5 minutes.
    - **flag_missing_side:** only one of bid/ask present.
    - **flag_bad** = any of the last four. Bad minutes stay in bars, counted as
      n_bad_minutes, but are **skipped for stop/target checks** in the lab, and that is
      counted per trade.
52. **Bars.** 5m, 15m and 1h in New York time. 4h aligned so no bar straddles the 17:00 NY
    close. **Daily = the trading day ending 17:00 New York**: New York time + 7h, take the
    date. Sunday-evening minutes belong to Monday.
53. **Lab execution model.**
    - Entry at the first minute of the next trading day: buy at ask open, sell at bid
      open.
    - Stops and targets are checked each minute on the side you'd trade (long: bid;
      short: ask). A minute that gaps through fills at its open. If the stop and target
      are both touched in the same minute, the stop counts first.
    - The EMA trail is checked on the daily mid close and filled at the last minute's
      bid/ask. An opposite signal exits at the next trading day's first minute.
    - Cost = the actual spread + **0.2-pip commission per side by default**.
    - Daily mark-to-market at the 17:00 NY mid close. Carry as in Part A.
    - Sample-trade chart: largest win, largest loss, then 4 trades evenly spaced (a fixed
      rule).
54. **Trial log:** notes/lab_log.csv is backfilled with trials 1-39 from their result
    files. Each lab run, and each grid cell, appends a row with the full config. The
    deflated Sharpe uses N = trial number and the variance of all logged Sharpes.
55. **First test (planned before running): two runs.**
    - **Trial 40 `td9_range_fv`:** Part A's "TD9 + both filters, trim" rules unchanged, on
      Dukascopy daily bars, with fills at real bid/ask + 0.2 pip.
    - **Trial 41 `td9_range_fv_mid2bp`:** the same rules at Dukascopy *mid* with Part A's
      2bp-per-fill cost model. Comparing it with Part A's Yahoo result (restricted to
      2011-22) isolates the data effect. Comparing trial 40 with 41 isolates the
      cost-model effect.

## 2026-11-26: Signal-test phase, data step (Ryan's brief; plan before build)

56. **Plan.**
    1. USDCAD hourly and 17:00 New York daily bars, built from the Dukascopy 1-minute
       bid/ask download (2012+ via the API; 2011 via the datafeed backfill).
    2. Eight other pairs (AUD, NZD, NOK, EUR, JPY, GBP, CHF, SEK) as Dukascopy hourly
       bid/ask, aggregated to 17:00 NY daily bars.
    3. IB daily bars, data requests only.
    4. 5y yields: FRED DGS5, and BoC BD.CDN.5YR.DQ.YLD for Canada. FRED has no daily
       Canadian curve, only monthly OECD series, so the BoC Valet benchmark yields are
       used for Canada's 2y, 5y and 10y.
    5. A validation report on 2011-2022 only, then STOP. The Part A re-run (lab trials 40
       and 41) is postponed until the data are reviewed. (Outcome: reviewed; the re-run
       became trial 55.)
57. **Interactive Brokers safety.**
    - **ib_async's `IB.connect()` always sends `reqPositions()` at startup.** That call is
      unconditional, even with readonly=True and fetchFields=NONE, so it would break the
      "no account or position data" rule.
    - ib_fetch.py therefore opens the session with the low-level
      `ib.client.connectAsync`. Its source was checked: it sends only the version
      handshake and startApi.
    - From there it sends only contract qualification, head-timestamp and
      historical-data requests. clientId = 17 (not 0). Any IB error stops the run.
    - The first attempt was refused on 127.0.0.1:7497 because the TWS API socket wasn't
      enabled. Ryan enabled it, and the retry worked.
58. **IB results.** Earliest data per contract (head timestamps):
    - 6C continuous futures: 2019-12-17.
    - EWC: 1996. SPY: 1993.
    - **DX (ICE dollar index futures, continuous): 2023-12-20.** That is 2.9 years, all
      inside the locked window, so it was **not fetched**. Asking Ryan; the UUP ETF is
      used as a dollar-index-with-volume proxy instead.
    - **6C was fetched at Ryan's instruction for 2020-22 only, flagged as a short sample.
      But every bar from 2019-12 to mid-2023 is a flat, zero-volume placeholder.**
      - Volume first appears on 2023-07-03; 2020-22 has 759 bars, all flat with zero
        volume.
      - There is **no usable 6C data in the research window.** The file is kept
        (data/raw/ib_6C_contfut_daily.csv) but marked unusable for 2011-22.
      - IB's continuous futures evidently carry only a short real history.
59. **IB ETFs and others** (Ryan: "use IB for OHLC/volume on stuff we were testing
    before... anything else you can"). Daily TRADES bars with volume:
    - UUP (dollar index proxy), FXC (CAD ETF), HYG, USO, XLE, GLD: from 2006-07.
    - CPER (copper ETF): from 2011-11.
    - **IEF from 2017 and TLT from 2016 only on IB.** Yahoo IEF (2005+) is already
      cached.
    - VIX index.
    - USDCAD IDEALPRO MIDPOINT, as a third source for validating Dukascopy.

    All saved as data/raw/ib_*_daily.csv. No IB errors.

## 2026-11-26: signal_lab.py S1-S3. Rules fixed BEFORE running (2011-2022 only)

60. **Common engine** (applies to every strategy).
    - **Prices:** Dukascopy USDCAD daily bars (17:00 NY), from pairs_daily.parquet, which
      is 2011-22 only.
    - **Execution:** a signal computed on Friday t (or the month-end Friday) trades at the
      **open of the next trading day**, i.e. the Sunday 17:00 NY open of Monday's bar.
      Buys fill at ask_open, sells at bid_open. Positions are marked to market at the
      17:00 NY mid close.
    - **Cost:** the actual half-spread at the fill. Stress case: + 2bp per unit traded.
    - **Carry:** position × (US 3m − CA 3m) per calendar day.
    - **Positions** can be fractional (S2, S3), as multiples of 1× notional.
    - **Vol-scaled version** of every strategy: at each rebalance, position ×
      min(3, 5% ÷ σ), where σ = 20-day realised vol of daily USDCAD mid-close returns
      (annualised), known at the signal date.
    - **Information coefficient (IC):** the Spearman correlation between the signal,
      oriented as a position (+ = long USDCAD), and the forward USDCAD return from the
      execution open over h.
      - t-stat: OLS of rank(forward return) on rank(signal), Newey-West with lag =
        overlap (h − 1 periods; S2: lag = h, as specified).
      - Independent observations = N ÷ h.
      - Forward windows must end by 2022-12-30.
61. **S1: partial-cointegration fade.**
    - Input: the spec (b) out-of-sample weekly residual (fv["resid"]).
    - Every 13 weeks, fit UnobservedComponents(level='llevel', autoregressive=1) on the
      residual to date (expanding; at least 104 weeks).
    - For the next 13 weeks, run the Kalman **filter** (not the smoother) with those
      fixed parameters. The filtered AR state M_t uses data up to t only.
    - z = M_t ÷ the model's stationary sd, √(σ²_M ÷ (1 − ρ²)), from the same fit.
    - Position: −sign(z) when |z| ≥ 1. Exit when z crosses 0 or after 2 weeks.
    - IC of −z at 1, 2 and 4 weeks.
62. **S2: slow value.**
    - Fair value: log USDCAD on spread, log WTI and log EURUSD, weekly, out-of-sample
      (fit through t − 1).
    - Window: expanding until 520 weeks of data exist, then rolling 520 weeks. The first
      fit needs 156 weeks.
    - **Spread beta shrinkage:** β_spread = 0.5 × β_OLS + 0.5 × 0.02. The other betas are
      then re-estimated on y − β_spread × spread.
    - z = residual ÷ sd of the previous 156 out-of-sample residuals (minimum 52), the same
      definition as spec (b).
    - Monthly signal (last Friday of the month): s = −clip(z, −2, 2).
    - **Hold horizons H = 6 and 12 months**, as overlapping tranches: each month opens a
      tranche held for H months, and the position is the average of the live tranches
      (Jegadeesh-Titman).
    - IC of s at 3, 6 and 12 months, Newey-West lag = h, plus the number of independent
      observations.
63. **S3: value + momentum blend.**
    - **Value leg:** the |z| ≥ 1 spec (b) value positions (enter |z| ≥ 1, exit at 0 or
      13 weeks), via backtest.run_value.
    - **Momentum leg:** sign of the 13-week return, weekly.
    - **Equal-vol blend:** blend = 0.5 × value × min(3, σ_mom ÷ σ_val) + 0.5 × momentum.
      σ = trailing 52-week vol of each leg's weekly returns (minimum 26 weeks; ratio = 1
      before that).
    - Report the correlation of the legs' returns, and the blend against each leg alone.
64. **Trials (12, numbered 40-51):**
    - S1 × {base, vol-scaled}
    - S2 (6m, 12m) × {base, vol-scaled}
    - S3 {value alone, momentum alone, blend} × {base, vol-scaled}

    **Tests (6):** S1 IC at 3 horizons, S2 IC at 3 horizons, Holm within each family.
    Every result is reported. Cost stress is a sensitivity check, not a new trial.

## 2026-11-26: S1 follow-up and remaining signals. Fixed BEFORE running (2011-2022 only)

65. **Ryan: no deck or write-up from Claude.** Ryan writes the 2-page doc himself. (Outcome: superseded on 2026-11-26/27; the note was then
    drafted with AI tools under Ryan's direction. See the CLAUDE.md decisions log.)
66. **S1 integrity checks.**
    - (a) Show the code path. Verify numerically that the state used at week t equals a
      filter run on data up to t only (truncation test).
      - **Fix if needed: parameters must come from data before t.** The refit at week b
        now fits on residuals up to b − 1 (previously up to and including b).
    - (b) Record convergence for every refit. A non-converged refit **falls back to the
      previous refit's parameters**, which is logged. If the very first refit fails, its
      parameters are used and flagged.
    - (c) Reversal controls, on the same weekly grid as S1:
      - rev1 = −(1-week Dukascopy return); rev2 = −(2-week return), both measured to the
        Friday 17:00 close.
      - IC of each at 1, 2 and 4 weeks.
      - Then OLS of the forward return on [−z_S1, rev1, rev2] with Newey-West lag h − 1.
        S1 "adds information" if its coefficient stays positive with t > 2 at the 2-week
        horizon (its peak) after the controls.
67. **S1 fixed versions: trials 52 (S1a) and 53 (S1b).**
    - z = filtered M_t ÷ the sd of filtered M over the previous 104 weeks (shifted one
      week; minimum 52).
    - **S1a:** position = clip(−z, −2, 2), rebalanced weekly.
    - **S1b:** enter |z| ≥ 1, exit at z = 0 or after 2 weeks, with the same re-arm rule as
      before.
    - Both are always vol-scaled: × min(3, 5% ÷ σ20) at each rebalance. Bid/ask fills at
      the next trading day's open; +2bp stress; carry included.
    - **Hit rate:** S1a = share of weeks with a position where the position's sign
      matched the next week's return. S1b = share of trades with positive net P&L.
    - Statistics for 2011-16, 2017-22 and combined (the strategy runs continuously;
      results are split by date).
    - **Report-only splits** (by state on the signal date): VIX > 30 vs ≤ 30 (FRED
      VIXCLS); MOVE above vs below its trailing 252-day median; daily ADX(14) on
      Dukascopy < 20 vs not.
68. **Trial 54: breakout with fair-value direction.**
    - **Signal:** the Dukascopy daily mid close breaks above the prior 20-day high (long)
      or below the prior 20-day low (short).
    - **Fair-value filter:** take the signal only if the spec (b) log fair value, as of
      the latest Friday at or before the signal day, has changed over the prior 4 weeks
      in the same direction.
    - **Trade:** enter at the next day's open (bid/ask). Size = min(3, 5% ÷ σ20) at
      entry. Initial stop = entry ∓ 2 × ADR(20).
    - **Trailing stop:** stop = max(initial stop, lowest low of the prior 10 days) for
      longs, the mirror for shorts. It is checked against each day's bid low or ask high;
      gaps fill at the open.
    - New signals are ignored while a position is open; exits only via the stop or
      trail. Carry included; +2bp stress.
    - **Benchmark (not a trial):** the identical rule with no fair-value filter.
69. **Remaining candidates: IC tests only, daily grid.**
    - Signal at day t's 17:00 NY close. Forward USDCAD return from the next day's open
      over h = 1, 5, 20 and 60 days. Spearman IC with Newey-West t on ranks (lag h − 1).
    - Reported for the full period and for 2011-16 and 2017-22.
    - Orientation is fixed in advance (+ = expected long USDCAD); a negative IC means the
      hypothesis is reversed. Lookbacks L give the "nearby parameter" stability check.

    | ID | Signal | Orientation and lookbacks |
    |---|---|---|
    | C1 | Δ(US−CA 5y spread) | +, L = 5/20/60 |
    | C2 | Δ(US−CA 10y spread) | +, L = 5/20/60 |
    | C3 | Δ US 2s10s | +, L = 5/20/60 |
    | C4 | Δ CA 2s10s | −, L = 5/20/60 |
    | C5 | −Δlog(EWC/SPY), IB closes | L = 3/5/10/20/40 |
    | C6 | −AUDUSD return (AUD up → CAD up) | L = 1/2/5/10/20 |
    | C7 | +USDNOK return | L = 1/2/5/10/20 |
    | C8 | +USD index ex-CAD return (equal-weight log returns of USD vs EUR, JPY, GBP, CHF, SEK, AUD, NZD, NOK) | L = 1/2/5/10/20 |
    | C9 | Hourly shock follow-through | see below |
    | C10a | FXC volume (**WEAK**): −sign(FXC return_t) × log(volume_t ÷ trailing mean volume) | window 20/60/120 |
    | C10b | UUP volume (**WEAK**): +sign(UUP return_t) × log(volume_t ÷ trailing mean volume) | window 20/60/120 |
    | C11 | −z_specb × 1(20-day realised vol > trailing 252-day median) | vol window 10/20/60 |

    - **C9 detail:** a shock is an hourly USDCAD mid return with |r| > k × sd of the
      previous 480 hourly returns, k = 2.5/3/3.5. Forward return from the shock hour's
      close over 1h, 4h, 24h and 120h. Statistic: mean of sign(shock) × forward return,
      with a Newey-West t over the event series.
    - **Multiple testing:** Holm within each candidate family; the total test count is
      reported.
70. **Trial 55: Part A TD9 re-run on clean data, rules unchanged.**
    - Part A "TD9 + range + FV, trim" on Dukascopy daily mid OHLC (17:00 NY), using
      exhaustion.simulate with the same 2bp-per-fill cost model.
    - Compared with the same rules on Yahoo restricted to 2011-22. That comparison is a
      re-run of an existing trial on a subset, so it isn't counted.
71. **Final-test gate for S1 (pre-registered).** S1 earns ONE 2023+ run only if all three
    hold:
    - (i) the Kalman checks pass;
    - (ii) S1 adds information beyond reversal (#66c);
    - (iii) its IC at 2 weeks is positive with Newey-West t > 2 in **both** 2011-16 and
      2017-22.

    **Version choice, fixed now:** the S1 version with the higher combined 2011-22 net
    Sharpe (vol-scaled, base costs); a tie goes to S1a. The gate's IC uses the fixed z
    (#67); the IC is the same for S1a and S1b because it's computed on the signal, not
    the positions.
72. **Acceleration side test (EXPLORATORY, rules fixed 2026-11-27 before running;
    script accel_lab.py).**
    - Data: 2011-2022 only; 2023+ stays locked. The note and all existing results are
      unchanged.
    - Signals, on the weekly spec (b) 260w out-of-sample series:
      - g = log spot - log FV;
      - a1 = (x_t - x_t-1) - (x_t-1 - x_t-2);
      - a4 = (x_t - x_t-4) - (x_t-4 - x_t-8);
      - each for x = g and for x = log FV. That makes 4 signals.
    - Tests (not trials):
      - (1) Spearman IC of each signal vs forward USDCAD return (exec open to exec open)
        at 1w/2w/4w, for 2011-16, 2017-22 and 2011-22. NW lag = horizon.
      - (2) OLS of 2w forward return on these regressors, standardised, NW lag 2:
        - gap a4;
        - corrected S1 (-z, #67);
        - the 2-week gap change g_t - g_t-2.
    - Trials:
      - Trial 56: +1 when gap a4 > 0, -1 when < 0, else 0.
      - Trial 57: the same rule on FV a4.
      - Both are weekly. They trade at the next trading day's 17:00 NY open at the
        Dukascopy bid/ask, earn 3m T-bill carry and are vol-scaled to 5% (20d, cap 3).
      - Reported: Sharpe by half and combined, directional hit rate, turnover, and DSR on
        the running trial count.
