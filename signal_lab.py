"""
signal_lab.py: EXPLORATORY signal tests and simple strategies on clean Dukascopy data.

Batch "s1s3" (rules fixed in notes/decisions.md #60-64 before running):
  S1  partial-cointegration fade: Kalman-filtered mean-reverting part of the spec (b)
      residual; fade |z|>=1, exit at 0 or 2 weeks.
  S2  slow value: 520w (expanding until available) fair value with the spread beta shrunk
      toward NEMO's 0.02/pp; monthly; position -clip(z,-2,2); 6m and 12m overlapping holds.
  S3  50/50 equal-vol blend of the |z|>=1 value leg (spec b) and 13w momentum.
  Each strategy also runs vol-scaled (5% target, 20d realised vol, leverage cap 3).

Execution: signal on Friday (or month-end Friday) -> trade at the next trading day's open
(17:00 NY) at bid/ask; mark-to-market at the 17:00 NY mid close; cost = actual half-spread
(+2bp stress case); carry from 3m T-bills.

LOCK: research window 2011-01-01..2022-12-31. 2023+ is never read unless --final is given
together with strategy IDs that already have a research run in notes/lab_log.csv.
Every strategy is logged as a trial and every IC test as a test in notes/lab_log.csv.

Run:  .venv/bin/python signal_lab.py s1s3
"""

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd
import statsmodels.api as sm
from scipy.stats import spearmanr

import backtest
import model

ROOT = Path(__file__).resolve().parent
IDIR = ROOT / "data" / "intraday"
LOG = ROOT / "notes" / "lab_log.csv"                 # the trial ledger: frozen, re-runs never append to it
REPLAYS = ROOT / "notes" / "lab_log_replays.csv"     # local record of re-runs (gitignored)
OUT = ROOT / "output" / "signal_lab"
LOCK = pd.Timestamp("2023-01-01")
START = pd.Timestamp("2011-01-01")
END = pd.Timestamp("2022-12-30")
VOL_TARGET, VOL_WIN, LEV_CAP = 0.05, 20, 3.0
STRESS_BP = 2.0


class LockError(RuntimeError):
    pass


# ---------------------------------------------------------------------------
# Data (lock enforced here)
# ---------------------------------------------------------------------------
def load_usdcad_daily(final=False) -> pd.DataFrame:
    f = IDIR / ("pairs_daily_final.parquet" if final else "pairs_daily.parquet")
    d = pd.read_parquet(f)
    d = d[d["pair"] == "USDCAD"].set_index("tday").sort_index()
    if not final and d.index.max() >= LOCK:
        raise LockError("research daily file contains 2023+ data")
    d["half_spread_open"] = (d["ask_open"] - d["bid_open"]) / 2
    daily = pd.read_csv(ROOT / "data" / "panel_daily.csv", index_col=0, parse_dates=True)
    daily = daily[daily.index < (d.index.max() + pd.Timedelta(days=1))]
    d["carry_ann"] = ((daily["us_3m"] - daily["ca_3m"]) / 100).reindex(d.index, method="ffill").fillna(0)
    r = np.log(d["mid_close"]).diff()
    d["vol20"] = r.rolling(VOL_WIN).std() * np.sqrt(252)
    return d


def macro_weekly(final=False) -> pd.DataFrame:
    df = model.load_data()
    return df if final else df[df.index < LOCK]


# ---------------------------------------------------------------------------
# Engine: target positions on signal dates -> daily P&L
# ---------------------------------------------------------------------------
def exec_day(d: pd.DataFrame, signal_dates) -> pd.Series:
    """First trading day strictly after each signal date (we trade at its 17:00 NY open)."""
    idx = d.index
    pos = idx.searchsorted(pd.DatetimeIndex(signal_dates), side="right")
    return pd.Series([idx[p] if p < len(idx) else pd.NaT for p in pos], index=signal_dates)


def vol_scale(d, signal_dates) -> pd.Series:
    v = d["vol20"].reindex(pd.DatetimeIndex(signal_dates), method="ffill")
    return np.minimum(LEV_CAP, VOL_TARGET / v).fillna(1.0)


def run_positions(d: pd.DataFrame, target: pd.Series, stress=False) -> pd.DataFrame:
    """target: position (multiples of notional, + = long USDCAD) decided on signal dates."""
    target = target.dropna()
    ex = exec_day(d, target.index)
    sched = pd.Series(target.values, index=ex.values).groupby(level=0).last()
    sched = sched[sched.index.notna()]
    days = d.loc[START:END].index
    pos_after_open = sched.reindex(days).ffill().fillna(0)
    pos_prev = pos_after_open.shift(1).fillna(0)
    mo, mc = d["mid_open"].reindex(days), d["mid_close"].reindex(days)
    mc_prev = d["mid_close"].shift(1).reindex(days)
    traded = (pos_after_open - pos_prev).abs()
    gap = (mo / mc_prev - 1).fillna(0)
    intraday = mc / mo - 1
    cost = traded * d["half_spread_open"].reindex(days) / mo
    if stress:
        cost = cost + traded * STRESS_BP / 1e4
    ndays = pd.Series(days, index=days).diff().dt.days.fillna(1)
    carry = pos_prev * d["carry_ann"].reindex(days).shift(1).fillna(0) * ndays / 365
    out = pd.DataFrame({"pos": pos_after_open, "spot": pos_prev * gap + pos_after_open * intraday,
                        "carry": carry, "cost": -cost, "traded": traded})
    out["net"] = out["spot"] + out["carry"] + out["cost"]
    # Attribution columns (audit M3; they do not change "net"). On a day the position changes
    # side, the overnight gap, carry and closing cost belong to the OLD position; the intraday
    # move and opening cost belong to the NEW one. A same-side resize stays with the current trade.
    unit = cost / traded.where(traded > 0)
    flip = np.sign(pos_after_open) != np.sign(pos_prev)
    out["spot_overnight"] = pos_prev * gap
    out["spot_intraday"] = pos_after_open * intraday
    out["cost_close"] = -(unit * pos_prev.abs()).where(flip, 0).fillna(0)
    out["cost_open"] = -(unit * pos_after_open.abs()).where(flip, 0).fillna(0) - cost.where(~flip, 0).fillna(0)
    out["pos_prev"] = pos_prev
    return out


