# Data validation: Dukascopy hourly bid/ask, 9 FX pairs, 2011-2022 (2026-11-26)

**Source:** Dukascopy hourly bid and ask via dukascopy-python, for USDCAD, AUDUSD, NZDUSD,
USDNOK, EURUSD, USDJPY, GBPUSD, USDCHF and USDSEK.

- Daily bars close at 17:00 New York; hourly bars are kept too.
- Only 2011-2022 was built or validated. **2023+ is locked:** downloaded, but not built.
- 1-minute data was dropped: the Dukascopy 1-minute datafeed for 2011 was timing out, and
  no result uses minute data (the minute engine has since been removed from the code).

## Coverage

All 9 pairs downloaded with 0 failures.

| | All pairs |
|---|---|
| Trading days | 3,122-3,126 |
| Live hours | about 74,800 |
| Days with under 18 hours | 8-11 (holidays) |
| Weekend and holiday filler hours (flat, zero volume) | about 7,600-8,200, flagged and excluded |
| Crossed hours (ask < bid) | 1 (EURUSD) |
| Flagged days total | 10-15 per pair (short days, big jumps, 6× ADR ranges) |

Flagged days are listed in output/validation_flagged_days.csv. They are kept, not dropped.

## USDCAD against independent sources (2011-2022)

| Comparison | Median abs diff | 95th pct | Max | Days > 20 pips |
|---|---|---|---|---|
| FRED DEXCAUS (noon NY) vs Dukascopy at 12:00 NY | **0.8 pips** | 2.6 | 41 | 1 |
| IB IDEALPRO midpoint close vs Dukascopy 17:00 close | **0.4 pips** | 2.9 | 25 | 2 |
| BoC daily average (2017+) vs Dukascopy mean 09-17 NY | 4.7 pips | 16 | 95 | 31 (method difference: BoC averages through the day) |
| **Yahoo CAD=X close vs Dukascopy 17:00 close** | **32 pips** | 118 | 279 | 2,083 (1,032 days > 50 pips) |
| Yahoo CAD=X open vs Dukascopy 17:00 open | 5 pips | 20 | 104 | 158 |

**Spread:** about 1.1 pips for most of the day. It widens to about 3 pips at 16:00-17:00
New York (the daily rollover), with a 90th percentile of about 8 pips.

## What this means

- **The Dukascopy data is clean.** It matches the Fed noon rate and IB's own feed to
  under a pip on a typical day.
- **The Yahoo daily close is not a 17:00 NY close.** It sits a median 32 pips away from
  it. Part A's exhaustion signals, which depend on daily closes, ran on badly timed
  prices.
- Correction to the earlier diagnosis: on clean data the gap between the open and the
  previous close is 0.3 pips; on Yahoo it is 32 pips. The problem is mainly Yahoo's
  close, not its open.

## Interactive Brokers (daily, data requests only)

- **Fetched:** EWC, SPY, UUP, FXC, HYG, USO, XLE, GLD and VIX (2006/07+), CPER (2011-11+),
  and USDCAD IDEALPRO midpoint.
- **Short history on IB:** IEF from 2017, TLT from 2016. Yahoo IEF is the fallback.
- **6C continuous futures:** flat, zero-volume placeholder bars until 2023-07, so not
  usable for 2011-22.
- **DX futures:** history only from 2023-12, so not fetched.
