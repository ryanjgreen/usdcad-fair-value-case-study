"""
s1_diagnostics.py: why is S1 weaker in 2017-22 than 2011-16? Diagnostics only (tests, not
trials), 2011-2022 only. Forward 2-week returns are computed on the FULL weekly grid first and
only then split by year/regime, so every forward return is a true 2-week return.

Run:  .venv/bin/python s1_diagnostics.py
"""
import json
from datetime import datetime

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import statsmodels.api as sm
from scipy.stats import spearmanr

import model
import signal_lab as L

H = 2   # weeks


def ic_masked(sig, fwd, mask):
    df = pd.DataFrame({"s": sig, "f": fwd})[mask].dropna()
    if len(df) < 20:
        return {"weeks": len(df), "IC": np.nan, "NW t": np.nan}
    rho = spearmanr(df["s"], df["f"]).correlation
    fit = sm.OLS(df["f"].rank().values, sm.add_constant(df["s"].rank().values)).fit(cov_type="HAC", cov_kwds={"maxlags": H - 1})
    return {"weeks": len(df), "IC": rho, "NW t": float(fit.tvalues[1])}


def main():
    d = L.load_usdcad_daily()
    df = L.macro_weekly()
    spec = model.SPECS["b_260w"]
    fv, coefs = model.fair_value(df, spec["drivers"], spec["window"])
    grid = pd.DatetimeIndex(L.weekly_grid(d, fv))
    s1, _ = L.s1_signal_checked(fv)
    sig = (-s1["z"]).reindex(grid)
    ex = L.exec_day(d, grid)
    px = pd.Series(d["mid_open"].reindex(ex.values).values, index=grid)
    fwd = px.shift(-H) / px - 1
    ok = pd.Series((ex.shift(-H) <= L.END).values, index=grid) & (grid >= L.START)
    rows = []
    add = lambda group, label, m: rows.append({"split": group, "subset": label, **ic_masked(sig, fwd, ok & m)})

    add("all", "2011-22", pd.Series(True, index=grid))
    add("sub-period", "2011-16", pd.Series(grid.year <= 2016, index=grid))
    add("sub-period", "2017-22", pd.Series(grid.year >= 2017, index=grid))
    for y in range(2011, 2023):
        add("calendar year", str(y), pd.Series(grid.year == y, index=grid))
    for lab, yrs in [("2017-22 excl. 2020", [2020]), ("2017-22 excl. 2020-21", [2020, 2021])]:
        add("exclusions", lab, pd.Series((grid.year >= 2017) & ~grid.year.isin(yrs), index=grid))
    add("exclusions", "2011-22 excl. 2020-21", pd.Series(~grid.year.isin([2020, 2021]), index=grid))

    r2 = fv["r2"].reindex(grid)
    med = r2[ok].median()
    beta = coefs["spread_2y"].reindex(grid)
    near = (beta >= 0.01) & (beta <= 0.04)
    rv = np.log(d["mid_close"]).diff().rolling(20).std()
    hv = (rv > rv.rolling(252).median()).reindex(grid)
    spr = df["spread_2y"].reindex(grid).abs()
    for group, m_true, lt, lf in [
        ("fit quality: in-window R2 vs median", r2 > med, f"R2 > median ({med:.2f})", "R2 <= median"),
        ("spread beta within 2x of NEMO 0.02/pp", near, "0.01 <= beta <= 0.04", "outside"),
        ("realised vol (20d vs 252d median)", hv == True, "high vol", "low vol"),
        ("|US-CA 2y spread|", spr < 0.5, "< 0.5 pp", ">= 0.5 pp")]:
        add(group, lt, m_true.fillna(False))
        add(group, lf, (~m_true.fillna(False)) & m_true.notna())
        for per, yr in [("2011-16", grid.year <= 2016), ("2017-22", grid.year >= 2017)]:
            add(group + f" [{per}]", lt, m_true.fillna(False) & pd.Series(yr, index=grid))
            add(group + f" [{per}]", lf, (~m_true.fillna(False)) & pd.Series(yr, index=grid))
    res = pd.DataFrame(rows)

    # share of time in each state by sub-period (to see if the regime mix changed)
    mix = pd.DataFrame({
        "R2 > median": (r2 > med)[ok].groupby(grid[ok].year >= 2017).mean(),
        "beta near NEMO": near[ok].groupby(grid[ok].year >= 2017).mean(),
        "high vol": (hv == True)[ok].groupby(grid[ok].year >= 2017).mean(),
        "|spread| < 0.5pp": (spr < 0.5)[ok].groupby(grid[ok].year >= 2017).mean()}).rename(index={False: "2011-16", True: "2017-22"})

    # rolling 104-week IC
    roll = []
    vals = pd.DataFrame({"s": sig, "f": fwd})[ok]
    for i in range(104, len(vals) + 1):
        w = vals.iloc[i - 104:i].dropna()
        if len(w) >= 80:                                       # need most of the window populated
            roll.append((vals.index[i - 1], spearmanr(w["s"], w["f"]).correlation))
    roll = pd.Series(dict(roll))
    roll.to_csv(L.OUT / "s1_rolling_ic_104w.csv")

    fig, ax = plt.subplots(figsize=(7, 3.2))
    for (a, b, lab) in [("2014-06-20", "2016-02-11", "Oil collapse"), ("2017-08-16", "2018-09-30", "NAFTA renegotiation"),
                        ("2020-03-01", "2022-03-16", "COVID / zero rates")]:
        ax.axvspan(pd.Timestamp(a), pd.Timestamp(b), color="#efefef", lw=0)
        ax.text(pd.Timestamp(a), 0.42, lab, fontsize=7, color="#666666", va="top")
    ax.plot(roll.index, roll.values, color="#257de0", lw=1.4)
    ax.axhline(0, color="#191919", lw=0.6)
    ax.axhline(res.loc[0, "IC"], color="#666666", lw=0.8, ls="--")
    ax.set_ylim(-0.25, 0.45)
    ax.set_ylabel("Spearman IC, 2-week horizon", fontsize=8)
    ax.set_title("S1 rolling 104-week IC (window end date); dashed = full-sample IC", fontsize=9, loc="left")
    ax.tick_params(labelsize=7)
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    fig.savefig(L.OUT / "s1_rolling_ic.png", dpi=150)
    plt.close(fig)

    res.to_csv(L.OUT / "s1_diagnostics_ic.csv", index=False)
    mix.to_csv(L.OUT / "s1_diagnostics_regime_mix.csv")
    L.log_rows([{"trial": "T-s1diag", "run_at": datetime.now().strftime("%Y-%m-%d %H:%M"),
                 "strategy_id": f"S1 weakness diagnostics ({len(res)} IC subsets, 2w)",
                 "window": "2011-01-01..2022-12-30", "final_test": False, "kind": "test",
                 "config": json.dumps({"script": "s1_diagnostics.py", "horizon_weeks": H}),
                 "source": "output/signal_lab/s1_diagnostics_ic.csv"}])
    # Is the 2013-16 vs 2017-22 difference itself significant? se(IC) ~ IC / t
    a, b = res.iloc[1], res.iloc[2]
    se = np.hypot(a["IC"] / a["NW t"], b["IC"] / b["NW t"])
    print(f"difference in IC (first half - second half) = {a['IC'] - b['IC']:.3f}, approx t = {(a['IC'] - b['IC']) / se:.2f}")
    pd.set_option("display.width", 200, "display.precision", 3, "display.max_rows", 100)
    print(res.to_string(index=False), "\n")
    print(mix.round(2).to_string())
    print("\nrolling IC: min", round(roll.min(), 3), roll.idxmin().date(), "| max", round(roll.max(), 3), roll.idxmax().date())


if __name__ == "__main__":
    main()
