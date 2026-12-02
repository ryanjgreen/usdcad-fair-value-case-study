"""
backtest.py: value strategy on the USDCAD fair-value gap (spec per notes/hypotheses.md).

Default run: TRAIN (2011-16) and VALIDATION (2017-22) only. No price or rate after
HARD_END (2022-12-30) is read when computing P&L.

  --holdout   runs the 2023-26 HOLDOUT once, for the variants fixed in
              notes/hypotheses.md (primary, |z|>=1, both gap-origin variants, benchmarks)
  --dry-run   exercises the holdout code path WITHOUT holdout data (the "holdout" period
              is replaced by 2017-22) to check the code before the one real run

Strategy (one week = Friday signal -> trade at next business day's DEXCAUS noon rate):
  * z_t = out-of-sample fair-value residual z (model.py, spec b: 2y spread + WTI + EURUSD, 260w)
  * flat and z >= +thr  -> short USDCAD (USD rich vs FV)
    flat and z <= -thr  -> long USDCAD
  * exit when z crosses 0, or after 13 weeks
  * filters (entry only): F1 positioning, F2 CTA trend, F3 risk-off, GO gap origin
    (exploratory; see blocked_by)
  * P&L per week = spot (log return between execution prices)
                 + carry ((US 3m - CA 3m) x days/365, earned when long USDCAD)
                 - costs (2bp per entry or exit; 5bp stress)

Also: benchmarks (buy-and-hold, 13w momentum, random-walk forecast test), a |z|>=2
episode table, and the Engel-West test (does the gap predict fundamentals?).

Run:  .venv/bin/python backtest.py
"""

from pathlib import Path

import argparse

import numpy as np
import pandas as pd
import statsmodels.api as sm
from scipy.stats import kurtosis, norm, skew

import model

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "output"

START = "2011-01-01"
HARD_END = pd.Timestamp("2022-12-30")     # last date whose prices may be used (holdout untouched)
PERIODS = {"train 2011-16": ("2011-01-01", "2016-12-31"),
           "validate 2017-22": ("2017-01-01", "2022-12-31")}

COST = 0.0002          # 2bp per trade (each entry or exit)
COST_STRESS = 0.0005   # 5bp stress
MAX_WEEKS = 13
THRESHOLDS = [2.0, 1.0]
FILTER_SETS = [(), ("F1",), ("F2",), ("F3",), ("F1", "F2", "F3")]

GO_WEEKS = 8           # gap-origin look-back
GO_SPOT_SHARE = 0.5    # enter only if spot made more than half of the gap's change
N_TRIALS = 12          # 10 frozen variants + 2 exploratory gap-origin variants
F1_Z = 1.5             # positioning z beyond this = crowded
F3_PCT = 0.80          # risk-off when credit spread > trailing 80th percentile
ROLL = 156             # weeks for the positioning z-score and the risk-off percentile