def trade_ledger(p: pd.DataFrame) -> pd.DataFrame:
    """
    One row per trade (audit M3 fix). A new trade starts at every entry AND every reversal
    (sign change to a non-zero position). Old-side flows on a change day go to the old trade.
    Trade P&L totals reconcile to the daily net P&L.
    """
    new_trade = (p["pos"] != 0) & (np.sign(p["pos"]) != np.sign(p["pos_prev"]))
    tid = new_trade.cumsum().where(p["pos"] != 0)                     # id of the position held after the open
    prev_tid = new_trade.cumsum().shift(1).where(p["pos_prev"] != 0)  # id of the position held at the previous close
    old_side = p["spot_overnight"] + p["carry"] + p["cost_close"]
    same = (~new_trade) & (p["pos_prev"] != 0) & (p["pos"] != 0)       # no change of side: everything to current trade
    old_side_id = prev_tid.where(~same, tid)
    new_side = p["spot_intraday"] + p["cost_open"]
    parts = pd.concat([pd.DataFrame({"tid": old_side_id, "pnl": old_side.where(~same, old_side), "day": p.index}),
                       pd.DataFrame({"tid": tid, "pnl": new_side, "day": p.index})]).dropna(subset=["tid"])
    led = parts.groupby("tid").agg(pnl=("pnl", "sum"), start=("day", "min"), end=("day", "max"))
    led["dir"] = np.sign(p["pos"].groupby(tid).first()).reindex(led.index)
    led["closed"] = led["end"] < p.index[-1]
    return led


def directional_accuracy(d: pd.DataFrame, target: pd.Series) -> dict:
    """Share of signal weeks with a position whose sign matches the UNDERLYING USDCAD move
    from this execution open to the next one (audit M3: not the position-signed P&L)."""
    t = target.dropna()
    ex = exec_day(d, t.index)
    px = pd.Series(d["mid_open"].reindex(ex.values).values, index=t.index)
    fwd = px.shift(-1) / px - 1
    ok = (ex.shift(-1) <= END).values & (t != 0).values & fwd.notna().values & (t.index >= START)
    return {"weeks": int(ok.sum()), "hit_pct": float(100 * (np.sign(t[ok]) == np.sign(fwd[ok])).mean())}


def perf(p: pd.DataFrame, p_stress: pd.DataFrame) -> dict:
    vol = p["net"].std() * np.sqrt(252)
    entries = ((p["pos"] != 0) & (p["pos"].shift(1).fillna(0) == 0)).sum()
    return {"ann_return_pct": 100 * p["net"].mean() * 252, "ann_vol_pct": 100 * vol,
            "sharpe_ann": p["net"].mean() * 252 / vol if vol > 0 else np.nan,
            "sharpe_stress_2bp": p_stress["net"].mean() * 252 / vol if vol > 0 else np.nan,
            "nw_p": backtest.nw_pvalue(p["net"], lags=5), "max_dd_pct": 100 * backtest.max_drawdown(p["net"]),
            "pct_days_in_market": 100 * (p["pos"] != 0).mean(), "avg_abs_position": p["pos"].abs().mean(),
            "n_entries": int(entries), "turnover_per_yr": p["traded"].sum() / (len(p) / 252),
            "spot_pct": 100 * p["spot"].sum(), "carry_pct": 100 * p["carry"].sum(), "cost_pct": 100 * p["cost"].sum()}


# ---------------------------------------------------------------------------
# Information coefficients
# ---------------------------------------------------------------------------
def ic(signal: pd.Series, d: pd.DataFrame, h: int, nw_lag: int) -> dict:
    """Spearman IC of signal (oriented: + = long) vs forward return from exec open over h signal periods."""
    s = signal.dropna()
    ex = exec_day(d, s.index)
    px = d["mid_open"].reindex(ex.values).values
    fwd = pd.Series(px, index=s.index).shift(-h) / pd.Series(px, index=s.index) - 1
    end_ok = ex.shift(-h) <= END
    df = pd.DataFrame({"s": s, "f": fwd})[end_ok.values & pd.notna(fwd).values]
    df = df[df.index >= START]
    if len(df) < 20:
        return {"n": len(df)}
    rho = spearmanr(df["s"], df["f"]).correlation
    rs, rf = df["s"].rank(), df["f"].rank()
    fit = sm.OLS(rf.values, sm.add_constant(rs.values)).fit(cov_type="HAC", cov_kwds={"maxlags": max(1, nw_lag)})
    return {"n": len(df), "independent_obs": len(df) / h, "IC": rho, "NW t": float(fit.tvalues[1]),
            "NW p": float(fit.pvalues[1])}


# ---------------------------------------------------------------------------
# Signals
# ---------------------------------------------------------------------------
def threshold_positions(z: pd.Series, thr: float, max_weeks: int) -> pd.Series:
    """Fade z: flat & z>=thr -> short; z<=-thr -> long; exit when z crosses 0 or after max_weeks.
    After a time stop, that side re-arms only once |z| drops below thr (as in backtest.py)."""
    pos, held, armed, out = 0, 0, {1: True, -1: True}, {}
    for t, v in z.items():
        if pd.isna(v):
            out[t] = pos
            continue
        if pos != 0:
            held += 1
            crossed = (pos == -1 and v <= 0) or (pos == 1 and v >= 0)
            if crossed or held >= max_weeks:
                if not crossed:
                    armed[pos] = False
                pos, held = 0, 0
        if v < thr:
            armed[-1] = True
        if v > -thr:
            armed[1] = True
        if pos == 0:
            want = -1 if v >= thr else (1 if v <= -thr else 0)
            if want and armed[want]:
                pos, held = want, 0
        out[t] = pos
    return pd.Series(out)


def s1_signal(fv: pd.DataFrame) -> pd.DataFrame:
    """Kalman-filtered AR(1) component of the spec (b) residual, params refit every 13 weeks."""
    r = fv["resid"].dropna()
    rows = []
    for b in range(104, len(r), 13):
        fit = sm.tsa.UnobservedComponents(r.iloc[:b + 1].values, level="llevel", autoregressive=1).fit(disp=False, maxiter=500)
        p = dict(zip(fit.model.param_names, fit.params))
        rho, s2m = p["ar.L1"], p["sigma2.ar"]
        e = min(b + 13, len(r))
        filt = sm.tsa.UnobservedComponents(r.iloc[:e].values, level="llevel", autoregressive=1).filter(fit.params)
        M = np.asarray(filt.autoregressive["filtered"])
        sd = np.sqrt(s2m / (1 - rho ** 2)) if abs(rho) < 1 else np.nan
        for i in range(b, e):
            rows.append({"date": r.index[i], "M": M[i], "rho": rho, "z": M[i] / sd})
    return pd.DataFrame(rows).set_index("date")


