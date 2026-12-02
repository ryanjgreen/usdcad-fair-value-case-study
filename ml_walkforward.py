"""
ml_walkforward.py: EXPLORATORY TEST 2, weekly walk-forward prediction of USDCAD (2011-2024).

Each Friday t, using only data published by Friday close, predict the next week's
USDCAD move (execution at the next business day's DEXCAUS noon rate, held one week,
exactly as in backtest.py). Position = +1 / -1 by the predicted sign; P&L includes
2bp per trade and 3m T-bill carry.

Models (fixed hyper-parameters, no tuning):
  logistic regression (direction), ridge regression (return), small gradient-boosted trees (direction).
Walk-forward: refit every 13 weeks on an EXPANDING window of all weeks whose outcome was
already known (target week ended before the refit Friday). Predictions start once 104
training weeks exist.

The fresh final-test window (2025-01 onward) is never read (FINAL_TEST_START cap).

Runs (each is a separate set of trials, see notes/hypotheses.md):
  v1   original 17 features; logistic, ridge, GBT                       (trials 13-15)
  wf2  + relative equity (^GSPC - ^GSPTSE, 4w); + RSZ forecast combination (trials 32-35)
  wf3  wf2 with daily copper (HG=F), ^GSPC for demand/supply splits, + MOVE level/change (trials 36-39)

Run:  .venv/bin/python ml_walkforward.py [v1|wf2|wf3]
"""

import sys

from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import numpy as np
import pandas as pd
import statsmodels.api as sm
from scipy.stats import binomtest
from sklearn.ensemble import GradientBoostingClassifier
from sklearn.linear_model import LogisticRegression, Ridge
from sklearn.preprocessing import StandardScaler

import backtest

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "output"
FINAL_TEST_START = pd.Timestamp("2025-01-01")
REFIT_EVERY = 13
MIN_TRAIN = 104
COST, COST_STRESS = 0.0002, 0.0005
US_EVENTS = {"fomc", "us_cpi", "us_payrolls"}
PERIODS = {"2013-16": ("2013-01-01", "2016-12-31"),
           "2017-22": ("2017-01-01", "2022-12-31"),
           "2023-24 (orig. holdout, seen)": ("2023-01-01", "2024-12-31"),
           "ALL 2013-24": ("2013-01-01", "2024-12-31")}
N_PRIOR_TRIALS = {"v1": 12, "wf2": 31, "wf3": 35}   # strategy trials run before each walk-forward version