# ---------------------------------------------------------------------------
# 1. Inputs: weekly signal panel + daily execution prices and rates
# ---------------------------------------------------------------------------
def load_inputs():
    df = model.load_data()
    spec = model.SPECS[model.PRIMARY]
    fv, coefs = model.fair_value(df, spec["drivers"], spec["window"])

    w = pd.read_csv(ROOT / "data" / "panel_weekly.csv", index_col=0, parse_dates=True)
    sig = fv[["spot", "fair_value", "log_fv", "resid", "z"]].copy()
    sig["gap_pct"] = 100 * sig["resid"]

    # F1 positioning: leveraged-fund net CAD / OI, z-scored over 156w (data published by t).
    pos = w["cot_lev_net_oi"].reindex(sig.index)
    sig["pos_z"] = (pos - pos.rolling(ROLL, min_periods=52).mean()) / pos.rolling(ROLL, min_periods=52).std()

    # F2 CTA trend: mean of signs of 13/26/52-week USDCAD returns (Friday closes).
    logs = np.log(df["usdcad"])
    trend = sum(np.sign(logs - logs.shift(h)) for h in (13, 26, 52)) / 3
    sig["trend"] = trend.reindex(sig.index)

    # F3 risk-off: Baa-10y spread above its 80th percentile over the previous 156 weeks.
    baa = w["baa10y"].reindex(df.index)
    p80 = baa.shift(1).rolling(ROLL, min_periods=52).quantile(F3_PCT)
    sig["baa10y"] = baa.reindex(sig.index)
    sig["risk_off"] = (baa > p80).reindex(sig.index)

    # GO gap origin (exploratory): over the last 8 weeks, how much of the change in the gap
    # (log spot - log FV) came from spot moving vs the real-time fair value moving?
    d_spot = np.log(sig["spot"]) - np.log(sig["spot"]).shift(GO_WEEKS)
    d_fv = sig["log_fv"] - sig["log_fv"].shift(GO_WEEKS)
    d_gap = d_spot - d_fv
    sig["spot_share_8w"] = d_spot / d_gap.where(d_gap != 0)

    # Daily execution prices: actual DEXCAUS prints only (raw file, not forward-filled).
    px = pd.read_csv(ROOT / "data" / "raw" / "fred_usdcad.csv", index_col=0, parse_dates=True)["usdcad"]
    daily = pd.read_csv(ROOT / "data" / "panel_daily.csv", index_col=0, parse_dates=True)
    carry_diff = (daily["us_3m"] - daily["ca_3m"]) / 100          # annual, decimal; + = USD yields more

    # Execution date for each Friday = first DEXCAUS print strictly after it.
    px = px[px.index <= HARD_END]
    exec_idx = px.index.searchsorted(sig.index, side="right")
    sig["exec_date"] = [px.index[i] if i < len(px) else pd.NaT for i in exec_idx]
    sig["exec_px"] = sig["exec_date"].map(px)
    sig["carry_ann"] = sig["exec_date"].map(lambda d: carry_diff.asof(d) if pd.notna(d) else np.nan)

    sig = sig.loc[START:]
    # Keep only weeks whose holding period ends by HARD_END (next week's execution exists).
    sig["next_exec_date"] = sig["exec_date"].shift(-1)
    sig["next_exec_px"] = sig["exec_px"].shift(-1)
    sig = sig[sig["next_exec_date"].notna()]
    sig["days"] = (sig["next_exec_date"] - sig["exec_date"]).dt.days
    sig["spot_ret"] = np.log(sig["next_exec_px"] / sig["exec_px"])   # USDCAD log return over the holding week
    sig["carry_ret"] = sig["carry_ann"] * sig["days"] / 365          # for a long-USDCAD position
    return sig, df, fv, coefs


# ---------------------------------------------------------------------------
# 2. Filters
# ---------------------------------------------------------------------------
def blocked_by(row, direction, filters) -> list:
    """Which filters block an entry in `direction` (+1 long USDCAD, -1 short USDCAD)."""
    hits = []
    if "F1" in filters and pd.notna(row["pos_z"]):      # missing positioning (e.g. shutdowns) -> no block
        if direction == -1 and row["pos_z"] > F1_Z:     # buying CAD when funds already crowded long CAD
            hits.append("F1")
        if direction == +1 and row["pos_z"] < -F1_Z:    # selling CAD when funds already crowded short CAD
            hits.append("F1")
    if "F2" in filters:
        if direction == -1 and row["trend"] == 1:       # shorting USDCAD into a full up-trend
            hits.append("F2")
        if direction == +1 and row["trend"] == -1:
            hits.append("F2")
    if "F3" in filters and direction == -1 and bool(row["risk_off"]):
        hits.append("F3")                               # no long-CAD trades in risk-off
    if "GO" in filters and not (row["spot_share_8w"] > GO_SPOT_SHARE):
        hits.append("GO")                               # gap mostly built by fair value moving: skip
    return hits