def s1_signal_checked(fv: pd.DataFrame, refit_every: int = 13, min_train: int = 104) -> tuple:
    """
    Corrected S1 state (decisions #66-67), used from trial 52 on. Differences from s1_signal:
      * parameters for weeks b..b+12 are fitted on residuals up to b-1 ONLY (before: up to b);
      * a refit that fails to converge falls back to the previous refit's parameters (logged);
      * z_fixed = filtered M_t / sd of filtered M over the previous 104 weeks (shifted, min 52).
    The state is the Kalman FILTERED estimate (forward pass; .filter(), never .smooth()):
    M_t depends on residuals up to t only.
    """
    r = fv["resid"].dropna()
    rows, conv_log = [], []
    prev_params = None
    for b in range(min_train, len(r), refit_every):
        mod = sm.tsa.UnobservedComponents(r.iloc[:b].values, level="llevel", autoregressive=1)  # data < week b
        fit = mod.fit(disp=False, maxiter=500)
        converged = bool(fit.mle_retvals.get("converged", False))
        params = fit.params
        used = "own"
        if not converged and prev_params is not None:
            params, used = prev_params, "previous refit (fallback)"
        elif not converged:
            used = "own (first refit; NOT converged, flagged)"
        conv_log.append({"refit_week": r.index[b], "train_weeks": b, "converged": converged, "params_used": used})
        prev_params = params
        e = min(b + refit_every, len(r))
        filt = sm.tsa.UnobservedComponents(r.iloc[:e].values, level="llevel", autoregressive=1).filter(params)
        M = np.asarray(filt.autoregressive["filtered"])
        p = dict(zip(mod.param_names, params))
        for i in range(b, e):
            rows.append({"date": r.index[i], "M": M[i], "rho": p["ar.L1"], "refit_week": r.index[b]})
    out = pd.DataFrame(rows).set_index("date")
    out["z"] = out["M"] / out["M"].shift(1).rolling(104, min_periods=52).std()
    return out, pd.DataFrame(conv_log)


def s2_fair_value(df: pd.DataFrame) -> pd.DataFrame:
    """Out-of-sample FV with spread beta shrunk halfway to 0.02, expanding then rolling 520w."""
    y = df["log_usdcad"]
    rows = []
    for i in range(156, len(df)):
        lo = max(0, i - 520)
        w = df.iloc[lo:i]
        X = sm.add_constant(w[["spread_2y", "log_wti", "log_eurusd"]])
        b_ols = sm.OLS(w["log_usdcad"], X).fit().params["spread_2y"]
        b_s = 0.5 * b_ols + 0.5 * 0.02
        X2 = sm.add_constant(w[["log_wti", "log_eurusd"]])
        fit2 = sm.OLS(w["log_usdcad"] - b_s * w["spread_2y"], X2).fit()
        x = df.iloc[i]
        log_fv = fit2.params["const"] + fit2.params["log_wti"] * x["log_wti"] + \
            fit2.params["log_eurusd"] * x["log_eurusd"] + b_s * x["spread_2y"]
        rows.append({"date": df.index[i], "resid": y.iloc[i] - log_fv, "beta_spread": b_s, "beta_spread_ols": b_ols})
    out = pd.DataFrame(rows).set_index("date")
    out["z"] = out["resid"] / out["resid"].shift(1).rolling(156, min_periods=52).std()
    return out


# ---------------------------------------------------------------------------
# Logging
# ---------------------------------------------------------------------------
def log_rows(rows: list):
    """Append to the ledger on a batch's first run. If any of these trial / test IDs is already in
    the ledger, this is a re-run: write the rows to REPLAYS instead, so the ledger stays as run."""
    log = pd.read_csv(LOG)
    ids = {str(r["trial"]) for r in rows}
    if ids & set(log["trial"].astype(str)):
        old = pd.read_csv(REPLAYS) if REPLAYS.exists() else pd.DataFrame()
        pd.concat([old, pd.DataFrame(rows)], ignore_index=True).to_csv(REPLAYS, index=False)
        print(f"re-run of logged IDs: {len(rows)} rows written to {REPLAYS.name}, ledger unchanged")
        return
    pd.concat([log, pd.DataFrame(rows)], ignore_index=True).to_csv(LOG, index=False)


def next_trial(batch: str) -> int:
    """First trial number for a batch. A batch already in the ledger keeps its original numbers
    (so a re-run reproduces the same trial labels); a new batch continues after the last trial."""
    log = pd.read_csv(LOG)
    num = pd.to_numeric(log["trial"], errors="coerce")
    mine = num[log["config"].fillna("").str.contains(f'"batch": "{batch}"', regex=False)].dropna()
    return int(mine.min()) if len(mine) else int(num.max()) + 1


def prior_sharpes(first_trial: int) -> pd.Series:
    """Sharpes of trials logged before this batch: the set the deflated Sharpe was computed against
    on the batch's first run (re-runs must not count their own earlier rows)."""
    log = pd.read_csv(LOG)
    before = pd.to_numeric(log["trial"], errors="coerce") < first_trial
    return pd.to_numeric(log.loc[before, "sharpe_ann"], errors="coerce").dropna()


