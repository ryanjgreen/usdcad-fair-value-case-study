> **Audit corrections (2026-11-26, notes/audit_response.md).** The text below is kept as it was written.
> - **Gap closure (C3):** "about three-quarters of a gap is gone through FV" is reworded. FV moves 0.73 toward spot, while spot moves +0.11 (slightly widening, not significant). **Net closure is 0.62 per unit of gap (95% CI 0.39-0.85).** This is not a causal decomposition.
> - **Holdout history (C1):** the holdout protected the trading rules, not model selection. Spec choices (dropping BCNE and the slope, the 260w window) used data through 2026, and later exploratory work (ML, events, exhaustion, partial cointegration) used 2023-24.
> - **Timing (C2):** Friday FRED noon rates are published on Monday; results are historical-proxy results. The publication-delay check for S1a (audit) gives Sharpe 0.47 → 0.37.
> - **Boundary effects (M5):** trades are attributed to their entry period. The 16 Dec 2022 short closes in Mar 2023, and re-scoring with matured outcomes changes the 1σ validation hit rate from 91% to 82%.
> - **H0 (M1):** this is a contemporaneous explanation vs an executable forecast, not evidence of a tradable equilibrium.

# Backtest: train (2011-16) and validation (2017-22) only

Run 2026-11-25 with backtest.py.

- **Spec:** (b), 2y spread + WTI + EURUSD on a rolling 260-week window, out-of-sample.
- **Execution:** next-business-day DEXCAUS. Costs 2bp per entry or exit (5bp stress).
  Carry from US 3m − CA 3m.
- **Holdout:** not run. No price after 2022-12-30 is read; the last execution is
  2022-12-27, and the code asserts this.

Files are in output/:

| Content | File |
|---|---|
| Results per variant and period | bt_results.csv |
| Every trade | bt_trades.csv |
| Regime split | bt_regimes.csv |
| Random-walk test | bt_random_walk_test.csv |
| \|z\| ≥ 2 episodes | bt_episodes.csv |
| Engel-West test | bt_engel_west.csv |
| Return correlations | bt_correlations.csv |
| Charts | bt_equity_curves.png, bt_episodes.png, bt_engel_west.png |

## Headline

**No variant earns a statistically reliable profit.**

The primary variant (|z| ≥ 2, no filter) made money in train and lost it in
validation: Sharpe +0.34, then −0.31, about 0 combined, across 10 trades.

The |z| ≥ 1 unfiltered variant looks good in validation: Sharpe 1.05, 10 of 11 trades
won, NW p = 0.007. But it lost slightly in train (Sharpe −0.04).
- Combined 2011-22: Sharpe 0.47, p = 0.11. Across the 10 variants, Holm-adjusted p ≥
  0.066 in every period.
- The forecast test (below) shows the gap has no regression-based forecasting power
  for spot.
- Treat the validation result as unconfirmed.

**None of the three filters helps.** Momentum does not override value here. If
anything, value trades taken against a full trend did better.

**Why it doesn't trade, in one line:** gaps close mostly because fair value moves to
spot, not because spot moves to fair value (Engel-West test, §5).

## 1. Results per variant

Ann = annualised. Returns are on notional, counting flat weeks as zero. P&L columns
are totals over the period in %.

### Train 2011-16

| Variant | Ann ret | Vol | Sharpe | @5bp | Hit | Max DD | Trades | Avg wks | Spot | Carry | Costs | Net |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| \|z\|≥2 no filter | 1.3% | 3.8% | 0.34 | 0.33 | 60% | −4.7% | 5 | 12.4 | 7.9 | 0.2 | −0.2 | 7.9 |
| \|z\|≥2 + F1 | 0.9 | 3.9 | 0.24 | 0.23 | 60 | −4.7 | 5 | 12.4 | 5.7 | 0.2 | −0.2 | 5.7 |
| \|z\|≥2 + F2 | 1.0 | 2.6 | 0.38 | 0.38 | 100 | −2.3 | **1** | 13 | 6.3 | −0.2 | −0.0 | 6.0 |
| \|z\|≥2 + F3 | 1.3 | 3.8 | 0.34 | 0.33 | 60 | −4.7 | 5 | 12.4 | 7.9 | 0.2 | −0.2 | 7.9 |
| \|z\|≥2 + all | 0.5 | 2.6 | 0.21 | 0.20 | 100 | −5.1 | 1 | 13 | 3.5 | −0.2 | −0.0 | 3.2 |
| \|z\|≥1 no filter | −0.2 | 4.4 | −0.04 | −0.07 | 67 | −11.5 | 12 | 8.9 | −0.8 | 0.2 | −0.5 | −1.1 |
| \|z\|≥1 + F1 | (same as no filter: F1 never fired) | | | | | | | | | | | |
| \|z\|≥1 + F2 | −0.6 | 3.2 | −0.20 | −0.22 | 50 | −10.1 | 8 | 8.3 | −3.5 | 0.1 | −0.3 | −3.7 |
| \|z\|≥1 + F3 | −1.3 | 4.1 | −0.33 | −0.35 | 60 | −13.3 | 10 | 9.3 | −7.7 | 0.1 | −0.4 | −8.0 |
| \|z\|≥1 + all | −0.6 | 3.2 | −0.20 | −0.22 | 50 | −10.1 | 8 | 8.3 | −3.5 | 0.1 | −0.3 | −3.7 |
| Buy & hold USDCAD | 4.1 | 7.8 | 0.53 | 0.53 | – | −14.6 | – | – | 28.7 | −4.1 | −0.0 | 24.6 |
| 13w momentum | 0.4 | 7.7 | 0.06 | 0.02 | – | −15.0 | – | – | 5.1 | −1.2 | −1.3 | 2.6 |

