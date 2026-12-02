"""
diagnostics.py: EXPLORATORY Part B, does the fair-value gap actually mean-revert? (spec b; not trading trials)

  1. Engle-Granger cointegration (constant, no trend) and ADF on the residual of the static
     regression log USDCAD ~ spread + log WTI + log EURUSD, weekly 2005-2024; repeated on
     rolling 260-week windows (every 13 weeks).
  2. Johansen trace test (constant, 1 lagged difference) as a check.
  3. Error-correction model: adjustment speed alpha -> half-life and 90% closure time;
     compared with NEMO (~4.5 years to close 90% of a gap).
  4. Partial cointegration (Clegg & Krauss): residual = AR(1) part + random walk (Kalman MLE);
     R2_mr = share of the residual's weekly variance that is mean-reverting.
The fresh final-test window (2025-01 onward) is never read.

Run:  .venv/bin/python diagnostics.py
"""

from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import statsmodels.api as sm
from statsmodels.tsa.stattools import adfuller, coint
from statsmodels.tsa.vector_ar.vecm import coint_johansen

import model

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "output"
FINAL_TEST_START = pd.Timestamp("2025-01-01")
DRIVERS = ["spread_2y", "log_wti", "log_eurusd"]
NEMO_90PCT_YEARS = 4.5


def partial_coint(e: pd.Series) -> dict:
    """e = M + R, M AR(1) (rho, s2_M), R random walk (s2_R). Clegg-Krauss R2_mr."""
    mod = sm.tsa.UnobservedComponents(e.values, level="llevel", autoregressive=1)
    res = mod.fit(disp=False, maxiter=500)
    p = dict(zip(mod.param_names, res.params))
    rho, s2m, s2r = p["ar.L1"], p["sigma2.ar"], p["sigma2.level"]
    r2 = 2 * s2m / (2 * s2m + (1 + rho) * s2r) if (2 * s2m + (1 + rho) * s2r) > 0 else np.nan
    return {"rho (AR part)": rho, "sigma2 mean-reverting": s2m, "sigma2 random walk": s2r,
            "R2_mr": r2, "AR-part half-life (weeks)": np.log(0.5) / np.log(rho) if 0 < rho < 1 else np.nan,
            "loglik": res.llf}