# ---------------------------------------------------------------------------
# Batch S1-S3
# ---------------------------------------------------------------------------
def batch_s1s3():
    OUT.mkdir(parents=True, exist_ok=True)
    d = load_usdcad_daily()
    df = macro_weekly()
    spec = model.SPECS["b_260w"]
    fv, _ = model.fair_value(df, spec["drivers"], spec["window"])
    assert d.index.max() < LOCK and df.index.max() < LOCK

    # Weekly Dukascopy Friday closes (signal dates = Fridays that are trading days)
    fridays = [t for t in fv.index if t in d.index]
    strategies, ic_rows, extra = {}, [], {}

    # ---- S1
    s1 = s1_signal(fv)
    s1 = s1[s1.index.isin(fridays)]
    s1_pos = threshold_positions(s1["z"], 1.0, 2)
    strategies["S1 partial-coint fade"] = s1_pos
    for h in (1, 2, 4):
        ic_rows.append({"signal": "S1 -z (filtered AR part)", "horizon": f"{h}w", **ic(-s1["z"], d, h, h - 1)})
    extra["S1 median rho"] = float(s1["rho"].median())

    # ---- S2
    s2 = s2_fair_value(df)
    month_end = s2.groupby(s2.index.to_period("M")).tail(1)
    sig2 = -month_end["z"].clip(-2, 2)
    for H in (6, 12):
        strategies[f"S2 slow value {H}m"] = sig2.rolling(H, min_periods=1).mean()
    for h in (3, 6, 12):
        ic_rows.append({"signal": "S2 -clip(z) slow value", "horizon": f"{h}m", **ic(sig2, d, h, h)})
    extra["S2 spread beta (median, shrunk / OLS)"] = (float(s2["beta_spread"].median()), float(s2["beta_spread_ols"].median()))

    # ---- S3
    z_b = fv["z"][fv.index.isin(fridays)]
    val = threshold_positions(z_b, 1.0, 13)
    spot_w = d["mid_close"].reindex(pd.DatetimeIndex(fridays))
    mom = np.sign(np.log(spot_w) - np.log(spot_w).shift(13)).fillna(0)
    leg_v, leg_m = run_positions(d, val), run_positions(d, mom)
    wk = lambda p: p["net"].resample("W-FRI").sum()
    sv = wk(leg_v).rolling(52, min_periods=26).std().shift(1)
    sm_ = wk(leg_m).rolling(52, min_periods=26).std().shift(1)
    ratio = np.minimum(3, (sm_ / sv)).reindex(pd.DatetimeIndex(fridays), method="ffill").fillna(1.0)
    ratio = ratio.replace([np.inf, -np.inf], 3).fillna(1.0)
    blend = 0.5 * val * ratio.values + 0.5 * mom
    strategies["S3 value leg (|z|>=1)"] = val
    strategies["S3 momentum leg (13w)"] = mom
    strategies["S3 value+momentum blend"] = blend
    extra["S3 leg return correlation (weekly)"] = float(pd.concat([wk(leg_v), wk(leg_m)], axis=1).corr().iloc[0, 1])

    # ---- run all strategies, base and vol-scaled
    rows, log_strat = [], []
    trial = next_trial("s1s3")
    prior_sr = prior_sharpes(trial)
    results = {}
    for name, tgt in strategies.items():
        for scaled in (False, True):
            t = tgt * vol_scale(d, tgt.index).values if scaled else tgt
            label = f"{name}{' [vol-scaled 5%]' if scaled else ''}"
            p, ps = run_positions(d, t), run_positions(d, t, stress=True)
            res = perf(p, ps)
            results[label] = (res, p)
            rows.append({"trial": trial, "strategy": label, **res})
            p.to_csv(OUT / f"trial{trial:03d}_daily.csv")
            log_strat.append({"trial": trial, "run_at": datetime.now().strftime("%Y-%m-%d %H:%M"),
                              "strategy_id": f"signal_lab:{label}", "window": "2011-01-01..2022-12-30",
                              "final_test": False, "kind": "strategy",
                              "config": json.dumps({"batch": "s1s3", "decisions": "#60-64", "vol_scaled": scaled}),
                              "n_trades": res["n_entries"], "sharpe_ann": res["sharpe_ann"],
                              "max_dd_pct": res["max_dd_pct"], "source": f"output/signal_lab/trial{trial:03d}_daily.csv"})
            trial += 1
    res_df = pd.DataFrame(rows)
    all_sr = pd.concat([prior_sr, res_df["sharpe_ann"]], ignore_index=True)
    for i, r in res_df.iterrows():
        n = int(r["trial"])
        dsr = backtest.deflated_sharpe(results[r["strategy"]][1]["net"], all_sr.var() / 252, n)
        res_df.loc[i, "DSR"] = dsr
        log_strat[i]["dsr"], log_strat[i]["n_trials_at_run"] = dsr, n
    log_rows(log_strat)

    ic_df = pd.DataFrame(ic_rows)
    for fam in ic_df["signal"].unique():
        m = ic_df["signal"] == fam
        ic_df.loc[m, "Holm p"] = backtest.holm(ic_df.loc[m, "NW p"]).values
    log_rows([{"trial": f"T{i + 1}-s1s3", "run_at": datetime.now().strftime("%Y-%m-%d %H:%M"),
               "strategy_id": f"signal_lab:{r['signal']} IC {r['horizon']}", "window": "2011-01-01..2022-12-30",
               "final_test": False, "kind": "test", "config": json.dumps({"batch": "s1s3", "decisions": "#60-64"}),
               "ic": r.get("IC"), "ic_nw_t": r.get("NW t"), "source": "output/signal_lab/s1s3_ic.csv"}
              for i, r in ic_df.iterrows()])

    res_df.to_csv(OUT / "s1s3_strategies.csv", index=False)
    ic_df.to_csv(OUT / "s1s3_ic.csv", index=False)
    (OUT / "s1s3_extra.json").write_text(json.dumps(extra, indent=2))
    pd.set_option("display.width", 260, "display.max_columns", 30, "display.precision", 3)
    print(ic_df.to_string(index=False), "\n")
    print(res_df.to_string(index=False), "\n")
    print(json.dumps(extra, indent=2))


def weekly_grid(d, fv):
    return [t for t in fv.index if t in d.index]


def batch_s1checks():
    """Integrity checks for S1 (decisions #66): filter-vs-smoother, convergence, reversal control."""
    OUT.mkdir(parents=True, exist_ok=True)
    d = load_usdcad_daily()
    df = macro_weekly()
    spec = model.SPECS["b_260w"]
    fv, _ = model.fair_value(df, spec["drivers"], spec["window"])
    s1, conv = s1_signal_checked(fv)
    r = fv["resid"].dropna()
    report = {}

    # (a) truncation test: the state at t must be reproducible from residuals up to t only
    checks = []
    for t in s1.index[::37][:15]:
        row = s1.loc[t]
        b = r.index.get_loc(row["refit_week"])
        i = r.index.get_loc(t)
        mod = sm.tsa.UnobservedComponents(r.iloc[:b].values, level="llevel", autoregressive=1)
        fit = mod.fit(disp=False, maxiter=500)
        c = conv.set_index("refit_week").loc[row["refit_week"]]
        params = fit.params if c["params_used"].startswith("own") else None
        if params is None:      # fallback block: reuse the previous block's fit
            pb = conv.index[conv["refit_week"] == row["refit_week"]][0] - 1
            prev_b = r.index.get_loc(conv.loc[pb, "refit_week"])
            params = sm.tsa.UnobservedComponents(r.iloc[:prev_b].values, level="llevel", autoregressive=1).fit(disp=False, maxiter=500).params
        trunc = sm.tsa.UnobservedComponents(r.iloc[:i + 1].values, level="llevel", autoregressive=1).filter(params)
        m_trunc = float(np.asarray(trunc.autoregressive["filtered"])[-1])
        smooth = sm.tsa.UnobservedComponents(r.iloc[:min(i + 13, len(r))].values, level="llevel", autoregressive=1).smooth(params)
        m_smooth = float(np.asarray(smooth.autoregressive["smoothed"])[i])
        checks.append({"week": t.date(), "params from data up to": r.index[b - 1].date(), "M stored": row["M"],
                       "M from data up to t only": m_trunc, "abs diff": abs(row["M"] - m_trunc),
                       "smoothed M (would use future)": m_smooth})
    checks = pd.DataFrame(checks)
    report["a_max_abs_diff_filtered_vs_truncated"] = float(checks["abs diff"].max())

    # (b) convergence
    report["b_refits"] = int(len(conv))
    report["b_not_converged"] = int((~conv["converged"]).sum())
    report["b_fallbacks_used"] = int(conv["params_used"].str.startswith("previous").sum())

    # (c) reversal control on the weekly grid
    grid = weekly_grid(d, fv)
    s1g = s1[s1.index.isin(grid)]
    close_w = d["mid_close"].reindex(pd.DatetimeIndex(grid))
    rev1 = -(np.log(close_w) - np.log(close_w).shift(1))
    rev2 = -(np.log(close_w) - np.log(close_w).shift(2))
    sig = pd.DataFrame({"S1 (-z)": -s1g["z"], "rev1 (-1w ret)": rev1, "rev2 (-2w ret)": rev2})
    ic_rows, reg_rows = [], []
    ex = exec_day(d, sig.index)
    px = pd.Series(d["mid_open"].reindex(ex.values).values, index=sig.index)
    for h in (1, 2, 4):
        for col in sig:
            for per, (a, b_) in {"2011-22": ("2011", "2022"), "2011-16": ("2011", "2016"), "2017-22": ("2017", "2022")}.items():
                sub = sig[col].loc[a:b_]
                res = ic(sub, d, h, h - 1)
                ic_rows.append({"signal": col, "horizon": f"{h}w", "period": per, **res})
        fwd = px.shift(-h) / px - 1
        ok = (ex.shift(-h) <= END).values
        X = sig.copy()
        X["fwd"] = fwd
        X = X[ok].dropna().loc["2011":"2022"]
        Xs = (X[sig.columns] - X[sig.columns].mean()) / X[sig.columns].std()
        fit = sm.OLS(X["fwd"] / X["fwd"].std(), sm.add_constant(Xs)).fit(cov_type="HAC", cov_kwds={"maxlags": max(1, h - 1)})
        for col in sig.columns:
            reg_rows.append({"horizon": f"{h}w", "regressor": col, "std coef": fit.params[col], "NW t": fit.tvalues[col],
                             "n": int(fit.nobs), "R2": fit.rsquared})
    ic_df, reg_df = pd.DataFrame(ic_rows), pd.DataFrame(reg_rows)
    corr = sig.loc["2011":"2022"].corr()

    checks.to_csv(OUT / "s1_check_a_filter.csv", index=False)
    conv.to_csv(OUT / "s1_check_b_convergence.csv", index=False)
    ic_df.to_csv(OUT / "s1_check_c_ic.csv", index=False)
    reg_df.to_csv(OUT / "s1_check_c_regression.csv", index=False)
    s1.to_csv(OUT / "s1_state_checked.csv")
    (OUT / "s1_checks.json").write_text(json.dumps(report, indent=2))
    pd.set_option("display.width", 250, "display.precision", 4, "display.max_columns", 20)
    print(json.dumps(report, indent=2), "\n")
    print(checks.to_string(index=False), "\n")
    print(conv[~conv["converged"]].to_string(index=False), "\n")
    print(ic_df.pivot_table(index=["signal", "period"], columns="horizon", values=["IC", "NW t"]).round(3).to_string(), "\n")
    print(reg_df.round(3).to_string(index=False), "\n")
    print("signal correlations 2011-22:\n", corr.round(2).to_string())