### Validation 2017-22

| Variant | Ann ret | Vol | Sharpe | @5bp | Hit | Max DD | Trades | Avg wks | Spot | Carry | Costs | Net |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| \|z\|≥2 no filter | −1.2% | 4.0% | −0.31 | −0.33 | 60% | −14.1% | 5 | 13.0 | −7.5 | 0.2 | −0.2 | −7.5 |
| \|z\|≥2 + F1 | (same as no filter) | | | | | | | | | | | |
| \|z\|≥2 + F2 | −1.4 | 3.4 | −0.40 | −0.41 | 75 | −16.6 | 4 | 13 | −8.2 | 0.1 | −0.2 | −8.3 |
| \|z\|≥2 + F3 | −0.9 | 3.0 | −0.31 | −0.32 | 75 | −10.2 | 4 | 13 | −5.5 | 0.2 | −0.2 | −5.5 |
| \|z\|≥2 + all | −1.6 | 2.2 | −0.71 | −0.73 | 67 | −10.4 | 3 | 13 | −9.3 | 0.1 | −0.1 | −9.4 |
| **\|z\|≥1 no filter** | **4.1** | 3.9 | **1.05** | 1.03 | **91** | −4.1 | 11 | 9.0 | 25.0 | 0.1 | −0.4 | **24.7** |
| \|z\|≥1 + F1 | (same as no filter) | | | | | | | | | | | |
| \|z\|≥1 + F2 | 1.6 | 3.7 | 0.45 | 0.42 | 67 | −7.0 | 9 | 10.1 | 9.9 | 0.2 | −0.4 | 9.8 |
| \|z\|≥1 + F3 | 2.9 | 3.5 | 0.85 | 0.82 | 89 | −4.1 | 9 | 8.9 | 17.8 | 0.1 | −0.3 | 17.6 |
| \|z\|≥1 + all | 0.9 | 3.2 | 0.28 | 0.26 | 57 | −7.0 | 7 | 10.3 | 5.5 | 0.2 | −0.3 | 5.4 |
| Buy & hold USDCAD | 0.5 | 7.0 | 0.08 | 0.08 | – | −19.0 | – | – | 2.1 | 1.0 | −0.0 | 3.1 |
| 13w momentum | −3.8 | 6.9 | −0.54 | −0.61 | – | −32.7 | – | – | −20.9 | 0.3 | −1.9 | −22.5 |

### Combined 2011-22, Sharpe

| Variant | No filter | + F1 | + F2 | + F3 | + all three |
|---|---|---|---|---|---|
| \|z\| ≥ 2 | 0.01 | −0.04 | −0.06 | 0.06 | −0.21 |
| \|z\| ≥ 1 | 0.47 (p 0.11) | 0.47 | 0.15 | 0.21 | 0.04 |

Benchmarks over the same period: buy-and-hold 0.31, momentum −0.23.

**Reading the tables**
- **The P&L is almost all spot.** Carry is negligible (+0.3% over 12 years) because the
  US-CA 3m differential is small and flips sign. Costs are small too: 0.9% over 23
  trades. Even 5bp costs barely move the Sharpe. Costs are not why value fails or
  succeeds.
- **The 2σ variants are mostly time stops.** All 5 validation trades ran the full 13
  weeks; z rarely got back to 0 within a quarter.