# ---------------------------------------------------------------------------
# Features (all known by Friday close of week t)
# ---------------------------------------------------------------------------
def build_features(index: pd.DatetimeIndex, version: str = "v1") -> pd.DataFrame:
    w = pd.read_csv(ROOT / "data" / "panel_weekly.csv", index_col=0, parse_dates=True)
    w = w[w.index < FINAL_TEST_START]
    m = pd.read_csv(ROOT / "data" / "panel_monthly.csv", index_col=0, parse_dates=True)   # reference-month stamps
    ev = pd.read_csv(ROOT / "data" / "event_days.csv", parse_dates=["date"])
    ev = ev[ev["date"] < FINAL_TEST_START]
    f = pd.DataFrame(index=w.index)

    # Rate surprises in the past week: sum of event-day US-CA 2y spread changes (bp).
    ev_day = ev.drop_duplicates(["date", "event"])
    for name, sel in [("us", ev_day["event"].isin(US_EVENTS)), ("ca", ~ev_day["event"].isin(US_EVENTS))]:
        daily = ev_day[sel].drop_duplicates("date").set_index("date")["d_spread_bp"]
        f[f"surprise_{name}_1w"] = [daily[(daily.index > t - pd.Timedelta(days=7)) & (daily.index <= t)].sum()
                                    for t in f.index]

    spread = 100 * (w["us_2y"] - w["ca_2y"])
    f["d_spread_4w"] = spread.diff(4)
    f["d_spread_13w"] = spread.diff(13)
    for name, col in [("eurusd", "eurusd"), ("usdjpy", "usdjpy")]:
        lx = np.log(w[col])
        f[f"{name}_mom_4w"] = lx.diff(4)
        f[f"{name}_mom_13w"] = lx.diff(13)

    # Oil split into "demand" weeks (oil and equities move the same way) vs "supply" weeks.
    # v1/wf2 use NASDAQ as the equity proxy; wf3 uses the S&P 500 (^GSPC).
    eq_col = "gspc" if version == "wf3" else "nasdaq"
    oil_r, eq_r = np.log(w["wti"]).diff(), np.log(w[eq_col]).diff()
    same = np.sign(oil_r) == np.sign(eq_r)
    f["oil_demand_4w"] = oil_r.where(same, 0).rolling(4).sum()
    f["oil_supply_4w"] = oil_r.where(~same, 0).rolling(4).sum()

    if version == "wf3":
        # Daily COMEX copper (HG=F): 4-week split like oil.
        cu_w = np.log(w["copper_d"]).diff()
        same_c = np.sign(cu_w) == np.sign(eq_r)
        f["cu_demand_4w"] = cu_w.where(same_c, 0).rolling(4).sum()
        f["cu_supply_4w"] = cu_w.where(~same_c, 0).rolling(4).sum()
    else:
        # Copper is monthly (IMF): split by the sign of that month's equity return, then lag one
        # month to its release before using it.
        cu_r = np.log(m["copper"]).diff()
        eq_m = np.log(m["nasdaq"]).diff()
        same_m = np.sign(cu_r) == np.sign(eq_m)
        cu = pd.DataFrame({"cu_demand_1m": cu_r.where(same_m, 0), "cu_supply_1m": cu_r.where(~same_m, 0)})
        cu.index = cu.index + pd.offsets.MonthEnd(1)                   # usable from end of next month
        f = f.join(cu.reindex(f.index, method="ffill"))

    f["baa10y"] = w["baa10y"]
    f["d_baa10y_4w"] = w["baa10y"].diff(4)
    # TPU and Canada EPU are already release-lagged in panel_weekly (1 month).
    f["tpu_chg_3m"] = np.log(w["tpu"]).diff(13)
    f["epu_ca_chg_3m"] = np.log(w["ca_epu"]).diff(13)
    if version in ("wf2", "wf3"):
        # Hau-Rey: US equities outperforming Canada (local currency) -> USD weaker (expected sign -).
        f["rel_eq_4w"] = np.log(w["gspc"]).diff(4) - np.log(w["gsptse"]).diff(4)
    if version == "wf3":
        f["move_level"] = w["move"]
        f["move_chg_4w"] = w["move"].diff(4)
    return f.reindex(index)


# ---------------------------------------------------------------------------
# Walk-forward
# ---------------------------------------------------------------------------
def models(version: str = "v1"):
    m = {
        "logistic": ("clf", lambda: LogisticRegression(C=1.0, max_iter=1000)),
        "ridge": ("reg", lambda: Ridge(alpha=10.0)),
        "gbt": ("clf", lambda: GradientBoostingClassifier(n_estimators=100, max_depth=2, learning_rate=0.05,
                                                          subsample=0.8, random_state=0)),
    }
    if version in ("wf2", "wf3"):
        m["combo"] = ("combo", None)       # Rapach-Strauss-Zhou: mean of univariate OLS forecasts
    return m


def walk_forward(X: pd.DataFrame, y: pd.Series, version: str = "v1"):
    preds = {k: pd.Series(np.nan, index=X.index) for k in models(version)}
    importances = {k: [] for k in models(version)}
    idx = X.index
    for start in range(MIN_TRAIN + 1, len(idx), REFIT_EVERY):
        # Train on weeks whose outcome had finished before refit Friday idx[start]:
        # week t's return ends at the execution after Friday t+1, so require t <= start-2.
        tr = slice(0, start - 1)
        Xtr, ytr = X.iloc[tr], y.iloc[tr]
        ok = Xtr.notna().all(axis=1) & ytr.notna()
        Xtr, ytr = Xtr[ok], ytr[ok]
        if len(Xtr) < MIN_TRAIN:
            continue
        sc = StandardScaler().fit(Xtr)
        te = slice(start, min(start + REFIT_EVERY, len(idx)))
        Xte = X.iloc[te]
        okte = Xte.notna().all(axis=1)
        for name, (kind, make) in models(version).items():
            if kind == "combo":
                # One OLS (with intercept) per feature on raw values; average the forecasts.
                slopes, fc = {}, np.zeros(okte.sum())
                for col in X.columns:
                    b = np.polyfit(Xtr[col].values, ytr.values, 1)
                    slopes[col] = b[0] * Xtr[col].std()            # effect of a 1-sd move
                    if okte.any():
                        fc += np.polyval(b, Xte.loc[okte, col].values) / X.shape[1]
                if okte.any():
                    preds[name].loc[Xte.index[okte]] = fc
                importances[name].append(pd.Series(slopes, name=idx[start]))
                continue
            mdl = make()
            if kind == "clf":
                mdl.fit(sc.transform(Xtr), (ytr > 0).astype(int))
                if okte.any():
                    p = mdl.predict_proba(sc.transform(Xte[okte]))[:, 1] - 0.5     # >0 = long USDCAD
                    preds[name].loc[Xte.index[okte]] = p
            else:
                mdl.fit(sc.transform(Xtr), ytr)
                if okte.any():
                    preds[name].loc[Xte.index[okte]] = mdl.predict(sc.transform(Xte[okte]))
            imp = mdl.feature_importances_ if name == "gbt" else np.ravel(mdl.coef_)
            importances[name].append(pd.Series(imp, index=X.columns, name=idx[start]))
    return preds, {k: pd.DataFrame(v) for k, v in importances.items()}


