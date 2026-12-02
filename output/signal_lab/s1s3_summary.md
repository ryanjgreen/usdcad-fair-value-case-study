> **Audit corrections (2026-11-26, notes/audit_response.md).**
> - **This S1 (trials 40-41) is SUPERSEDED.** Its refit used the first week of each block to estimate that block's parameters. The corrected version (trials 52-53, `s1_signal_checked`) gives IC 0.11/0.16/0.18 with t ≤ 3.3, not 0.16 at 4w with t 3.6.
> - The 2-week horizon used in the later gate was chosen after this table was seen (M2).
> - S1 also has a simpler competitor: the 2-week change in the raw gap (IC 0.12, t 2.5). S1 keeps t ≈ 2.3 controlling for it, so it isn't unique.
> - "Vol-scaling changes Sharpe by ≤ 0.05" is wrong for legacy S1 (0.09 → 0.01) and S2 12m (−0.31 → −0.41).

# signal_lab S1-S3: clean Dukascopy data, 2011-2022 (EXPLORATORY)

Run 2026-11-26. Rules were fixed before running (decisions.md #60-64).
- 12 strategy trials (#40-51), bringing the total to **51**, plus 6 IC tests.
- Execution at the next trading day's 17:00 NY open, at real bid/ask. Carry included.
- Stress case: +2bp per unit traded.
- 2023+ was not read.

## Headline

**One genuinely interesting signal (S1), but the fixed rules barely trade it. The other
two strategies fail.**

| | IC / result | Verdict |
|---|---|---|
| **S1 partial-cointegration fade** | **IC 0.11 / 0.16 / 0.16 at 1 / 2 / 4 weeks; Newey-West t 2.7 / 3.6 / 2.9; Holm p ≤ 0.008** | The signal predicts, but the strategy made only **4 trades** |
| S2 slow value (NEMO-shrunk beta) | IC 0.13 / 0.08 / 0.13 at 3 / 6 / 12 months, t ≤ 1.4, only 11-47 independent observations | Fails: Sharpe −0.30 / −0.32 |
| S3 value + momentum | Leg correlation −0.15 | The blend (0.16) is worse than value alone (0.44); momentum lost (−0.34) |

## S1: the mean-reverting part of the gap does predict, short term

- The Kalman-filtered AR(1) component of the fair-value gap (ρ ≈ 0.63, half-life under
  2 weeks) predicts the next 1-4 weeks of USDCAD in the expected, fading direction.
  - IC 0.11-0.16 over 568-571 weekly observations, Newey-West t up to 3.6.
  - It survives Holm across its 3 horizons.
- This fits Part B: only about 37% of the gap mean-reverts, and it does so fast. Fading
  *that* part, rather than the whole gap, is where the information is.
- **But the strategy as specified almost never trades.**
  - The z-score divides the filtered component by the model's theoretical (stationary)
    sd. The filter's estimate is much smaller than that (sd 0.0035 vs 0.0090), so z has
    an sd of only 0.34.
  - |z| ≥ 1 occurred in 1% of weeks: **4 trades in 12 years.** Sharpe 0.10, deflated
    Sharpe 0.03, which says nothing either way.
  - This is a scaling choice I fixed before running. Changing it now would be tuning,
    so it is reported as is.
- **Pre-registered follow-up** (run as trials 52-53, S1a and S1b; see followup_results.csv):
  - z = M_t ÷ trailing sd of the filtered M (so |z| ≥ 1 fires about 30% of the time); or
  - a continuous position proportional to −z.

  Both would be decided before running and judged on IC consistency across 2011-16 vs
  2017-22.
- **Caveat:** with 51 strategy trials and many tests across the project, a t of 3.6 is
  notable, not conclusive. It is also one signal family. The final-test window (2023+)
  is the only clean check.

## S2: slow value fails because it fights the 2011-16 trend

- With the spread beta shrunk halfway toward NEMO (median 0.038 → 0.029 per percentage
  point) and a 10-year window, the fair value said USD was rich in **81% of months**.
- USDCAD went from 0.99 to 1.35. The strategy was effectively short the whole time: −38%
  from spot moves, Sharpe −0.30 (6-month hold) and −0.32 (12-month hold), deflated
  Sharpe ≈ 0.
- **The IC is mildly positive (0.08-0.13) but insignificant.** There are only 11-47
  independent observations at 3-12 month horizons. The rank IC can be positive while
  P&L is negative because the strategy carries a large, persistent short bias. Twelve
  years is far too short to judge a 6-12 month value signal.

## S3: value + momentum

| Version | Sharpe | Max DD | Deflated Sharpe |
|---|---|---|---|
| Value leg (|z| ≥ 1, spec b) | 0.44 | −13% | 0.24 |
| Momentum leg (13w) | −0.34 | −38% | 0.00 |
| 50/50 equal-vol blend | 0.16 | −17% | 0.04 |
| Value leg, vol-scaled to 5% | 0.47 | −10% | 0.28 |

- The legs are negatively correlated (−0.15), as in Asness-Moskowitz-Pedersen. But
  momentum *lost* in USDCAD in 2011-22, so blending in half momentum dilutes value.
  Diversification can't fix a losing leg.
- The value leg on clean Dukascopy bid/ask (0.44) is close to the earlier weekly
  backtest on Fed noon rates (0.47 for 2011-22). That cross-checks the old engine.

## Vol-scaling (5% target, 20-day realised vol, leverage cap 3)

It barely changes Sharpe for any strategy (±0.05) but reduces drawdowns (e.g. value
−13% → −10%). Costs at the real spread are small for the weekly and monthly strategies.
The +2bp stress cuts Sharpe by 0.01-0.05.

## Files

output/signal_lab/s1s3_ic.csv, s1s3_strategies.csv, s1s3_extra.json, and trial0NN_daily.csv
(daily P&L per trial). Everything is logged in notes/lab_log.csv (trials 40-51, tests
T1-T6).
