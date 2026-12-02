"""
accel_lab.py: EXPLORATORY side test of gap / fair-value ACCELERATION (decisions #72).
2011-2022 only (signal_lab's loaders enforce the 2023 lock). Tests are not trials;
trials 56-57 are logged to notes/lab_log.csv (a re-run writes to notes/lab_log_replays.csv).

Run:  .venv/bin/python accel_lab.py
"""
import json
from datetime import datetime

import numpy as np
import pandas as pd
import statsmodels.api as sm

import backtest
import model
import signal_lab as L

OUT = L.OUT / "accel"


def accel(x: pd.Series, k: int) -> pd.Series:
    """(x_t - x_{t-k}) - (x_{t-k} - x_{t-2k}) on the weekly series: change in the k-week change."""
    return (x - x.shift(k)) - (x.shift(k) - x.shift(2 * k))


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    d = L.load_usdcad_daily()
    df = L.macro_weekly()
    spec = model.SPECS["b_260w"]
    fv, _ = model.fair_value(df, spec["drivers"], spec["window"])
    grid = pd.DatetimeIndex(L.weekly_grid(d, fv))
    g, lfv = fv["resid"], fv["log_fv"]          # both out-of-sample, weekly
    sigs = pd.DataFrame({"gap a1": accel(g, 1), "gap a4": accel(g, 4),
                         "FV a1": accel(lfv, 1), "FV a4": accel(lfv, 4)}).reindex(grid)

    # ---- Test 1: ICs (signal oriented as given: + = long USDCAD)
    ic_rows = []
    for col in sigs:
        for h in (1, 2, 4):
            for per, (a, b) in L.PERIODS.items():
                ic_rows.append({"signal": col, "horizon": f"{h}w", "period": per,
                                **L.ic(sigs[col].loc[a:b], d, h, nw_lag=h)})
    ic_df = pd.DataFrame(ic_rows)

    # ---- Test 2: does gap a4 add anything beyond S1 and the 2-week gap change?
    s1, _ = L.s1_signal_checked(fv)
    ex = L.exec_day(d, grid)
    px = pd.Series(d["mid_open"].reindex(ex.values).values, index=grid)
    fwd2 = px.shift(-2) / px - 1
    X = pd.DataFrame({"gap a4": sigs["gap a4"], "S1 (-z)": (-s1["z"]).reindex(grid),
                      "gap chg 2w": (g - g.shift(2)).reindex(grid), "fwd": fwd2})
    X = X[(ex.shift(-2) <= L.END).values].dropna().loc["2011":"2022"]
    reg_rows = []
    for per, (a, b) in L.PERIODS.items():
        Z = X.loc[a:b]
        xs = (Z.drop(columns="fwd") - Z.drop(columns="fwd").mean()) / Z.drop(columns="fwd").std()
        fit = sm.OLS(Z["fwd"] / Z["fwd"].std(), sm.add_constant(xs)).fit(cov_type="HAC", cov_kwds={"maxlags": 2})
        for c in xs:
            reg_rows.append({"period": per, "regressor": c, "std coef": fit.params[c], "NW t": fit.tvalues[c],
                             "n": int(fit.nobs), "R2": fit.rsquared})
    reg_df = pd.DataFrame(reg_rows)
    corr = X.drop(columns="fwd").corr()

    # ---- Trials 56-57
    trial = L.next_trial("accel")
    prior_sr = L.prior_sharpes(trial)
    assert trial == 56, f"expected next trial 56, log says {trial}"
    res_rows, store = [], {}
    for name, col in [("sign(gap a4)", "gap a4"), ("sign(FV a4)", "FV a4")]:
        target = np.sign(sigs[col]).dropna()
        rows, p, _, _ = L.strategy_report(name, target, d, grid, trade_based=False)
        for r_ in rows:
            r_["trial"] = trial
        res_rows += rows
        store[name] = (trial, p)
        trial += 1
    res = pd.DataFrame(res_rows)
    all_sr = pd.concat([prior_sr, res.loc[res["period"] == "2011-22", "sharpe_ann"]], ignore_index=True)
    logrows = []
    for name, (tno, p) in store.items():
        dsr = backtest.deflated_sharpe(p["net"].loc[L.START:L.END], all_sr.var() / 252, int(tno))
        m = (res["strategy"] == name) & (res["period"] == "2011-22")
        res.loc[m, "DSR"] = dsr
        r0 = res[m].iloc[0]
        logrows.append({"trial": int(tno), "run_at": datetime.now().strftime("%Y-%m-%d %H:%M"),
                        "strategy_id": f"accel_lab:{name}", "window": "2011-01-01..2022-12-30", "final_test": False,
                        "kind": "strategy", "config": json.dumps({"batch": "accel", "decisions": "#72"}),
                        "n_trades": r0["n_trades"], "sharpe_ann": r0["sharpe_ann"], "max_dd_pct": r0["max_dd_pct"],
                        "dsr": dsr, "n_trials_at_run": int(tno), "source": "output/signal_lab/accel/accel_strategies.csv"})
    logrows.append({"trial": "T-accel", "run_at": datetime.now().strftime("%Y-%m-%d %H:%M"),
                    "strategy_id": "accel_lab: 36 IC tests (4 signals x 3 horizons x 3 periods) + 2w regression",
                    "window": "2011-01-01..2022-12-30", "final_test": False, "kind": "test",
                    "config": json.dumps({"batch": "accel", "decisions": "#72"}),
                    "source": "output/signal_lab/accel/accel_ic.csv"})
    L.log_rows(logrows)

    ic_df.to_csv(OUT / "accel_ic.csv", index=False)
    reg_df.to_csv(OUT / "accel_regression.csv", index=False)
    res.to_csv(OUT / "accel_strategies.csv", index=False)
    pd.set_option("display.width", 250, "display.precision", 3, "display.max_columns", 30)
    print(ic_df.pivot_table(index=["signal", "period"], columns="horizon", values=["IC", "NW t"]).round(3).to_string(), "\n")
    print(reg_df.round(3).to_string(index=False), "\n")
    print("regressor correlations 2011-22:\n", corr.round(2).to_string(), "\n")
    cols = ["trial", "strategy", "period", "sharpe_ann", "sharpe_stress_2bp", "nw_p", "hit_rate_pct", "turnover_per_yr",
            "max_dd_pct", "ann_return_pct", "carry_pct", "cost_pct", "DSR"]
    print(res[cols].to_string(index=False))


if __name__ == "__main__":
    main()