# ---------------------------------------------------------------------------
# Evaluation
# ---------------------------------------------------------------------------
def pnl(pos: pd.Series, sig: pd.DataFrame) -> pd.DataFrame:
    pos = pos.fillna(0)
    trades = pos.diff().abs().fillna(pos.abs())
    out = pd.DataFrame({"pos": pos, "spot": pos * sig["spot_ret"], "carry": pos * sig["carry_ret"],
                        "cost": trades * COST})
    out["net"] = out["spot"] + out["carry"] - out["cost"]
    out["net_stress"] = out["spot"] + out["carry"] - trades * COST_STRESS
    return out


def evaluate(name, pred, w, sig, y, a, b):
    s = w.loc[a:b]
    live = pred.loc[a:b].notna() if pred is not None else pd.Series(True, index=s.index)
    s = s[live.reindex(s.index, fill_value=False)]
    vol = s["net"].std() * np.sqrt(52)
    r = {"model": name, "weeks": len(s),
         "ann return %": 100 * s["net"].mean() * 52, "ann vol %": 100 * vol,
         "Sharpe": s["net"].mean() * 52 / vol if vol > 0 else np.nan,
         "Sharpe @5bp": s["net_stress"].mean() * 52 / vol if vol > 0 else np.nan,
         "NW p": backtest.nw_pvalue(s["net"]),
         "max DD %": 100 * backtest.max_drawdown(s["net"]),
         "spot %": 100 * s["spot"].sum(), "carry %": 100 * s["carry"].sum(), "costs %": -100 * s["cost"].sum()}
    if pred is not None:
        p = pred.loc[s.index]
        yy = y.loc[s.index]
        r["hit rate %"] = 100 * (np.sign(p) == np.sign(yy)).mean()
        r["hit p (binomial)"] = binomtest(int((np.sign(p) == np.sign(yy)).sum()), len(p), 0.5).pvalue
        r["% weeks long"] = 100 * (p > 0).mean()
    return r


def clark_west_ridge(pred, y, a, b):
    d = pd.DataFrame({"y": y, "f": pred}).loc[a:b].dropna()
    e_rw, e_m = d["y"] ** 2, (d["y"] - d["f"]) ** 2
    cw = e_rw - (e_m - d["f"] ** 2)
    fit = sm.OLS(cw.values, np.ones(len(cw))).fit(cov_type="HAC", cov_kwds={"maxlags": 1})
    return e_m.mean() / e_rw.mean(), float(fit.tvalues[0])


def prior_trial_sharpes(version: str) -> pd.Series:
    """Annualised Sharpes of every strategy trial run before this walk-forward version."""
    bt = pd.read_csv(OUT / "bt_results.csv")
    parts = [bt[(bt["period"] == "combined 2011-22") & ~bt["variant"].str.startswith("BENCH")]["Sharpe"]]
    if version != "v1":
        ml = pd.read_csv(OUT / "ex_ml_results.csv")
        parts.append(ml[(ml["period"] == "ALL 2013-24") & ml["model"].isin(["logistic", "ridge", "gbt"])]["Sharpe"])
        parts.append(pd.read_csv(OUT / "exh_results.csv")["Sharpe"])
    if version == "wf3":
        w2 = pd.read_csv(OUT / "ex_ml_wf2_results.csv")
        parts.append(w2[(w2["period"] == "ALL 2013-24") & ~w2["model"].str.startswith("BENCH")]["Sharpe"])
    return pd.concat(parts, ignore_index=True)