# ---------------------------------------------------------------------------
# 3. The strategy engine
# ---------------------------------------------------------------------------
def run_value(sig: pd.DataFrame, thr: float, filters=()):
    """Weekly loop. Returns (weekly P&L frame, trades frame, blocked-entry log)."""
    pos, held, entry = 0, 0, None
    armed = {+1: True, -1: True}     # after a time stop, wait for |z| to drop below thr before re-entering
    weekly, trades, blocks = [], [], []

    for t, row in sig.iterrows():
        z = row["z"]
        prev = pos

        # --- exits (checked first, on this Friday's z) ---
        if pos != 0 and pd.notna(z):
            crossed = (pos == -1 and z <= 0) or (pos == +1 and z >= 0)
            timed_out = held >= MAX_WEEKS
            if crossed or timed_out:
                entry.update(exit_date=t, exit_z=z, weeks=held,
                             reason="z crossed 0" if crossed else "13w time stop")
                trades.append(entry)
                if timed_out and not crossed:
                    armed[pos] = False
                pos, held, entry = 0, 0, None

        # --- re-arm a direction once z is back inside the threshold ---
        if pd.notna(z):
            if z < thr:
                armed[-1] = True
            if z > -thr:
                armed[+1] = True

        # --- entries ---
        if pos == 0 and pd.notna(z):
            want = -1 if z >= thr else (+1 if z <= -thr else 0)
            if want != 0 and armed[want]:
                hits = blocked_by(row, want, filters)
                if hits:
                    blocks.append({"date": t, "direction": want, "z": z, "blocked_by": "+".join(hits)})
                else:
                    pos, held = want, 0
                    entry = {"entry_date": t, "direction": want, "entry_z": z, "entry_px": row["exec_px"],
                             "spot": 0.0, "carry": 0.0, "costs": 0.0}

        # --- P&L for the week we now hold (from this execution to next week's) ---
        n_trades = abs(pos - prev)                     # 1 for entry/exit, 2 for a flip
        spot = pos * row["spot_ret"]
        carry = pos * row["carry_ret"]
        cost = n_trades * COST
        cost_stress = n_trades * COST_STRESS
        weekly.append({"date": t, "pos": pos, "spot": spot, "carry": carry, "cost": cost,
                       "net": spot + carry - cost, "net_stress": spot + carry - cost_stress})
        exited = prev != 0 and pos != prev            # a trade closed this Friday (exit or flip)
        entered = pos != 0 and pos != prev            # a trade opened this Friday (entry or flip)
        if exited:
            trades[-1]["costs"] += COST               # exit cost belongs to the closed trade
        if entry is not None:
            entry["spot"] += spot
            entry["carry"] += carry
            entry["costs"] += COST if entered else 0.0
            held += 1

    if entry is not None:                               # still open at HARD_END: mark to market, no exit cost
        entry.update(exit_date=sig.index[-1], exit_z=sig["z"].iloc[-1], weeks=held, reason="open at end")
        trades.append(entry)

    weekly = pd.DataFrame(weekly).set_index("date")
    trades = pd.DataFrame(trades)
    if len(trades):
        trades["net"] = trades["spot"] + trades["carry"] - trades["costs"]
    return weekly, trades, pd.DataFrame(blocks)


def run_benchmarks(sig: pd.DataFrame) -> dict:
    out = {}
    # Buy-and-hold USDCAD (long USD): one entry, carry included.
    bh = pd.DataFrame({"pos": 1, "spot": sig["spot_ret"], "carry": sig["carry_ret"], "cost": 0.0}, index=sig.index)
    bh.iloc[0, bh.columns.get_loc("cost")] = COST
    out["buy & hold USDCAD"] = bh
    # 13-week momentum: sign of the 13w Friday-close return, rebalanced weekly.
    mom_pos = np.sign(np.log(sig["spot"]) - np.log(sig["spot"]).shift(13)).fillna(0)
    out["13w momentum"] = pd.DataFrame({"pos": mom_pos, "spot": mom_pos * sig["spot_ret"],
                                        "carry": mom_pos * sig["carry_ret"],
                                        "cost": mom_pos.diff().abs().fillna(mom_pos.abs()) * COST}, index=sig.index)
    for k, b in out.items():
        b["net"] = b["spot"] + b["carry"] - b["cost"]
        b["net_stress"] = b["spot"] + b["carry"] - b["cost"] * COST_STRESS / COST
    return out