- **"Best on train" for 2σ (+F2) is a single trade.** Don't read anything into it.
- **The |z| ≥ 1 validation result isn't one lucky trade.** Without its best trade
  (Jul 2022, +6.0%) it is still +18.7%. But train lost money: 2014-15 shorts into the
  oil collapse cost −3.4% and −6.7%. A strategy that flips from Sharpe −0.04 to +1.05
  between periods isn't demonstrated, especially when the forecast test below fails.
- **Value is roughly uncorrelated with buy-and-hold (+0.03) and slightly negatively
  correlated with momentum (−0.10 to −0.18).** That matches the Asness-Moskowitz-
  Pedersen pattern: value and momentum hedge each other.

## 2. Does momentum or risk-off override value?

The filters say **no**, at least not in a way you can trade.

**Trend (F2) hurts the most** (combined 1σ Sharpe 0.47 → 0.15). Value trades fight
the trend by construction: 5 of the 9 |z| ≥ 2 episodes were built by spot moving
(the episode table below), and the trend was fully against the trade in 6 of 9.

Trades by the regime at entry (bt_regimes.csv):

| Unfiltered trades | Trend fully against trade | Not | In risk-off | Not |
|---|---|---|---|---|
| \|z\| ≥ 2, avg net per trade | **+1.4%** (7) | −3.1% (3) | −2.0% (1) | +0.3% (9) |
| \|z\| ≥ 1, avg net per trade | **+1.3%** (14) | +0.7% (9) | **+2.2%** (5) | +0.7% (18) |

- **Against-trend trades did better, not worse.** Blocking them throws away the
  value premium.
- **Risk-off (F3)** blocks only long-CAD entries. The one 2σ trade in risk-off was the
  textbook case: short USDCAD on 2020-02-28 at 1.333, −2.0%, as COVID took spot to
  1.45. Shorting USDCAD on a 2σ signal into a dash for dollars is a real way value gets
  run over. But in the 1σ variant, risk-off entries (often after the spike) did well,
  so on balance the filter costs more than it saves.
- **Positioning (F1)** almost never fires: 3 blocked signal-weeks in 12 years. Crowding
  wasn't at an extreme when value signals appeared.
- **Caveat:** these are 1-14 trades per cell. They describe what happened; they don't
  establish an effect.

## 3. Random-walk benchmark (forecast test)

The model forecasts the h-week spot change as b × gap, with b re-estimated weekly
from past data only. It is compared with the driftless random walk (forecast 0) using
Clark-West.

| Horizon | Train MSPE ratio, CW t | Validation MSPE ratio, CW t |
|---|---|---|
| 4 weeks | 1.049, −1.48 | 1.006, −1.47 |
| 13 weeks | 1.122, −1.24 | 1.037, −0.42 |

**The random walk wins everywhere.** A ratio above 1 means the model's errors are
larger, and the CW t-stats are negative.

This is Meese-Rogoff again. The gap does not forecast the size of future spot moves.
Whatever the 1σ variant earned in validation came from the sign and timing of a few
moves, not from a stable reversion relationship.

## 4. Every |z| ≥ 2 episode, 2011-22

Holdout episodes (2023, 2026) are excluded: their outcomes would be holdout P&L.

| Start | z start / peak | Trade | Spot | Gap built by (prior 13w) | F1 pos z | F2 trend | F3 risk-off | Would block | Next 13w spot, in trade direction | Gap closed | via spot | via FV |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 2011-02-11 | −2.4 / −2.7 | long | 0.990 | spot −1.8% | +0.6 | −1 | no | F2 | −2.0% | +1.3 | −2.0 | +3.3 |
| 2011-07-01 | −2.9 / −3.9 | long | 0.961 | oil (FV +2.6%) | −2.7 | −1 | no | F1+F2 | **+7.8%** | +3.7 | +7.8 | −4.1 |
| 2011-11-25 | +2.5 | short | 1.049 | spot +6.2% | −1.9 | +1 | no | F2 | +4.9% | +2.6 | +4.9 | −2.2 |
| 2013-06-28 | +2.3 / +2.9 | short | 1.051 | spot +3.3% | −1.0 | +1 | no | F2 | +2.0% | +0.2 | +2.0 | −1.8 |
| 2013-12-06 | +2.1 / +2.8 | short | 1.066 | spot +2.6% | −1.3 | +1 | no | F2 | −3.9% | −2.2 | −3.9 | +1.7 |
| 2017-06-09 | −2.3 | long | 1.343 | 2y spread (FV +2.1%) | −1.4 | +0.3 | no | – | **−10.2%** | +6.9 | −10.2 | **+17.1** |
| 2018-01-26 | −2.2 | long | 1.232 | spot −4.4% | +1.2 | −1 | no | F2 | +4.3% | +2.7 | +4.3 | −1.6 |
| 2019-08-16 | +2.5 / +2.8 | short | 1.328 | 2y spread (FV −4.8%) | +0.8 | +0.3 | no | – | +0.4% | −0.1 | +0.4 | −0.5 |
| 2020-02-28 | +2.1 | short | 1.341 | 2y spread (FV −3.1%) | +0.8 | +1 | **yes** | F2+F3 | −2.9% | +1.2 | −2.9 | +4.1 |