PERIODS = {"2011-16": ("2011-01-01", "2016-12-31"), "2017-22": ("2017-01-01", "2022-12-31"),
           "2011-22": ("2011-01-01", "2022-12-31")}


def regime_frame(d: pd.DataFrame) -> pd.DataFrame:
    """Daily regime states (report-only splits): VIX > 30, MOVE vs trailing 252d median, ADX(14) < 20."""
    import exhaustion as ex
    daily = pd.read_csv(ROOT / "data" / "panel_daily.csv", index_col=0, parse_dates=True)
    daily = daily[daily.index < LOCK]
    px = d.rename(columns={"mid_open": "Open", "mid_high": "High", "mid_low": "Low", "mid_close": "Close"})
    ind = ex.indicators(px[["Open", "High", "Low", "Close"]])
    move = daily["move"].dropna()
    return pd.DataFrame({
        "VIX > 30": (daily["vix"] > 30).reindex(d.index, method="ffill"),
        "MOVE above median": (move > move.rolling(252).median()).reindex(d.index, method="ffill"),
        "ADX < 20": (ind["adx"] < 20),
    }, index=d.index)


def strategy_report(name, target, d, weekly_dates, trade_based):
    """Vol-scaled run + period stats + hit rate + per-signal-week P&L for regime splits."""
    t = target * vol_scale(d, target.index).values
    p, ps = run_positions(d, t), run_positions(d, t, stress=True)
    rows = []
    # P&L attributable to each signal week = daily net from its exec day to the next exec day
    ex_days = exec_day(d, pd.DatetimeIndex(weekly_dates)).dropna()
    blocks = pd.Series(np.arange(len(ex_days)), index=ex_days.values)
    blk = blocks.reindex(p.index, method="ffill")
    wk = p.groupby(blk)["net"].sum()
    wk_spot = p.groupby(blk)["spot"].sum()
    wk.index = ex_days.index[wk.index.astype(int)]
    wk_spot.index = wk.index
    pos_w = t.reindex(wk.index).fillna(0)
    for per, (a, b) in PERIODS.items():
        pp, pps = p.loc[a:b], ps.loc[a:b]
        res = perf(pp, pps)
        w_ = wk.loc[a:b]
        pw = pos_w.loc[a:b]
        # Audit M3 fix: trades start at every entry and reversal (trade_ledger); directional
        # accuracy uses the underlying return. (Trials 52-53 were logged with the old attribution.)
        led = trade_ledger(p.loc[a:b])
        if trade_based:
            hit = 100 * (led["pnl"] > 0).mean() if len(led) else np.nan
        else:
            hit = directional_accuracy(d, t.loc[a:b])["hit_pct"]
        ntr = int(len(led))
        rows.append({"strategy": name, "period": per, **res, "hit_rate_pct": hit, "n_trades": ntr})
    return rows, p, wk, pos_w


