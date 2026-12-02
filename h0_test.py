"""
h0_test.py: "fair value explains but does not forecast" (H0), BoC SAN 2016-2 design.

Weekly change in log USDCAD, three forecasts for week t:
  (a) REALIZED: b_hat . (change in drivers during week t)   <- uses same-week data, NOT tradeable
  (b) LAGGED:   b_hat . (change in drivers during week t-1) <- tradeable
  (c) RANDOM WALK: 0 (no change)

Drivers: US-CA 2y spread, log WTI, log EURUSD (spec b). b_hat comes from a rolling
260-week OLS (no intercept, so the random walk is nested) on weeks t-260..t-1 only.

Scored against the random walk with the MSPE ratio, the Clark-West (2007) test and the
directional hit rate, for train / validation / holdout.

Run:  .venv/bin/python h0_test.py
"""

from pathlib import Path

import numpy as np
import pandas as pd
import statsmodels.api as sm

import model

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "output"
WINDOW = 260
DRIVERS = ["spread_2y", "log_wti", "log_eurusd"]
PERIODS = {"train 2011-16": ("2011-01-01", "2016-12-31"),
           "validate 2017-22": ("2017-01-01", "2022-12-31"),
           "holdout 2023-26": ("2023-01-01", "2026-12-31"),
           "all 2011-26": ("2011-01-01", "2026-12-31")}


def rolling_forecast(y: pd.Series, X: pd.DataFrame) -> pd.Series:
    """Forecast y_t = X_t . b, with b fitted on the previous WINDOW weeks (no intercept)."""
    fc = pd.Series(np.nan, index=y.index)
    for i in range(WINDOW, len(y)):
        yw, Xw = y.iloc[i - WINDOW:i], X.iloc[i - WINDOW:i]
        ok = yw.notna() & Xw.notna().all(axis=1)
        if ok.sum() < WINDOW // 2 or X.iloc[i].isna().any():
            continue
        b = np.linalg.lstsq(Xw[ok].values, yw[ok].values, rcond=None)[0]
        fc.iloc[i] = float(X.iloc[i].values @ b)
    return fc


def score(y, f, name, period):
    d = pd.DataFrame({"y": y, "f": f}).dropna()
    e_rw, e_m = d["y"] ** 2, (d["y"] - d["f"]) ** 2
    cw = e_rw - (e_m - d["f"] ** 2)
    fit = sm.OLS(cw.values, np.ones(len(cw))).fit(cov_type="HAC", cov_kwds={"maxlags": 1})
    t = float(fit.tvalues[0])
    return {"forecast": name, "period": period, "weeks": len(d),
            "MSPE / random walk": e_m.mean() / e_rw.mean(),
            "Clark-West t": t,
            "CW p (one-sided)": float(fit.pvalues[0] / 2 if t > 0 else 1 - fit.pvalues[0] / 2),
            "direction hit %": 100 * (np.sign(d["f"]) == np.sign(d["y"])).mean()}


def main():
    df = model.load_data()
    dy = 100 * df["log_usdcad"].diff()                      # weekly % change in USDCAD
    dX = df[DRIVERS].diff()
    fc_real = rolling_forecast(dy, dX)                      # same-week driver changes
    fc_lag = rolling_forecast(dy, dX.shift(1))              # last week's driver changes

    rows = []
    for p, (a, b) in PERIODS.items():
        rows.append(score(dy.loc[a:b], fc_real.loc[a:b], "(a) realized, same-week inputs", p))
        rows.append(score(dy.loc[a:b], fc_lag.loc[a:b], "(b) lagged inputs (tradeable)", p))
    res = pd.DataFrame(rows)
    res.to_csv(OUT / "h0_test.csv", index=False)
    pd.set_option("display.width", 200, "display.precision", 3)
    print("Random walk = 1.00 MSPE, 50% direction. Ratio < 1 and CW p < 0.05 = beats the random walk.\n")
    print(res.to_string(index=False))


if __name__ == "__main__":
    main()