# ---------------------------------------------------------------------------
# 4. Statistics
# ---------------------------------------------------------------------------
def nw_pvalue(x: pd.Series, lags=4) -> float:
    """Two-sided p-value that the mean weekly return is zero (Newey-West s.e.)."""
    x = x.dropna()
    if x.std() == 0 or len(x) < 10:
        return np.nan
    fit = sm.OLS(x.values, np.ones(len(x))).fit(cov_type="HAC", cov_kwds={"maxlags": lags})
    return float(fit.pvalues[0])


def max_drawdown(r: pd.Series) -> float:
    cum = r.cumsum()
    return float((cum - cum.cummax()).min())


def stats(weekly: pd.DataFrame, trades: pd.DataFrame, a: str, b: str) -> dict:
    w = weekly.loc[a:b]
    ann = 52
    vol = w["net"].std() * np.sqrt(ann)
    out = {"ann return %": 100 * w["net"].mean() * ann,
           "ann vol %": 100 * vol,
           "Sharpe": w["net"].mean() * ann / vol if vol > 0 else np.nan,
           "Sharpe @5bp": w["net_stress"].mean() * ann / vol if vol > 0 else np.nan,
           "NW p": nw_pvalue(w["net"]),
           "max DD %": 100 * max_drawdown(w["net"]),
           "% weeks in market": 100 * (w["pos"] != 0).mean(),
           "spot P&L %": 100 * w["spot"].sum(),
           "carry P&L %": 100 * w["carry"].sum(),
           "costs %": -100 * w["cost"].sum(),
           "net P&L %": 100 * w["net"].sum()}
    if trades is not None and len(trades):
        t = trades[(trades["entry_date"] >= a) & (trades["entry_date"] <= b)]
        out.update({"# trades": len(t),
                    "hit rate %": 100 * (t["net"] > 0).mean() if len(t) else np.nan,
                    "avg hold wks": t["weeks"].mean() if len(t) else np.nan})
    return out


def holm(pvals: pd.Series) -> pd.Series:
    """Holm step-down adjusted p-values."""
    p = pvals.dropna().sort_values()
    m = len(p)
    adj = np.maximum.accumulate([(m - i) * v for i, v in enumerate(p.values)])
    return pd.Series(np.minimum(adj, 1), index=p.index).reindex(pvals.index)


def clark_west(sig: pd.DataFrame, horizons=(4, 13), periods=None) -> pd.DataFrame:
    """
    Forecast test vs the driftless random walk (forecast = 0).
    Model: E[change in log spot over h weeks] = b * gap_t, b re-estimated each week
    using only pairs whose outcome was known by t (no look-ahead), no intercept.
    Clark-West (2007) adjusts the MSPE comparison for the noise of estimating b.
    """
    s = np.log(sig["spot"])
    gap = sig["resid"]
    rows = []
    for h in horizons:
        y = s.shift(-h) - s                                  # realised h-week change (Friday closes)
        fc = pd.Series(np.nan, index=sig.index)
        for i in range(len(sig)):
            known = slice(0, max(i - h + 1, 0))              # outcomes ending by week i
            x_k, y_k = gap.iloc[known], y.iloc[known]
            ok = x_k.notna() & y_k.notna()
            if ok.sum() >= 52:
                b = (x_k[ok] * y_k[ok]).sum() / (x_k[ok] ** 2).sum()
                fc.iloc[i] = b * gap.iloc[i]
        for name, (a, b_) in (periods or PERIODS).items():
            d = pd.DataFrame({"y": y, "f": fc}).loc[a:b_].dropna()
            if len(d) < 20:
                continue
            e_rw, e_m = d["y"] ** 2, (d["y"] - d["f"]) ** 2
            cw = e_rw - (e_m - d["f"] ** 2)                  # Clark-West adjusted loss differential
            fit = sm.OLS(cw.values, np.ones(len(cw))).fit(cov_type="HAC", cov_kwds={"maxlags": h})
            rows.append({"horizon wks": h, "period": name, "n": len(d),
                         "MSPE model / RW": e_m.mean() / e_rw.mean(),
                         "CW t-stat": float(fit.tvalues[0]),
                         "CW p (one-sided)": float(fit.pvalues[0] / 2 if fit.tvalues[0] > 0 else 1 - fit.pvalues[0] / 2)})
    return pd.DataFrame(rows)