def batch_followup():
    """S1a/S1b (trials 52-53), breakout + FV direction (54), Part A TD9 re-run on clean data (55)."""
    import exhaustion as ex
    OUT.mkdir(parents=True, exist_ok=True)
    d = load_usdcad_daily()
    df = macro_weekly()
    spec = model.SPECS["b_260w"]
    fv, _ = model.fair_value(df, spec["drivers"], spec["window"])
    grid = weekly_grid(d, fv)
    s1, conv = s1_signal_checked(fv)
    z = s1["z"][s1.index.isin(grid)]
    regimes = regime_frame(d)
    trial = next_trial("followup")
    prior_sr = prior_sharpes(trial)
    all_rows, logrows, pnl_store, split_rows = [], [], {}, []

    # ---- S1a continuous, S1b threshold (always vol-scaled)
    s1a = (-z).clip(-2, 2)
    s1b = threshold_positions(z, 1.0, 2)
    for name, tgt, tb in [("S1a continuous clip(-z,-2,2)", s1a, False), ("S1b threshold |z|>=1, exit 0/2w", s1b, True)]:
        rows, p, wk, pos_w = strategy_report(name, tgt, d, grid, tb)
        for r_ in rows:
            r_["trial"] = trial
        all_rows += rows
        pnl_store[name] = (trial, p)
        # regime splits (report only): weekly net P&L of live weeks by state on the signal date
        st = regimes.reindex(wk.index, method="ffill")
        for col in st:
            for state in (True, False):
                m = (st[col] == state) & (pos_w != 0)
                w_ = wk[m]
                split_rows.append({"strategy": name, "split": col, "state": state, "live weeks": int(m.sum()),
                                   "mean weekly net (bp)": 1e4 * w_.mean() if len(w_) else np.nan,
                                   "ann. Sharpe (live weeks)": w_.mean() / w_.std() * np.sqrt(52) if len(w_) > 2 else np.nan})
        trial += 1

    # ---- breakout with FV direction (trial) and without (benchmark)
    log_fv = fv["log_fv"].reindex(d.index, method="ffill")
    fv_chg4 = log_fv - fv["log_fv"].shift(4).reindex(d.index, method="ffill")
    hi20 = d["mid_high"].rolling(20).max().shift(1)
    lo20 = d["mid_low"].rolling(20).min().shift(1)
    lo10 = d["bid_low"].rolling(10).min().shift(1)
    hi10 = d["ask_high"].rolling(10).max().shift(1)
    adr = (d["mid_high"] - d["mid_low"]).rolling(20).mean()

    def breakout(use_fv: bool, stress=False):
        days = d.loc[START:END].index
        pnl = pd.Series(0.0, index=days)
        trades, pos, size, E, stop = [], 0, 0.0, None, None
        pending = None
        for i, t in enumerate(days):
            row = d.loc[t]
            if pending is not None and pos == 0:          # enter at today's open
                dirn, sz, a_ = pending
                E = row["ask_open"] if dirn == 1 else row["bid_open"]
                pos, size, stop = dirn, sz, E - dirn * 2 * a_
                cost = (STRESS_BP / 1e4) * size if stress else 0.0
                pnl[t] -= cost
                trades.append({"entry": t, "dir": dirn, "E": E, "size": size, "pnl": -cost})
                ref = E
                pending = None
            elif pos != 0:
                ref = d["mid_close"].shift(1).get(t)
            if pos != 0:
                # trailing stop from the prior 10 days, never looser than the initial stop
                trail = lo10.get(t) if pos == 1 else hi10.get(t)
                if pd.notna(trail):
                    stop = max(stop, trail) if pos == 1 else min(stop, trail)
                o = row["bid_open"] if pos == 1 else row["ask_open"]
                lo_, hi_ = (row["bid_low"], row["bid_high"]) if pos == 1 else (row["ask_low"], row["ask_high"])
                hit = (pos == 1 and lo_ <= stop) or (pos == -1 and hi_ >= stop)
                carry = pos * size * d["carry_ann"].shift(1).get(t, 0) * 1 / 365
                if hit:
                    fill = o if ((pos == 1 and o <= stop) or (pos == -1 and o >= stop)) else stop
                    g = pos * size * (fill - ref) / ref - ((STRESS_BP / 1e4) * size if stress else 0.0) + carry
                    pnl[t] += g
                    trades[-1]["pnl"] += g
                    trades[-1]["exit"] = t
                    pos = 0
                else:
                    g = pos * size * (row["mid_close"] - ref) / ref + carry
                    pnl[t] += g
                    trades[-1]["pnl"] += g
            if pos == 0 and pending is None and i + 1 < len(days):
                c = row["mid_close"]
                sig = 1 if c > hi20.get(t, np.inf) else (-1 if c < lo20.get(t, -np.inf) else 0)
                if sig and use_fv and not np.sign(fv_chg4.get(t, 0)) == sig:
                    sig = 0
                if sig:
                    pending = (sig, float(min(LEV_CAP, VOL_TARGET / d["vol20"].get(t, np.nan))) if pd.notna(d["vol20"].get(t)) else 1.0,
                               adr.get(t))
        return pnl, pd.DataFrame(trades)

    bo_rows = []
    for use_fv in (True, False):
        pn, tr_ = breakout(use_fv)
        pns, _ = breakout(use_fv, stress=True)
        name = "Breakout 20d + FV direction (trial)" if use_fv else "Breakout 20d, no FV filter (benchmark)"
        for per, (a, b) in PERIODS.items():
            x, xs = pn.loc[a:b], pns.loc[a:b]
            vol = x.std() * np.sqrt(252)
            trp = tr_[(tr_["entry"] >= a) & (tr_["entry"] <= b)] if len(tr_) else tr_
            bo_rows.append({"strategy": name, "period": per, "ann_return_pct": 100 * x.mean() * 252, "ann_vol_pct": 100 * vol,
                            "sharpe_ann": x.mean() * 252 / vol if vol > 0 else np.nan,
                            "sharpe_stress_2bp": xs.mean() * 252 / vol if vol > 0 else np.nan,
                            "max_dd_pct": 100 * backtest.max_drawdown(x), "n_trades": len(trp),
                            "hit_rate_pct": 100 * (trp["pnl"] > 0).mean() if len(trp) else np.nan})
        if use_fv:
            pnl_store[name] = (trial, pd.DataFrame({"net": pn}))
            for r_ in bo_rows[-3:]:
                r_["trial"] = trial
            trial += 1
    all_rows += bo_rows

    # ---- Part A TD9 + range + FV + trim on clean Dukascopy daily mid (rules and 2bp cost unchanged)
    px = d.rename(columns={"mid_open": "Open", "mid_high": "High", "mid_low": "Low", "mid_close": "Close"})
    dd = ex.add_context(ex.indicators(px[["Open", "High", "Low", "Close"]]), LOCK)
    td, rsi = ex.td_signals(dd), ex.rsi_div_signals(dd)
    daily_c, trades_c, sk_c = ex.simulate(dd, td, pd.concat([td, rsi]), 1, 1, True)
    yy = ex.load()
    yy = yy[yy.index < LOCK]
    tdy, rsiy = ex.td_signals(yy), ex.rsi_div_signals(yy)
    daily_y, trades_y, sk_y = ex.simulate(yy, tdy, pd.concat([tdy, rsiy]), 1, 1, True)
    tdrows = []
    for nm, dl, tr_, sk in [("Part A TD9+range+FV+trim on Dukascopy (trial)", daily_c, trades_c, sk_c),
                            ("Same rules on Yahoo, 2011-22 (comparison, not a trial)", daily_y, trades_y, sk_y)]:
        dl = dl.loc[:END]
        vol = dl.std() * np.sqrt(252)
        rs = ex.r_stats(tr_) if len(tr_) else {"# trades": 0}
        tdrows.append({"strategy": nm, "period": "2011-22", "n_trades": rs.get("# trades"), "win rate %": rs.get("win rate %"),
                       "expectancy R": rs.get("expectancy R"), "total R": rs.get("total R"),
                       "skipped (stop > 0.5 ADR)": int(sk["reason"].str.startswith("stop").sum()) if len(sk) else 0,
                       "TD9 signals 2011-22": int(((td if 'Dukascopy' in nm else tdy)["date"] >= START).sum()),
                       "sharpe_ann": dl.mean() * 252 / vol if vol > 0 else np.nan, "max_dd_pct": 100 * backtest.max_drawdown(dl)})
    tdrows[0]["trial"] = trial
    pnl_store[tdrows[0]["strategy"]] = (trial, pd.DataFrame({"net": daily_c.loc[:END]}))
    trial += 1
    signal_overlap = len(set(td["date"]) & set(tdy["date"]))

    # ---- deflated Sharpe on the running count; log trials
    res = pd.DataFrame(all_rows + tdrows)
    combined = res[(res["period"] == "2011-22") & res["trial"].notna()]
    all_sr = pd.concat([prior_sr, combined["sharpe_ann"]], ignore_index=True)
    for name, (tr_no, p) in pnl_store.items():
        dsr = backtest.deflated_sharpe(p["net"].loc[START:END], all_sr.var() / 252, int(tr_no))
        res.loc[(res["strategy"] == name) & (res["period"] == "2011-22"), "DSR"] = dsr
        r0 = res[(res["strategy"] == name) & (res["period"] == "2011-22")].iloc[0]
        logrows.append({"trial": int(tr_no), "run_at": datetime.now().strftime("%Y-%m-%d %H:%M"),
                        "strategy_id": f"signal_lab:{name}", "window": "2011-01-01..2022-12-30", "final_test": False,
                        "kind": "strategy", "config": json.dumps({"batch": "followup", "decisions": "#66-71"}),
                        "n_trades": r0.get("n_trades"), "sharpe_ann": r0["sharpe_ann"], "max_dd_pct": r0.get("max_dd_pct"),
                        "dsr": dsr, "n_trials_at_run": int(tr_no), "source": "output/signal_lab/followup_results.csv"})
    log_rows(logrows)
    splits = pd.DataFrame(split_rows)
    res.to_csv(OUT / "followup_results.csv", index=False)
    splits.to_csv(OUT / "followup_regime_splits.csv", index=False)
    pd.set_option("display.width", 260, "display.max_columns", 30, "display.precision", 3)
    cols = ["trial", "strategy", "period", "sharpe_ann", "sharpe_stress_2bp", "hit_rate_pct", "max_dd_pct",
            "turnover_per_yr", "n_trades", "ann_return_pct", "ann_vol_pct", "DSR"]
    print(res[[c for c in cols if c in res.columns]].to_string(index=False), "\n")
    print(pd.DataFrame(tdrows).to_string(index=False), f"\nTD9 signal dates in common (Dukascopy vs Yahoo): {signal_overlap}\n")
    print(splits.to_string(index=False))