Gap columns are % of spot. "via spot" + "via FV" = gap closed.

**Patterns**
- **When the gap is built by spot overshooting** (2011-11, 2013-06, 2018-01), spot
  tends to come back (+2 to +5%).
- **When it's built by a fundamental moving that spot ignores**, the gap usually closes
  through fair value, not spot. Examples: the 2019 Fed cuts and 2020.
- **The 2017 episode is a model failure.**
  - The 260w window ending mid-2017 had a spread beta of 0.22 per point (22% per
    100bp, about 10× NEMO's 2%) and a wrong-signed EURUSD beta.
  - When the BoC hiked in Jul and Sep 2017, the spread fell 86bp, fair value fell 17%,
    and the "cheap USD" long lost 10.2%.
  - That one trade is most of the 2σ validation loss.
  - The inflated spread beta comes from 2014-16, when the BoC cut as oil collapsed: the
    spread soaked up the oil effect.

## 5. Engel-West: does USDCAD lead its fundamentals? (2011-22)

Regression of future changes on today's gap (per 1% gap), with Newey-West standard
errors:

| Future change in | 4w | 13w | 26w |
|---|---|---|---|
| Spot (−1 = spot closes the whole gap) | −0.04 (t −0.7) | +0.04 (t 0.2) | +0.11 (t 0.5) |
| Fair value, actual (+1 = FV closes it) | +0.16 (t 2.9) | **+0.45 (t 2.7)** | **+0.73 (t 3.1)** |
| Fair value, drivers only (betas frozen at t) | +0.08 (t 1.5) | +0.22 (t 1.4) | +0.37 (t 1.8) |
| US-CA 2y spread (bp) | +0.2 (t 0.7) | +0.5 (t 0.6) | +1.4 (t 1.0) |

**In plain English**
1. **Spot does not move toward fair value.** At any horizon up to 6 months, today's gap
   tells you nothing about where USDCAD goes next.
2. **Fair value moves toward spot.** About three quarters of a gap is gone within
   26 weeks through fair value alone. Roughly half of that is mechanical: the rolling
   window re-estimates the betas to fit the recent spot level.
3. **The other half is real fundamentals catching up.** Spread, oil and EURUSD move in
   the direction spot had already "priced". That effect is positive and growing with
   horizon (0.08 → 0.37), but only borderline significant (t ≈ 1.8 at 26w). The spread
   alone points the same way (a USD-rich gap is followed by the US-CA spread widening),
   but too noisily to call.

**Answer.** There is weak evidence that USDCAD leads its fundamentals, and strong
evidence that the "fair value" catches up with USDCAD rather than the reverse. That is
exactly Engel-West (2005): with I(1) fundamentals and forward-looking markets, the
exchange rate is close to a random walk and helps predict fundamentals, not vice versa.
It is also the Soros reflexivity point from the literature notes. It is the main reason
a fair-value gap is a poor trading signal at 1-6 month horizons.

## 6. What this means before the holdout

1. **H0 is the leading explanation.** Fair value explains the level (in-window R² 0.8-
   0.9) but doesn't trade. The mechanism is measured, not just asserted.
2. **If you adjust exits on validation,** validation stops being an out-of-sample check
   and becomes a second training set. Every exit variant tried is a new trial: log it
   in hypotheses.md, and the Holm and deflated-Sharpe counts go up. The data suggests
   any adjustment should have an economic reason:
   - The 2σ trades almost always time out, and z = 0 exits often fire because fair
     value caught up. So an exit based on spot (e.g. take profit when spot has
     retraced X% of the entry gap) is more coherent than one based on z.
   - Expect it to help little: the Engel-West result says spot doesn't systematically
     close gaps.
3. **The model instability (the 2017 spread beta) is a fair-value spec issue, not an
   exit issue.** A fix would be shrinking the spread beta toward NEMO's ~2% per 100bp,
   or adding a structural-break check. That would be a spec change and a new trial,
   and I'd only do it with an economic justification written down first.
4. **Holdout power:** 12 weeks with |z| ≥ 2 in 2023-26, so the primary variant will
   have a handful of trades at most.

---

# Update 2026-11-26: exploratory gap-origin variants, the HOLDOUT (run once), the H0 test, today's read

## Gap-origin variants (exploratory, an in-sample idea from the episode table)

Enter only if spot made more than half of the gap's change over the trailing 8 weeks.

| Variant | Train Sharpe | Validation Sharpe | Combined 2011-22 |
|---|---|---|---|
| \|z\|≥2 + GO | 0.10 | 0.08 | 0.09 |
| \|z\|≥1 + GO | −0.04 | 0.96 | 0.42 |

Even on the data that suggested it, GO hardly improves on no filter.

## HOLDOUT 2023-01 → 2026-11 (run once)

The code path was dry-run on 2017-22 first; the dry run reproduced the validation
numbers exactly. Log: output/bt_holdout_log.txt.

| Variant | Ann ret | Vol | Sharpe | @5bp | Hit | Max DD | Trades | Spot | Carry | Costs | Net | Holm p | DSR |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| \|z\|≥2 no filter (primary) | −1.0% | 2.1% | **−0.45** | −0.48 | 33% | −4.2% | 3 | −3.2 | −0.4 | −0.1 | −3.8 | 0.78 | 0.05 |
| \|z\|≥1 no filter | −1.4% | 3.2% | **−0.44** | −0.48 | 38% | −8.3% | 8 | −4.4 | −0.7 | −0.3 | −5.4 | 0.78 | 0.06 |
| \|z\|≥2 + GO | −0.7% | 2.0% | −0.33 | −0.36 | 33% | −4.6% | 3 | −2.1 | −0.4 | −0.1 | −2.6 | – | 0.08 |
| \|z\|≥1 + GO | −0.3% | 3.0% | −0.10 | −0.14 | 43% | −5.7% | 7 | −0.2 | −0.7 | −0.3 | −1.2 | – | 0.18 |
| Buy & hold USDCAD | 2.7% | 5.1% | 0.53 | 0.53 | – | −6.9% | – | 6.7 | 3.7 | 0.0 | 10.4 | – | – |
| 13w momentum | −2.1% | 5.1% | −0.40 | −0.50 | – | −12.5% | – | −7.2 | 0.4 | −1.2 | −8.0 | – | – |

- Every value variant lost money. Bonferroni ×12 p = 1.0 and the deflated Sharpe is
  ≤ 0.18 for all of them. **H1 is not supported; H0 stands.**
- Carry turned against the strategy in the holdout. US rates were above Canadian, and
  the value trades were mostly short USDCAD, so they paid the differential.
- Random-walk forecast test, holdout: MSPE ratio 0.996 at 4 weeks (CW p = 0.22) and
  1.012 at 13 weeks. No forecasting power.

## H0 test (h0_test.py): same-week vs lagged inputs vs random walk

Weekly, rolling 260-week fit on past data only:

| Forecast | Train | Validation | Holdout |
|---|---|---|---|
| (a) same-week driver changes: MSPE ratio / direction hit | **0.57 / 73%** | **0.61 / 72%** | **0.58 / 75%** |
| (b) last week's driver changes (tradeable) | 1.01 / 50% | 1.03 / 46% | 1.02 / 55% |

Clark-West p for (a) < 1e-7 in every period; for (b) ≥ 0.14 everywhere.

The fundamentals explain about 40% of each week's USDCAD move *as it happens*. Known one
week earlier, they explain nothing. This is the exact BoC SAN 2016-2 / Meese-Rogoff
pattern: **fair value explains, it does not forecast.**

## Today's read (2026-11-20)

USDCAD 1.4323 against a spec (b) fair value of 1.4166: gap +1.1%, z = **+0.92**. That
is below both entry thresholds, so **no trade**.

- **Gap origin:** spot-driven. Over the last 8 weeks spot rose 1.3% and fair value 0.6%
  (spot share 1.9).
- **Positioning:** neutral. Leveraged funds are net short CAD at 20% of open interest,
  but that is normal for the last 3 years (z = −0.02).
- **Trend:** fully up (13/26/52-week returns +4.0/+3.6/+1.6%).
- **Risk:** not risk-off (Baa−10y 1.61 vs 80th percentile 1.74).

If z crossed +1 next week:
- the unfiltered and GO variants would short USDCAD;
- the trend filter F2 would block it.

Given the holdout result, the honest read is "mildly CAD-cheap, not tradeable on this
signal".

Chart set for slides (step 5): **still outstanding.**