def main(version: str = "v1"):
    tag = "ex_ml" if version == "v1" else f"ex_ml_{version}"
    backtest.HARD_END = pd.Timestamp("2024-12-31")          # nothing from the final-test window
    sig, df, fv, coefs = backtest.load_inputs()
    assert sig["next_exec_date"].max() < FINAL_TEST_START
    X = build_features(sig.index, version)
    X["fv_z"] = sig["z"]
    y = sig["spot_ret"]                                     # next-week USDCAD log return (exec to exec)
    print(f"weeks {X.index[0].date()} -> {X.index[-1].date()}, features {X.shape[1]}: {list(X.columns)}")
    print("feature coverage (non-missing weeks):", X.notna().sum().min(), "-", X.notna().sum().max(), "\n")

    preds, imps = walk_forward(X, y, version)

    # Weekly P&L per model and benchmarks.
    weekly = {k: pnl(np.sign(p), sig) for k, p in preds.items()}
    bench = backtest.run_benchmarks(sig)
    rows, cw_rows = [], []
    for per, (a, b) in PERIODS.items():
        for k, p in preds.items():
            rows.append({"period": per, **evaluate(k, p, weekly[k], sig, y, a, b)})
        live = preds["ridge"].loc[a:b].dropna().index
        for k, bw in bench.items():
            rows.append({"period": per, **evaluate("BENCH " + k, None, bw.loc[live], sig, y, a, b)})
        rows.append({"period": per, "model": "BENCH random walk (no position)", "weeks": len(live),
                     "ann return %": 0.0, "Sharpe": 0.0})
        ratio, t = clark_west_ridge(preds["ridge"], y, a, b)
        row = {"period": per, "ridge MSPE / random walk": ratio, "Clark-West t": t}
        if "combo" in preds:
            ratio_c, t_c = clark_west_ridge(preds["combo"], y, a, b)
            row.update({"combo MSPE / random walk": ratio_c, "combo Clark-West t": t_c})
        cw_rows.append(row)
    res = pd.DataFrame(rows)

    # Deflated Sharpe: count ALL strategy trials so far (prior trials + the models in this run).
    allp = res[(res["period"] == "ALL 2013-24") & res["model"].isin(list(preds))]
    trial_sr = pd.concat([prior_trial_sharpes(version), allp["Sharpe"]]) / np.sqrt(52)
    n_trials = N_PRIOR_TRIALS[version] + len(preds)
    a, b = PERIODS["ALL 2013-24"]
    for k in preds:
        r = weekly[k].loc[a:b][preds[k].loc[a:b].notna()]["net"]
        res.loc[(res["period"] == "ALL 2013-24") & (res["model"] == k), "DSR"] = \
            backtest.deflated_sharpe(r, trial_sr.var(), n_trials)

    res.to_csv(OUT / f"{tag}_results.csv", index=False)
    pd.DataFrame(cw_rows).to_csv(OUT / f"{tag}_random_walk.csv", index=False)
    pd.DataFrame(preds).to_csv(OUT / f"{tag}_predictions.csv")
    pd.DataFrame({k: v["net"] for k, v in weekly.items()}).to_csv(OUT / f"{tag}_weekly_net.csv")

    # Feature importance: average over refits. Linear models: standardised coefficients
    # (sign = direction of effect on USDCAD); GBT: impurity importance (no sign).
    imp = pd.DataFrame({"logistic coef (avg)": imps["logistic"].mean(), "logistic coef sign stability %":
                        100 * (np.sign(imps["logistic"]) == np.sign(imps["logistic"].mean())).mean(),
                        "ridge coef (avg, x1e4)": 1e4 * imps["ridge"].mean(),
                        "gbt importance (avg)": imps["gbt"].mean()})
    if "combo" in imps:
        imp["combo univariate effect per 1sd (x1e4)"] = 1e4 * imps["combo"].mean()
    imp = imp.sort_values("gbt importance (avg)", ascending=False)
    imp.to_csv(OUT / f"{tag}_feature_importance.csv")

    pd.set_option("display.width", 230, "display.precision", 3, "display.max_columns", 30)
    print(res.to_string(index=False), "\n")
    print(pd.DataFrame(cw_rows).to_string(index=False), "\n")
    print(f"Trials counted for DSR: {n_trials}\n")
    print(imp.round(3).to_string())


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "v1")