# ---------------------------------------------------------------------------
# 5. Episodes and the Engel-West test
# ---------------------------------------------------------------------------
def fv_contributions(df, coefs, t0, t1):
    """Change in log FV from t0 to t1 split into driver moves (betas at t0) and beta drift."""
    drivers = model.SPECS[model.PRIMARY]["drivers"]
    parts = {d: coefs.at[t0, d] * (df.at[t1, d] - df.at[t0, d]) for d in drivers}
    return parts


def episode_table(sig, df, fv, coefs, trades_by_thr2) -> pd.DataFrame:
    """Every |z| >= 2 episode 2011-22. Episode = run of |z|>=2 weeks, same sign, gaps <= 4 weeks merged."""
    z = fv["z"].loc[START:HARD_END]
    hot = z[z.abs() >= 2]
    episodes, cur = [], None
    for t, v in hot.items():
        if cur and np.sign(v) == cur["sign"] and (t - cur["last"]).days <= 28:
            cur["last"], cur["weeks"] = t, cur["weeks"] + 1
            cur["peak_z"] = v if abs(v) > abs(cur["peak_z"]) else cur["peak_z"]
        else:
            if cur:
                episodes.append(cur)
            cur = {"start": t, "last": t, "sign": np.sign(v), "start_z": v, "peak_z": v, "weeks": 1}
    if cur:
        episodes.append(cur)

    names = {"spread_2y": "2y spread", "log_wti": "oil", "log_eurusd": "EURUSD"}
    rows = []
    for e in episodes:
        t = e["start"]
        i = fv.index.get_loc(t)
        t13b = fv.index[max(i - 13, 0)]
        # What built the gap over the previous 13 weeks: spot move vs each driver's FV effect.
        d_spot = 100 * (np.log(fv.at[t, "spot"]) - np.log(fv.at[t13b, "spot"]))
        parts = {k: 100 * v for k, v in fv_contributions(df, coefs, t13b, t).items()}
        d_gap = 100 * (fv.at[t, "resid"] - fv.at[t13b, "resid"])
        # The gap grows when spot rises or FV falls: score each source by its push on the gap.
        pushes = {"spot": d_spot, **{names[k]: -v for k, v in parts.items()}}
        main = max(pushes, key=lambda k: np.sign(d_gap) * pushes[k])
        driver_txt = (f"spot {d_spot:+.1f}%" if main == "spot"
                      else f"{main} (FV {-pushes[main]:+.1f}%)")

        # Outcome over the next 13 weeks (capped at HARD_END).
        j = min(i + 13, fv.index.get_loc(fv.loc[:HARD_END].index[-1]))
        t13 = fv.index[j]
        spot_move = 100 * (np.log(fv.at[t13, "spot"]) - np.log(fv.at[t, "spot"]))
        fv_move = 100 * (fv.at[t13, "log_fv"] - fv.at[t, "log_fv"])
        gap0 = 100 * fv.at[t, "resid"]
        closed = -np.sign(gap0) * (100 * fv.at[t13, "resid"] - gap0)   # + = gap shrank
        r = sig.loc[t] if t in sig.index else None
        tr = trades_by_thr2[trades_by_thr2["entry_date"] == t] if len(trades_by_thr2) else []
        rows.append({
            "start": t.date(), "weeks |z|>=2": e["weeks"], "start z": e["start_z"], "peak z": e["peak_z"],
            "trade": "short USDCAD" if e["sign"] > 0 else "long USDCAD",
            "spot": fv.at[t, "spot"], "gap %": gap0,
            "gap built by (prior 13w)": driver_txt,
            "F1 pos z": r["pos_z"] if r is not None else np.nan,
            "F2 trend": r["trend"] if r is not None else np.nan,
            "F3 risk-off": bool(r["risk_off"]) if r is not None else np.nan,
            "blocks": "+".join(blocked_by(r, -int(e["sign"]), ("F1", "F2", "F3"))) if r is not None else "",
            "traded (2σ, no filter)?": "yes" if len(tr) else "no (already in / disarmed)",
            "next-13w spot %": spot_move,
            "spot move in trade direction %": -np.sign(gap0) * spot_move,
            "gap closed %": closed,
            "  via spot %": -np.sign(gap0) * spot_move,
            "  via FV %": np.sign(gap0) * fv_move,
        })
    return pd.DataFrame(rows)


