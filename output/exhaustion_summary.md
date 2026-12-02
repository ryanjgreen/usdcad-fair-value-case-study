> **Audit corrections (2026-11-26, notes/audit_response.md).** Trial results are unchanged; these are limitations (M8).
> - The EMA exit triggers on a close and fills at that same close (optimistic).
> - After an open gaps through the target, a breakeven stop can't fire later that bar.
> - Daily OHLC can't order target and stop touches within a bar.
> - "1% risk" applies only at the ideal stop: a 0.8-pip stop meant 128.7× exposure and −6.15R.

# Part A: range-regime exhaustion strategy, daily USDCAD 2011-2024 (EXPLORATORY)

Run 2026-11-26 with exhaustion.py. Every rule was fixed before the first run
(notes/decisions.md #44) and nothing was changed after seeing results. These are
16 strategy trials (#16-31). **The 2025-26 final-test window was not read.**

## Bottom line

**No edge.**
- **TD-9 on its own loses heavily:** −1.3R per trade, −36R over 27 trades. Even before
  costs it is −0.5R per trade.
- **The filters help, but only by throwing away most trades.** The best variant is
  TD-9 + range regime + fair-value sign: 7 trades in 14 years, +0.7R per trade,
  Sharpe 0.19, deflated Sharpe 0.05 (31 trials counted).
  - Its entire profit is one trade in July 2011 (+9.6R). Since then it has lost about
    6.5R.
- **RSI divergence almost never trades.** 54 of 57 signals were skipped because the
  stop is too wide. Its 3 trades all lost.
- **Buy-and-hold USDCAD was better than every variant** over the same years: Sharpe
  0.35, against −0.72 to 0.19 for the variants.

## What the strategy does

| Step | Rule (all fixed in advance) |
|---|---|
| Triggers | (a) TD Sequential perfected setup 9; (b) RSI(15) on OHLC4, price/RSI divergence with pivots 20-60 bars apart (5-bar pivots, confirmed 5 bars later) |
| Filters | Range regime: ADX(14) < 20. Fair value (spec b): sell only if z > 0, buy only if z < 0 |
| Entry | Next day's open. Stop 3 pips beyond the setup extreme. **Skip if the stop is wider than 0.5 × ADR(20)** |
| Exits | Stop. At +2 ADR: trim 50% and move the stop to breakeven, then trail the rest with EMA(12) on closes. Exit at the next open on any opposite raw signal |
| Sizing | 1% of capital at risk per trade (1R). Costs 2bp per fill (5bp stress); 3m T-bill carry |

## Results (2011-2024)

| Variant | Trades | Skipped (>0.5 ADR) | Win % | Avg win R | Avg loss R | **Expectancy R** | Before costs | Total R | Largest R | Ann. ret | Sharpe | @5bp | Max DD | DSR |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| TD9 alone, trim | 27 | 34 | 7% | 5.8 | −1.9 | **−1.34** | −0.57 | −36.2 | 9.6 | −2.5% | −0.72 | −1.33 | −50% | 0.00 |
| TD9 alone, no trim | 27 | 34 | 4% | 13.4 | −1.8 | −1.27 | −0.50 | −34.4 | 13.4 | −2.4% | −0.58 | −1.11 | −52% | 0.00 |
| TD9 + range, trim | 13 | 17 | 15% | 5.8 | −1.3 | −0.23 | +0.07 | −2.9 | 9.6 | −0.2% | −0.10 | −0.30 | −17% | 0.00 |
| TD9 + range, no trim | 13 | 17 | 8% | 13.4 | −1.2 | −0.09 | +0.21 | −1.2 | 13.4 | −0.1% | −0.03 | −0.16 | −19% | 0.01 |
| TD9 + FV, trim | 15 | 20 | 13% | 5.8 | −1.7 | −0.66 | −0.07 | −9.9 | 9.6 | −0.7% | −0.26 | −0.61 | −24% | 0.00 |
| TD9 + FV, no trim | 15 | 20 | 7% | 13.4 | −1.5 | −0.54 | +0.05 | −8.2 | 13.4 | −0.6% | −0.17 | −0.44 | −26% | 0.00 |
| **TD9 + both, trim** | 7 | 10 | 29% | 5.8 | −1.3 | **+0.71** | +0.99 | +4.9 | 9.6 | +0.3% | **0.19** | 0.08 | −9% | 0.05 |
| TD9 + both, no trim | 7 | 10 | 14% | 13.4 | −1.1 | +0.95 | +1.24 | +6.7 | 13.4 | +0.5% | 0.17 | 0.10 | −11% | 0.04 |
| RSI div alone (trim = no trim) | 3 | 54 | 0% | – | −1.4 | −1.41 | −1.00 | −4.2 | −1.2 | −0.3% | −0.45 | −0.65 | −4% | 0.00 |
| RSI div + range / + FV / + both | 1 | 31 / 32 / 19 | 0% | – | −1.7 | −1.65 | −1.00 | −1.7 | −1.7 | −0.1% | −0.26 | −0.42 | −2% | 0.00 |
| *Buy & hold USDCAD (weekly)* | | | | | | | | | | +2.5% | 0.35 | | −19% | |
| *13w momentum (weekly)* | | | | | | | | | | −1.6% | −0.22 | | −35% | |

**R distribution, TD9 alone with trim:** 25 trades at −1R or worse, 1 trade at +1 to
+2R, 1 trade above +3R. Every TD-9 variant has the same shape: a string of full stop-outs
and one or two big winners. Only 7-29% of trades ever reach the +2 ADR target.

## Why it fails

1. **Exhaustion signals in USDCAD don't reverse often enough.** Most TD-9 trades are
   stopped out on the entry day or the next. Before costs, the unfiltered signal loses
   half an R per trade.
2. **Tight stops make costs huge in R terms.** Risking 1% with a stop of a few pips
   means very large notional, so 2bp per fill becomes 1R or more. 15% of unfiltered TD-9
   trades had stops under 5 pips; the worst cost 6R on a 0.8-pip stop. The rules set no
   minimum stop. Adding one now would be tuning after the fact, so it's noted, not done.
3. **The 0.5 × ADR filter and the RSI design don't fit together.** A divergence is only
   confirmed 5 bars after its pivot, by which time price has usually moved well away
   from the pivot extreme where the stop goes. So 95% of RSI signals fail the stop-width
   test.
4. **The filters work in the right direction, on too few trades to prove anything.**
   - The range regime and fair-value sign each improve expectancy. With both, the
     before-cost expectancy is about +1R per trade.
   - But that's 7 trades, and the profit is one 2011 trade.
   - With 31 strategies tried so far, a deflated Sharpe of 0.05 means no evidence of
     skill.

## Regime splits (report only, not trials)

Expectancy per trade for unfiltered TD-9 (trim), split by the state at entry:

| Split | Above median / yes | Below / no |
|---|---|---|
| Realised vol (20d vs trailing 252d median) | −0.66R (10 trades) | −1.74R (17) |
| MOVE (vs trailing 252d median) | −1.95R (11) | −0.92R (16) |
| ADX < 20 (range regime) | −0.23R (13) | −2.37R (14) |

- **Volatility.** Reversion does a little better in high realised volatility, in line
  with Reitz (2006), but it is still negative.
- **Rates volatility.** High MOVE (bond-market stress) is the worst environment.
- **Range regime.** The ADX filter clearly separates bad from very bad.
- **Caveat:** these are 10-17 trades per cell.

## Data caveat (important)

The daily OHLC comes from **Yahoo (CAD=X via yfinance)**. Stooq, the requested source,
now blocks automated downloads.
- Yahoo's daily *open* sits a median 32 pips from the previous close, about half a
  typical day's range. In a 24-hour FX market these should be within a pip or two.
- So "enter at the next open" and the intraday stop and target checks run on noisy
  prices. This probably explains some of the 1-2 pip stops.
- The conclusion (no edge) is unlikely to flip, but the trade-level numbers shouldn't
  be trusted to the pip.

## Next steps (not done)

- **Intraday data.** Rebuild with Dukascopy 1-minute data, so entries, stops and targets
  are filled at real prices. This was deliberately not built this round.
- **Possible pre-registered changes for a future round,** each a new trial:
  - a minimum stop of, say, 0.25 × ADR;
  - RSI-divergence stops anchored at the confirmation bar instead of the pivot.

Files: exh_results.csv, exh_trades.csv, exh_skipped.csv, exh_regime_splits.csv,
exh_benchmarks.csv, exh_equity_R.png, exh_sample_trades.png.

The sample chart period (2018-19) was fixed in advance. It contains only one TD-9 trade
(stopped out the same day) and no RSI trades, which is itself a picture of how rarely
these setups trade.