def main():
    df = model.load_data()
    df = df[df.index < FINAL_TEST_START]
    y, X = df["log_usdcad"], df[DRIVERS]
    assert df.index.max() < FINAL_TEST_START
    rows = []

    # 1. Static regression, Engle-Granger, ADF on residual (deterministic: constant, no trend)
    static = sm.OLS(y, sm.add_constant(X)).fit()
    e = static.resid
    eg_t, eg_p, eg_crit = coint(y, X, trend="c", autolag="aic")
    adf = adfuller(e, regression="c", autolag="AIC")
    rows.append({"test": "Engle-Granger (static, 2005-24, constant)", "stat": eg_t, "p": eg_p,
                 "5% crit": eg_crit[1], "note": f"betas: {static.params.round(3).to_dict()}"})
    rows.append({"test": "ADF on static residual (constant)", "stat": adf[0], "p": adf[1],
                 "5% crit": adf[4]["5%"], "note": "plain ADF p-values are too optimistic on an estimated residual; use EG"})

    # Rolling 260w windows every 13 weeks
    roll = []
    for i in range(260, len(df) + 1, 13):
        yy, XX = y.iloc[i - 260:i], X.iloc[i - 260:i]
        t, p, _ = coint(yy, XX, trend="c", autolag="aic")
        roll.append({"window end": df.index[i - 1], "EG stat": t, "EG p": p})
    roll = pd.DataFrame(roll)
    roll.to_csv(OUT / "diag_rolling_eg.csv", index=False)
    rows.append({"test": "Engle-Granger, rolling 260w windows (every 13w)", "stat": np.nan,
                 "p": roll["EG p"].median(), "5% crit": np.nan,
                 "note": f"{(roll['EG p'] < 0.05).mean() * 100:.0f}% of {len(roll)} windows reject no-cointegration at 5% (p shown = median)"})

    # 2. Johansen
    jo = coint_johansen(pd.concat([y, X], axis=1).values, det_order=0, k_ar_diff=1)
    for r in range(2):
        rows.append({"test": f"Johansen trace, H0: rank <= {r}", "stat": jo.lr1[r], "p": np.nan,
                     "5% crit": jo.cvt[r, 1], "note": "reject" if jo.lr1[r] > jo.cvt[r, 1] else "do not reject"})

    # 3. ECM on the static residual
    dy, dX = y.diff(), X.diff()
    ecm_X = pd.concat([e.shift(1).rename("ec_term"), dX, dy.shift(1).rename("dy_lag")], axis=1)
    ecm = sm.OLS(dy, sm.add_constant(ecm_X), missing="drop").fit(cov_type="HAC", cov_kwds={"maxlags": 4})
    a = ecm.params["ec_term"]
    hl = np.log(0.5) / np.log(1 + a) if -1 < a < 0 else np.inf
    c90 = np.log(0.1) / np.log(1 + a) if -1 < a < 0 else np.inf
    ecm_row = {"alpha (weekly)": a, "alpha t (NW)": ecm.tvalues["ec_term"], "half-life weeks": hl,
               "half-life years": hl / 52, "90% closure years": c90 / 52, "NEMO 90% closure years": NEMO_90PCT_YEARS}
    # Same on the rolling out-of-sample residual of spec (b), 2011-24
    spec = model.SPECS["b_260w"]
    fv, _ = model.fair_value(df, spec["drivers"], spec["window"])
    r_oos = fv["resid"].loc["2011":]
    ar = sm.OLS(r_oos.diff().dropna().values, sm.add_constant(r_oos.shift(1).dropna().values[: len(r_oos) - 1])).fit()
    a2 = ar.params[1]
    ecm_rows = pd.DataFrame([{"residual": "static EG residual 2005-24 (ECM)", **ecm_row},
                             {"residual": "rolling 260w out-of-sample residual 2011-24 (AR on level)",
                              "alpha (weekly)": a2, "alpha t (NW)": np.nan,
                              "half-life weeks": np.log(0.5) / np.log(1 + a2), "half-life years": np.log(0.5) / np.log(1 + a2) / 52,
                              "90% closure years": np.log(0.1) / np.log(1 + a2) / 52, "NEMO 90% closure years": NEMO_90PCT_YEARS}])

    # 4. Partial cointegration
    pc = pd.DataFrame([{"residual": "static EG residual 2005-24", **partial_coint(e)},
                       {"residual": "rolling 260w out-of-sample residual 2011-24", **partial_coint(r_oos)}])

    tests = pd.DataFrame(rows)
    tests.to_csv(OUT / "diag_tests.csv", index=False)
    ecm_rows.to_csv(OUT / "diag_ecm.csv", index=False)
    pc.to_csv(OUT / "diag_partial_coint.csv", index=False)

    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(11, 6.5), sharex=False)
    ax1.plot(e.index, 100 * e, color="#257de0", lw=1.0)
    ax1.axhline(0, color="#191919", lw=0.6)
    ax1.set_title("Static cointegrating residual, log points × 100 (2005-24)", fontsize=10, loc="left")
    ax2.plot(roll["window end"], roll["EG p"], color="#f47230", lw=1.2, marker="o", ms=3)
    ax2.axhline(0.05, color="#666666", ls="--", lw=0.8)
    ax2.set_title("Engle-Granger p-value, rolling 260-week windows (below dashed line = cointegrated at 5%)",
                  fontsize=10, loc="left")
    for ax in (ax1, ax2):
        ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    fig.savefig(OUT / "diag_cointegration.png", dpi=130)
    plt.close(fig)

    pd.set_option("display.width", 250, "display.max_colwidth", 120, "display.precision", 3)
    print(tests.to_string(index=False), "\n")
    print(ecm_rows.to_string(index=False), "\n")
    print(pc.to_string(index=False))


if __name__ == "__main__":
    main()