def engel_west(sig, df, fv, coefs, horizons=(4, 13, 26)) -> pd.DataFrame:
    """
    Regress future changes on today's gap (in %), 2011-22, Newey-West s.e. (lags = h).
    If USDCAD 'leads' fundamentals, a USD-rich gap (gap > 0) predicts the spread
    widening / FV rising, rather than spot falling.
    """
    drivers = model.SPECS[model.PRIMARY]["drivers"]
    idx = fv.loc[START:HARD_END].index
    gap = 100 * fv["resid"]
    logs = np.log(fv["spot"])
    rows = []
    for h in horizons:
        valid = [t for t in idx if fv.index.get_loc(t) + h < len(fv) and fv.index[fv.index.get_loc(t) + h] <= HARD_END]
        fut = {t: fv.index[fv.index.get_loc(t) + h] for t in valid}
        y = {
            "spot (log %)": [100 * (logs[fut[t]] - logs[t]) for t in valid],
            "fair value, actual (log %)": [100 * (fv.at[fut[t], "log_fv"] - fv.at[t, "log_fv"]) for t in valid],
            "fair value, drivers only (log %)": [100 * sum(coefs.at[t, d] * (df.at[fut[t], d] - df.at[t, d]) for d in drivers) for t in valid],
            "2y spread (bp)": [100 * (df.at[fut[t], "spread_2y"] - df.at[t, "spread_2y"]) for t in valid],
        }
        x = sm.add_constant(gap.loc[valid].values)
        for name, v in y.items():
            fit = sm.OLS(np.array(v), x).fit(cov_type="HAC", cov_kwds={"maxlags": h})
            rows.append({"horizon wks": h, "future change in": name, "n": len(valid),
                         "coef per 1% gap": fit.params[1], "NW se": fit.bse[1],
                         "NW t": fit.tvalues[1], "R2": fit.rsquared})
    return pd.DataFrame(rows)


# ---------------------------------------------------------------------------
# 6. Charts
# ---------------------------------------------------------------------------

# ---------------------------------------------------------------------------
def variant_name(thr, fs):
    return f"|z|>={thr:g}" + (" + " + "+".join(fs) if fs else " no filter")


def deflated_sharpe(r: pd.Series, sr_trial_var: float, n_trials=N_TRIALS) -> float:
    """
    Bailey & Lopez de Prado (2014) deflated Sharpe ratio (weekly units): the probability
    that the true Sharpe is > 0, after allowing for the best of n_trials looking good by luck
    and for non-normal returns.
    """
    r = r.dropna()
    if r.std() == 0 or len(r) < 20:
        return np.nan
    sr = r.mean() / r.std()
    g3, g4 = skew(r), kurtosis(r, fisher=False)
    emc = 0.5772156649
    sr0 = np.sqrt(sr_trial_var) * ((1 - emc) * norm.ppf(1 - 1 / n_trials) + emc * norm.ppf(1 - 1 / (n_trials * np.e)))
    return float(norm.cdf((sr - sr0) * np.sqrt(len(r) - 1) / np.sqrt(1 - g3 * sr + (g4 - 1) / 4 * sr ** 2)))


COLS = ["variant", "period", "ann return %", "ann vol %", "Sharpe", "Sharpe @5bp", "NW p", "Holm p", "hit rate %",
        "max DD %", "# trades", "avg hold wks", "spot P&L %", "carry P&L %", "costs %", "net P&L %", "blocked signal-weeks"]


def run_variants(sig, variants, periods):
    results, all_trades, rows = {}, {}, []
    for thr, fs in variants:
        name = variant_name(thr, fs)
        weekly, trades, blocks = run_value(sig, thr, fs)
        results[name], all_trades[name] = weekly, trades
        for p, (a, b) in periods.items():
            rows.append({"variant": name, "period": p, **stats(weekly, trades, a, b),
                         "blocked signal-weeks": int(((blocks["date"] >= a) & (blocks["date"] <= b)).sum()) if len(blocks) else 0})
    bench = run_benchmarks(sig)
    for name, w in bench.items():
        for p, (a, b) in periods.items():
            rows.append({"variant": "BENCH " + name, "period": p, **stats(w, None, a, b)})
    return results, all_trades, bench, pd.DataFrame(rows)