def batch_candidates():
    """Remaining candidate signals, IC tests only (decisions #69). Daily grid, 2011-2022."""
    OUT.mkdir(parents=True, exist_ok=True)
    d = load_usdcad_daily()
    days = d.loc[START:END].index
    pairs = pd.read_parquet(IDIR / "pairs_daily.parquet")
    assert pairs["tday"].max() < LOCK
    pc = pairs.pivot(index="tday", columns="pair", values="mid_close").reindex(days).ffill(limit=3)
    daily = pd.read_csv(ROOT / "data" / "panel_daily.csv", index_col=0, parse_dates=True)
    daily = daily[daily.index < LOCK].reindex(days).ffill(limit=5)
    # IBKR files are optional (ib_fetch.py needs an IBKR login). Without them, families C5, C10a and
    # C10b are skipped, so the Bonferroni count differs from the published run.
    ib_file = lambda n: ROOT / "data" / "raw" / f"ib_{n}_daily.csv"
    have_ib = all(ib_file(n).exists() for n in ("EWC", "SPY", "UUP", "FXC"))
    if have_ib:
        ib = lambda n: pd.read_csv(ib_file(n), parse_dates=["date"]).set_index("date")
        ewc, spy, uup, fxc = ib("EWC"), ib("SPY"), ib("UUP"), ib("FXC")
        for x in (ewc, spy, uup, fxc):
            x.drop(x.index[x.index >= LOCK], inplace=True)
    else:
        print("IBKR files missing (optional): skipping families C5, C10a, C10b")

    sp = lambda a, b: 100 * (daily[a] - daily[b])            # spreads in bp
    sigs = {}                                                  # family -> {param label: series}
    for fam, ser, sign in [("C1 d(US-CA 5y spread)", sp("us_5y", "ca_5y"), 1),
                           ("C2 d(US-CA 10y spread)", sp("us_10y", "ca_10y"), 1),
                           ("C3 d(US 2s10s)", sp("us_10y", "us_2y"), 1),
                           ("C4 -d(CA 2s10s)", sp("ca_10y", "ca_2y"), -1)]:
        sigs[fam] = {f"L={L}": sign * ser.diff(L) for L in (5, 20, 60)}
    if have_ib:
        rel = np.log(ewc["close"] / spy["close"]).reindex(days).ffill(limit=3)
        sigs["C5 -d log(EWC/SPY)"] = {f"L={L}": -rel.diff(L) for L in (3, 5, 10, 20, 40)}
    la = np.log(pc)
    sigs["C6 -AUDUSD return"] = {f"L={L}": -la["AUDUSD"].diff(L) for L in (1, 2, 5, 10, 20)}
    sigs["C7 +USDNOK return"] = {f"L={L}": la["USDNOK"].diff(L) for L in (1, 2, 5, 10, 20)}
    usd_vs = pd.concat([-la["EURUSD"], la["USDJPY"], -la["GBPUSD"], la["USDCHF"], la["USDSEK"],
                        -la["AUDUSD"], -la["NZDUSD"], la["USDNOK"]], axis=1).mean(axis=1)   # + = USD stronger
    sigs["C8 +USD index ex-CAD return"] = {f"L={L}": usd_vs.diff(L) for L in (1, 2, 5, 10, 20)}
    for fam, x, sign in ([("C10a FXC volume (WEAK)", fxc, -1), ("C10b UUP volume (WEAK)", uup, 1)] if have_ib else []):
        ret = np.sign(np.log(x["close"]).diff())
        sigs[fam] = {f"win={w}": (sign * ret * np.log(x["volume"] / x["volume"].rolling(w).mean().shift(1)))
                     .replace([np.inf, -np.inf], np.nan).reindex(days) for w in (20, 60, 120)}
    df = macro_weekly()
    spec = model.SPECS["b_260w"]
    fv, _ = model.fair_value(df, spec["drivers"], spec["window"])
    zd = fv["z"].reindex(days, method="ffill")
    r = np.log(d["mid_close"]).diff()
    sigs["C11 -z x high-vol regime"] = {}
    for w in (10, 20, 60):
        rv = r.rolling(w).std()
        hv = (rv > rv.rolling(252).median()).reindex(days)
        sigs["C11 -z x high-vol regime"][f"volwin={w}"] = (-zd * hv.astype(float))

    rows = []
    for fam, variants in sigs.items():
        for lab, ser in variants.items():
            ser = ser.reindex(days)
            for h in (1, 5, 20, 60):
                for per, (a, b) in PERIODS.items():
                    res = ic(ser.loc[a:b], d, h, h - 1)
                    rows.append({"family": fam, "param": lab, "horizon": f"{h}d", "period": per, **res})

    # C9 hourly shock follow-through (event study)
    h = pd.read_parquet(IDIR / "pairs_hourly.parquet")
    u = h[h["pair"] == "USDCAD"].sort_index()
    assert u["tday"].max() < LOCK
    lp = np.log(u["mid_close"])
    gap_ok = u.index.to_series().diff() == pd.Timedelta("1h")
    rh = lp.diff().where(gap_ok)
    sdh = rh.shift(1).rolling(480, min_periods=240).std()
    for k in (2.5, 3.0, 3.5):
        shock = (rh.abs() > k * sdh)
        idx = np.where(shock.values)[0]
        for H in (1, 4, 24, 120):
            fwd = (lp.shift(-H) - lp).values
            ev = pd.DataFrame({"t": u.index[idx], "tday": u["tday"].values[idx],
                               "s": np.sign(rh.values[idx]) * fwd[idx]}).dropna()
            ev = ev[(ev["tday"] >= START) & (ev["tday"] <= END - pd.Timedelta(days=7))]
            for per, (a, b) in PERIODS.items():
                e = ev[(ev["tday"] >= a) & (ev["tday"] <= b)]["s"]
                if len(e) < 10:
                    continue
                fit = sm.OLS(e.values, np.ones(len(e))).fit(cov_type="HAC", cov_kwds={"maxlags": 5})
                rows.append({"family": "C9 hourly shock follow-through", "param": f"k={k}", "horizon": f"{H}h", "period": per,
                             "n": len(e), "IC": np.nan, "mean signed fwd (bp)": 1e4 * e.mean(), "NW t": float(fit.tvalues[0]),
                             "NW p": float(fit.pvalues[0]), "% continuing": 100 * (e > 0).mean()})
    res = pd.DataFrame(rows)
    full = res["period"] == "2011-22"
    for fam in res["family"].unique():
        m = full & (res["family"] == fam)
        res.loc[m, "Holm p (family, full period)"] = backtest.holm(res.loc[m, "NW p"]).values
    n_tests = int(full.sum())
    res.loc[full, "Bonferroni p (all tests)"] = np.minimum(1, res.loc[full, "NW p"] * n_tests)
    res.to_csv(OUT / "candidates_ic.csv", index=False)
    log_rows([{"trial": "T-cand", "run_at": datetime.now().strftime("%Y-%m-%d %H:%M"),
               "strategy_id": f"signal_lab:candidates ({n_tests} IC tests, 11 families)", "window": "2011-01-01..2022-12-30",
               "final_test": False, "kind": "test", "config": json.dumps({"batch": "candidates", "decisions": "#69"}),
               "source": "output/signal_lab/candidates_ic.csv"}])
    pd.set_option("display.width", 260, "display.max_columns", 30, "display.precision", 3, "display.max_rows", 400)
    summ = res[full].copy()
    best = summ.loc[summ.groupby("family")["NW t"].apply(lambda x: x.abs().idxmax())]
    print(f"{n_tests} full-period tests\n")
    print(best[["family", "param", "horizon", "n", "IC", "mean signed fwd (bp)", "NW t", "Holm p (family, full period)",
                "Bonferroni p (all tests)"]].to_string(index=False), "\n")
    sig_any = summ[summ["Holm p (family, full period)"] < 0.05]
    print("Holm-significant within family:", len(sig_any))
    print(sig_any[["family", "param", "horizon", "IC", "mean signed fwd (bp)", "NW t", "Holm p (family, full period)"]].to_string(index=False))
    # sub-period consistency for each family's best cell
    for _, b_ in best.iterrows():
        sub = res[(res["family"] == b_["family"]) & (res["param"] == b_["param"]) & (res["horizon"] == b_["horizon"])]
        print(b_["family"], b_["param"], b_["horizon"], " | ".join(f"{r_['period']}: t={r_['NW t']:.2f}" for _, r_ in sub.iterrows()))


