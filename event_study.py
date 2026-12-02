"""
event_study.py: EXPLORATORY TEST 1, event-surprise drift (2011-2024 only).

On each macro event day t (BoC, FOMC, US CPI, US payrolls, Canada CPI, Canada LFS):
  surprise = change in the US-CA 2y spread on day t (bp, end-of-day yields).
  + = US yields up relative to Canada = should push USDCAD up.

Does USDCAD keep moving in the surprise direction AFTER the event-day close?
  * Start price = the first DEXCAUS noon print AFTER day t (t+1). This is after the
    end-of-day yields that define the surprise, so the test is tradeable.
  * Drift over k = 1, 3, 5, 10 business days from that start.

Two statistics per event type and horizon:
  (1) slope: drift (bp of USDCAD) per 1bp of spread surprise, OLS with Newey-West s.e.
  (2) signed drift: mean of sign(surprise) x drift (bp); its t-stat tests "keeps moving
      in the surprise direction".
Holm adjustment across all (event type x horizon) signed-drift tests.

The fresh final-test window (2025-01 onward) is never read: FINAL_TEST_START cap.

Run:  .venv/bin/python event_study.py
"""

from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import numpy as np
import pandas as pd
import statsmodels.api as sm

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "output"
FINAL_TEST_START = pd.Timestamp("2025-01-01")    # final-test window: never read (the final test was never run)
START = pd.Timestamp("2011-01-01")
HORIZONS = [1, 3, 5, 10]
US_EVENTS = {"fomc", "us_cpi", "us_payrolls"}


def holm(p: pd.Series) -> pd.Series:
    s = p.sort_values()
    m = len(s)
    adj = np.minimum(np.maximum.accumulate([(m - i) * v for i, v in enumerate(s.values)]), 1)
    return pd.Series(adj, index=s.index).reindex(p.index)


def load():
    ev = pd.read_csv(ROOT / "data" / "event_days.csv", parse_dates=["date"])
    px = pd.read_csv(ROOT / "data" / "raw" / "fred_usdcad.csv", index_col=0, parse_dates=True)["usdcad"]
    px = px[px.index < FINAL_TEST_START]
    ev = ev[(ev["date"] >= START) & (ev["date"] < FINAL_TEST_START)].copy()
    logp = np.log(px)
    for k in HORIZONS:
        out = []
        for d in ev["date"]:
            i = px.index.searchsorted(d, side="right")          # first print after day t
            j = i + k
            out.append(10000 * (logp.iloc[j] - logp.iloc[i]) if j < len(px) else np.nan)
        ev[f"drift_{k}d_bp"] = out
    # Context only: the move from the noon print BEFORE the event day to the start price.
    ev["reaction_bp"] = [10000 * (logp.iloc[px.index.searchsorted(d, side="right")] -
                                  logp.iloc[px.index.searchsorted(d, side="left") - 1]) for d in ev["date"]]
    assert ev["date"].max() < FINAL_TEST_START
    return ev


def test(group: pd.DataFrame, k: int) -> dict:
    g = group.dropna(subset=[f"drift_{k}d_bp"])
    g = g[g["d_spread_bp"] != 0]
    y, x = g[f"drift_{k}d_bp"].values, g["d_spread_bp"].values
    lags = 1
    slope = sm.OLS(y, sm.add_constant(x)).fit(cov_type="HAC", cov_kwds={"maxlags": lags})
    signed = np.sign(x) * y
    sd = sm.OLS(signed, np.ones(len(signed))).fit(cov_type="HAC", cov_kwds={"maxlags": lags})
    return {"n": len(g),
            "slope bp per bp": slope.params[1], "slope t": slope.tvalues[1],
            "signed drift bp": sd.params[0], "signed t": sd.tvalues[0], "signed p": sd.pvalues[0],
            "% in surprise direction": 100 * (signed > 0).mean()}


def main():
    ev = load()
    groups = {k: g for k, g in ev.groupby("event")}
    # "All events": one row per date (US payrolls and Canada LFS often share a day;
    # the spread change on that day is a single surprise).
    groups["ALL (unique days)"] = ev.drop_duplicates("date")
    groups["US events (unique days)"] = ev[ev["event"].isin(US_EVENTS)].drop_duplicates("date")
    groups["CA events (unique days)"] = ev[~ev["event"].isin(US_EVENTS)].drop_duplicates("date")

    rows = []
    for name, g in groups.items():
        react = sm.OLS(g["reaction_bp"].values, sm.add_constant(g["d_spread_bp"].values)).fit()
        for k in HORIZONS:
            rows.append({"event": name, "horizon (days after)": k, **test(g, k),
                         "event-day reaction slope": react.params[1]})
    res = pd.DataFrame(rows)
    # Holm across the 6 single event types x 4 horizons (the pooled rows overlap them).
    single = ~res["event"].str.contains("unique")
    res.loc[single, "Holm p (24 tests)"] = holm(res.loc[single, "signed p"]).values
    res.to_csv(OUT / "ex_event_study.csv", index=False)
    ev.to_csv(OUT / "ex_event_study_events.csv", index=False)

    pd.set_option("display.width", 220, "display.precision", 2)
    print(f"Events {ev['date'].min().date()} -> {ev['date'].max().date()}: {ev['event'].value_counts().to_dict()}\n")
    sizes = ev.groupby("event")["d_spread_bp"].agg(lambda s: s.abs().mean()).round(2)
    print("Mean |spread surprise| bp by event:", sizes.to_dict(), "\n")
    print(res.to_string(index=False))


if __name__ == "__main__":
    main()