def main_train_validate():
    """Train + validation: 10 frozen variants + 2 exploratory gap-origin variants."""
    sig, df, fv, coefs = load_inputs()
    assert sig["next_exec_date"].max() <= HARD_END, "holdout prices leaked"
    print(f"Backtest weeks: {sig.index[0].date()} -> {sig.index[-1].date()} "
          f"(last execution {sig['next_exec_date'].max().date()})\n")

    variants = [(thr, fs) for thr in THRESHOLDS for fs in FILTER_SETS] + [(2.0, ("GO",)), (1.0, ("GO",))]
    periods = {**PERIODS, "combined 2011-22": ("2011-01-01", "2022-12-31")}
    results, all_trades, bench, table = run_variants(sig, variants, periods)
    # Holm across the 10 FROZEN variants only (GO is exploratory and reported unadjusted).
    table["Holm p"] = np.nan
    for p in periods:
        m = (table["period"] == p) & ~table["variant"].str.startswith("BENCH") & ~table["variant"].str.contains("GO")
        table.loc[m, "Holm p"] = holm(table.loc[m, "NW p"]).values
    table.to_csv(OUT / "bt_results.csv", index=False)
    pd.concat([t.assign(variant=k) for k, t in all_trades.items() if len(t)],
              ignore_index=True).to_csv(OUT / "bt_trades.csv", index=False)

    # Regime split for the two unfiltered variants: trades by entry regime.
    reg_rows = []
    for name in ["|z|>=2 no filter", "|z|>=1 no filter"]:
        t = all_trades[name].merge(sig[["risk_off", "trend", "pos_z"]], left_on="entry_date", right_index=True)
        t["trend against trade"] = (t["trend"] * t["direction"] == -1)
        t["crowded same side"] = ((t["direction"] == -1) & (t["pos_z"] > F1_Z)) | ((t["direction"] == 1) & (t["pos_z"] < -F1_Z))
        for regime in ["risk_off", "trend against trade", "crowded same side"]:
            for flag in (True, False):
                s_ = t[t[regime] == flag]
                reg_rows.append({"variant": name, "regime": regime, "state": flag, "# trades": len(s_),
                                 "avg net %": 100 * s_["net"].mean() if len(s_) else np.nan,
                                 "hit rate %": 100 * (s_["net"] > 0).mean() if len(s_) else np.nan,
                                 "total net %": 100 * s_["net"].sum()})
    regimes = pd.DataFrame(reg_rows)
    regimes.to_csv(OUT / "bt_regimes.csv", index=False)

    cw = clark_west(sig)
    cw.to_csv(OUT / "bt_random_walk_test.csv", index=False)
    episodes = episode_table(sig, df, fv, coefs, all_trades["|z|>=2 no filter"])
    episodes.to_csv(OUT / "bt_episodes.csv", index=False)
    ew = engel_west(sig, df, fv, coefs)
    ew.to_csv(OUT / "bt_engel_west.csv", index=False)
    corr = pd.DataFrame({"value 1σ": results["|z|>=1 no filter"]["net"], "value 2σ": results["|z|>=2 no filter"]["net"],
                         "momentum": bench["13w momentum"]["net"], "buy&hold": bench["buy & hold USDCAD"]["net"]}).corr()
    corr.to_csv(OUT / "bt_correlations.csv")

    pd.set_option("display.width", 250, "display.max_columns", 40, "display.precision", 3)
    for p in periods:
        print(f"=== {p}")
        print(table[table["period"] == p][COLS].drop(columns="period").to_string(index=False), "\n")