def batch_s1ledger():
    """Audit M3: corrected trade attribution for S1a/S1b. Re-derives the SAME positions as trials
    52-53 (no new trial, nothing logged) and checks that aggregate Sharpes are unchanged."""
    d = load_usdcad_daily()
    df = macro_weekly()
    spec = model.SPECS["b_260w"]
    fv, _ = model.fair_value(df, spec["drivers"], spec["window"])
    grid = weekly_grid(d, fv)
    s1, _ = s1_signal_checked(fv)
    z = s1["z"][s1.index.isin(grid)]
    published = pd.read_csv(OUT / "followup_results.csv")
    rows = []
    for name, tgt in [("S1a continuous clip(-z,-2,2)", (-z).clip(-2, 2)),
                      ("S1b threshold |z|>=1, exit 0/2w", threshold_positions(z, 1.0, 2))]:
        t = tgt * vol_scale(d, tgt.index).values
        p = run_positions(d, t)
        for per, (a, b) in PERIODS.items():
            pp = p.loc[a:b]
            led = trade_ledger(pp)
            pub = published[(published["strategy"] == name) & (published["period"] == per)].iloc[0]
            sharpe = pp["net"].mean() * 252 / (pp["net"].std() * np.sqrt(252))
            da = directional_accuracy(d, t.loc[a:b])
            rows.append({"strategy": name, "period": per,
                         "sharpe (recomputed)": sharpe, "sharpe (published)": pub["sharpe_ann"],
                         "trades: published": int(pub["n_trades"]), "trades: corrected (entries + reversals)": len(led),
                         "hit %: published": pub["hit_rate_pct"],
                         "hit % corrected: trades with net P&L > 0": 100 * (led["pnl"] > 0).mean(),
                         "directional accuracy % (underlying return)": da["hit_pct"], "weeks with position": da["weeks"],
                         "ledger P&L - daily net P&L": led["pnl"].sum() - pp["net"].sum()})
    res = pd.DataFrame(rows)
    assert np.allclose(res["sharpe (recomputed)"], res["sharpe (published)"], atol=1e-9), "aggregate Sharpe changed!"
    res.to_csv(OUT / "s1_trade_attribution_corrected.csv", index=False)
    pd.set_option("display.width", 260, "display.precision", 4, "display.max_columns", 20)
    print(res.to_string(index=False))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("batch", choices=["s1s3", "s1checks", "followup", "candidates", "s1ledger"])
    ap.add_argument("--final", action="store_true")
    a = ap.parse_args()
    if a.final:
        raise LockError("--final is only allowed for strategy IDs already logged; none of this batch is final-test ready")
    {"s1s3": batch_s1s3, "s1checks": batch_s1checks, "followup": batch_followup,
     "candidates": batch_candidates, "s1ledger": batch_s1ledger}[a.batch]()