def main_holdout(dry_run: bool):
    """
    The ONE holdout run (2023-26), for the variants fixed in hypotheses.md before it.
    dry_run=True: same code path, but HARD_END stays 2022-12-30 and the 'holdout'
    period is 2017-22, so nothing from 2023+ is read.
    """
    global HARD_END
    tag = "bt_dryrun" if dry_run else "bt_holdout"
    if dry_run:
        hold = ("2017-01-01", "2022-12-31")
    else:
        px = pd.read_csv(ROOT / "data" / "raw" / "fred_usdcad.csv", index_col=0, parse_dates=True)
        HARD_END = px.index.max()
        hold = ("2023-01-01", "2026-12-31")
    sig, df, fv, coefs = load_inputs()
    print(f"[{tag}] weeks {sig.index[0].date()} -> {sig.index[-1].date()}, "
          f"last execution {sig['next_exec_date'].max().date()}\n")

    variants = [(2.0, ()), (1.0, ()), (2.0, ("GO",)), (1.0, ("GO",))]
    periods = {**PERIODS, "HOLDOUT 2023-26": hold}
    results, all_trades, bench, table = run_variants(sig, variants, periods)

    # Multiple testing on the holdout: Holm over the 2 confirmatory variants;
    # Bonferroni x12 (every trial run) as the conservative bound. GO is exploratory.
    table["Holm p"] = np.nan
    table["Bonferroni x12 p"] = np.nan
    h = table["period"] == "HOLDOUT 2023-26"
    conf = h & table["variant"].isin(["|z|>=2 no filter", "|z|>=1 no filter"])
    table.loc[conf, "Holm p"] = holm(table.loc[conf, "NW p"]).values
    strat = h & ~table["variant"].str.startswith("BENCH")
    table.loc[strat, "Bonferroni x12 p"] = np.minimum(table.loc[strat, "NW p"] * N_TRIALS, 1)

    # Deflated Sharpe: trial-Sharpe variance from the 12 variants on 2011-22 (bt_results.csv).
    prior = pd.read_csv(OUT / "bt_results.csv")
    pr = prior[(prior["period"] == "combined 2011-22") & ~prior["variant"].str.startswith("BENCH")]
    sr_var = (pr["Sharpe"] / np.sqrt(52)).var()
    table["DSR"] = np.nan
    for name, w in results.items():
        table.loc[h & (table["variant"] == name), "DSR"] = deflated_sharpe(w.loc[hold[0]:hold[1], "net"], sr_var)

    table.to_csv(OUT / f"{tag}_results.csv", index=False)
    pd.concat([t.assign(variant=k) for k, t in all_trades.items() if len(t)],
              ignore_index=True).to_csv(OUT / f"{tag}_trades.csv", index=False)
    weekly = pd.DataFrame({k: w["net"] for k, w in {**results, **{"BENCH " + k: v for k, v in bench.items()}}.items()})
    weekly.to_csv(OUT / f"{tag}_weekly_net.csv")

    # Random-walk forecast test and the episode table over the full run.
    cw_periods = {**PERIODS, "HOLDOUT 2023-26": hold}
    cw = clark_west(sig, periods=cw_periods)
    cw.to_csv(OUT / f"{tag}_random_walk_test.csv", index=False)
    episodes = episode_table(sig, df, fv, coefs, all_trades["|z|>=2 no filter"])
    episodes.to_csv(OUT / f"{tag}_episodes.csv", index=False)

    pd.set_option("display.width", 260, "display.max_columns", 40, "display.precision", 3)
    for p in periods:
        print(f"=== {p}")
        cols = COLS + (["Bonferroni x12 p", "DSR"] if p.startswith("HOLDOUT") else [])
        print(table[table["period"] == p][cols].drop(columns="period").to_string(index=False), "\n")
    print("Random-walk test\n", cw.to_string(index=False), "\n")
    print("Episodes\n", episodes.to_string(index=False))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    mode = ap.add_mutually_exclusive_group()       # one mode per run: never --holdout and --dry-run together
    mode.add_argument("--holdout", action="store_true", help="run the 2023-26 holdout ONCE")
    mode.add_argument("--dry-run", action="store_true", help="test the holdout code path on 2017-22 only")
    args = ap.parse_args()
    if args.holdout or args.dry_run:
        main_holdout(dry_run=not args.holdout)
    else:
        main_train_validate()
