"""
model.py: USDCAD fair value (no backtest).

A "spec" is a list of drivers plus an estimation window:

    log USDCAD_t = a + sum_k b_k * driver_k,t + e_t

For every Friday t, the betas are estimated on weeks BEFORE t only
(t-W .. t-1 for a rolling window of W weeks, or 2005 .. t-1 for an expanding
window). They are then applied to the drivers observed at t. So the
fair value and the residual e_t (spot - FV) are out-of-sample: week t never
helps fit the line it is judged against.

Residual z-score: e_t / std(previous 156 out-of-sample residuals), min 52 weeks.

Inputs:  data/panel_weekly.csv (built by data.py; only data published by each Friday)
Outputs: output/  - full set of charts/CSVs for the PRIMARY spec
                  - spec_comparison.csv + spec_comparison.png for all SPECS

Run:  .venv/bin/python model.py
"""

from pathlib import Path

import matplotlib
matplotlib.use("Agg")                      # write PNGs without opening windows
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import statsmodels.api as sm
from statsmodels.tsa.stattools import adfuller

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "output"
OUT.mkdir(exist_ok=True)

MIN_OBS = 156         # first fair value needs at least 3 years of history (all specs)
Z_WINDOW = 156        # weeks of past out-of-sample residuals used to scale z
Z_MIN = 52            # need at least 1 year of residual history before reporting z
NW_LAGS = 12          # Newey-West lags: residuals in level regressions are very autocorrelated

LABELS = {
    "spread_2y":  "US-CA 2y spread",
    "log_wti":    "log WTI",
    "log_eurusd": "log EURUSD (dollar factor)",
}

# window = number of weeks (rolling) or None (expanding from the first week of data).
SPECS = {
    "a_156w":          {"drivers": ["spread_2y", "log_wti", "log_eurusd"], "window": 156},
    "b_260w":          {"drivers": ["spread_2y", "log_wti", "log_eurusd"], "window": 260},
    "c_expanding":     {"drivers": ["spread_2y", "log_wti", "log_eurusd"], "window": None},
    "d_260w_no_eur":   {"drivers": ["spread_2y", "log_wti"],               "window": 260},
}
PRIMARY = "b_260w"    # spec recommended for the backtest (see notes/decisions.md, review round 1)

# Sample periods from notes/hypotheses.md.
PERIODS = {"train 2005-16": ("2005", "2016"),
           "validate 2017-22": ("2017", "2022"),
           "holdout 2023-26": ("2023", "2026")}

# Gap-closure decomposition uses train + validate only (the holdout stays untouched,
# because the spot part of a gap closure is essentially a value trade's gross return).
CLOSURE_SAMPLE = ("2005", "2022")

# Weeks with |z| >= k are counted over a common sample where every spec has a z.
COUNT_SAMPLE = ("2011-01-01", "2026-12-31")

# The ~1.47 USDCAD tops: the highest Friday close in each window.
TOP_WINDOWS = {"2016 top": ("2015-10-01", "2016-04-30"),
               "2020 top": ("2020-02-01", "2020-06-30"),
               "2025 top": ("2024-11-01", "2025-06-30")}


# ---------------------------------------------------------------------------
# 1. Data
# ---------------------------------------------------------------------------
def load_data() -> pd.DataFrame:
    w = pd.read_csv(ROOT / "data" / "panel_weekly.csv", index_col=0, parse_dates=True)
    df = pd.DataFrame(index=w.index)
    df["usdcad"] = w["usdcad"]
    df["log_usdcad"] = np.log(w["usdcad"])
    df["spread_2y"] = w["us_2y"] - w["ca_2y"]       # % points; + = US yields higher
    df["log_wti"] = np.log(w["wti"])                # Friday WTI is always > 0 (Apr-2020 low was a Monday)
    df["log_eurusd"] = np.log(w["eurusd"])          # up = EUR stronger = USD weaker
    return df.dropna()


# ---------------------------------------------------------------------------
# 2. Out-of-sample fair value
# ---------------------------------------------------------------------------
def fair_value(df: pd.DataFrame, drivers: list, window):
    """For each week t: fit OLS on weeks before t, predict week t."""
    y = df["log_usdcad"]
    X = sm.add_constant(df[drivers])
    fv_rows, coef_rows = [], []

    first = MIN_OBS if window is None else max(MIN_OBS, window)       # need a full window first
    for i in range(first, len(df)):
        t = df.index[i]
        start = 0 if window is None else i - window
        y_win, X_win = y.iloc[start:i], X.iloc[start:i]               # ends at t-1: week t excluded
        fit = sm.OLS(y_win, X_win).fit(cov_type="HAC", cov_kwds={"maxlags": NW_LAGS})

        log_fv = float(X.iloc[i] @ fit.params)                        # drivers at t x betas from the past
        fv_rows.append({"date": t, "log_fv": log_fv, "resid": y.iloc[i] - log_fv,
                        "r2": fit.rsquared})

        row = {"date": t}
        for d in drivers:
            row[d] = fit.params[d]
            row[d + "_t"] = fit.tvalues[d]                            # Newey-West t-stat
            # Standardised beta: effect of a 1-sd move in the driver, in sd's of log USDCAD.
            row[d + "_std"] = fit.params[d] * X_win[d].std() / y_win.std()
        coef_rows.append(row)

    fv = pd.DataFrame(fv_rows).set_index("date")
    coefs = pd.DataFrame(coef_rows).set_index("date")

    fv["spot"] = df["usdcad"]
    fv["fair_value"] = np.exp(fv["log_fv"])
    fv["gap_pct"] = 100 * fv["resid"]                                 # log points ~ % (+ = USD rich vs FV)
    # The z scale uses only residuals from BEFORE week t (shift(1)).
    resid_sd = fv["resid"].shift(1).rolling(Z_WINDOW, min_periods=Z_MIN).std()
    fv["z"] = fv["resid"] / resid_sd
    return fv, coefs


# ---------------------------------------------------------------------------
# 3. Summaries
# ---------------------------------------------------------------------------
def half_life(resid: pd.Series) -> float:
    """AR(1) half-life in weeks: how long until half of a gap is gone, on average."""
    r = resid.dropna()
    phi = sm.OLS(r.iloc[1:].values, sm.add_constant(r.iloc[:-1].values)).fit().params[1]
    return np.log(0.5) / np.log(phi) if 0 < phi < 1 else np.inf


def closure_decomposition(fv: pd.DataFrame, entry=1.0, max_weeks=13) -> dict:
    """
    Who closes the gap: spot or fair value?

    Episode: starts the first week |z| >= entry; ends when z crosses 0 or after
    max_weeks. For gap g = log spot - log FV, the closure is sign(g0) * (g0 - g1), so

        closure = -sign(g0) * d(log spot)   +   sign(g0) * d(log FV)
                  \\__ spot moved toward FV__/   \\__ FV moved toward spot __/

    Only the spot part could ever be earned by a value trade.
    """
    f = fv.loc[CLOSURE_SAMPLE[0]:CLOSURE_SAMPLE[1]].dropna(subset=["z"])
    spot_part, fv_part, n, i = 0.0, 0.0, 0, 0
    logs, logfv, z = np.log(f["spot"]).values, f["log_fv"].values, f["z"].values
    while i < len(f):
        if abs(z[i]) >= entry:
            sgn = np.sign(z[i])
            j = i + 1
            while j < len(f) and j - i < max_weeks and np.sign(z[j]) == sgn:
                j += 1
            j = min(j, len(f) - 1)
            spot_part += -sgn * (logs[j] - logs[i])
            fv_part += sgn * (logfv[j] - logfv[i])
            n += 1
            i = j + 1
        else:
            i += 1
    total = spot_part + fv_part
    return {"closure_episodes": n,
            "avg_closure_pct": 100 * total / n if n else np.nan,
            "avg_spot_part_pct": 100 * spot_part / n if n else np.nan,
            "avg_fv_part_pct": 100 * fv_part / n if n else np.nan,
            "spot_share_of_closure": spot_part / total if total else np.nan}


def tops(fv: pd.DataFrame) -> dict:
    out = {}
    for name, (a, b) in TOP_WINDOWS.items():
        t = fv.loc[a:b, "spot"].idxmax()
        near = fv.loc[t - pd.Timedelta(weeks=8): t + pd.Timedelta(weeks=8), "z"]
        out[f"z {name} ({t.date()})"] = fv.at[t, "z"]
        out[f"max z ±8w {name}"] = near.max()
    return out


def beta_stability(coefs: pd.DataFrame, drivers: list) -> dict:
    """% of weeks (2011+) where each beta is significant (|NW t|>2) with the expected sign,
    and how often it flips sign."""
    expected = {"spread_2y": +1, "log_wti": -1, "log_eurusd": -1}
    c = coefs.loc[COUNT_SAMPLE[0]:]
    out = {}
    for d in drivers:
        out[f"% wks signif. right sign: {d}"] = 100 * (np.sign(c[d]) == expected[d]).where(c[d + "_t"].abs() > 2, False).mean()
        out[f"sign flips: {d}"] = int((np.sign(c[d]).diff().abs() > 0).sum())
    return out


def compare_specs(df: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    rows, results = [], {}
    for name, spec in SPECS.items():
        fv, coefs = fair_value(df, spec["drivers"], spec["window"])
        results[name] = (fv, coefs)
        t = fv.index[-1]
        zc = fv.loc[COUNT_SAMPLE[0]:COUNT_SAMPLE[1], "z"]
        row = {"spec": name,
               "drivers": " + ".join(spec["drivers"]),
               "window": spec["window"] or "expanding",
               f"spot {t.date()}": fv.at[t, "spot"],
               "fair value today": fv.at[t, "fair_value"],
               "gap % today": fv.at[t, "gap_pct"],
               "z today": fv.at[t, "z"],
               **tops(fv),
               "weeks |z|>=1 (2011+)": int((zc.abs() >= 1).sum()),
               "weeks |z|>=1.5 (2011+)": int((zc.abs() >= 1.5).sum()),
               "weeks |z|>=2 (2011+)": int((zc.abs() >= 2).sum()),
               "weeks with z (2011+)": int(zc.notna().sum()),
               "resid sd % (2011+)": 100 * fv.loc[COUNT_SAMPLE[0]:, "resid"].std(),
               "half-life wks (2011+)": half_life(fv.loc[COUNT_SAMPLE[0]:, "resid"]),
               "ADF p (2011+)": adfuller(fv.loc[COUNT_SAMPLE[0]:, "resid"], autolag="AIC")[1],
               **beta_stability(coefs, spec["drivers"]),
               **closure_decomposition(fv)}
        rows.append(row)
    return pd.DataFrame(rows).set_index("spec").T, results


def driver_table(coefs: pd.DataFrame, drivers: list) -> pd.DataFrame:
    """Per period: average beta and standardised beta, % windows significant by sign."""
    rows = []
    for name, (a, b) in PERIODS.items():
        c = coefs.loc[a:b]
        for d in drivers:
            rows.append({"period": name, "driver": LABELS[d],
                         "avg_beta": c[d].mean(),
                         "avg_std_beta": c[d + "_std"].mean(),
                         "pct_signif_pos": 100 * (c[d + "_t"] > 2).mean(),
                         "pct_signif_neg": 100 * (c[d + "_t"] < -2).mean()})
    return pd.DataFrame(rows)


def residual_diagnostics(fv: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for name, (a, b) in PERIODS.items():
        f = fv.loc[a:b]
        rows.append({"period": name, "weeks": len(f),
                     "resid_sd_pct": 100 * f["resid"].std(),
                     "half_life_weeks": half_life(f["resid"]),
                     "adf_pvalue": adfuller(f["resid"].dropna(), autolag="AIC")[1],
                     "pct_weeks_abs_z_ge_1": 100 * (f["z"].abs() >= 1).mean(),
                     "pct_weeks_abs_z_ge_2": 100 * (f["z"].abs() >= 2).mean(),
                     "avg_window_r2": f["r2"].mean()})
    return pd.DataFrame(rows)


def tops_table(fv: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for name, (a, b) in TOP_WINDOWS.items():
        t = fv.loc[a:b, "spot"].idxmax()
        near = fv.loc[t - pd.Timedelta(weeks=8): t + pd.Timedelta(weeks=8)]
        rows.append({"top": name, "date": t.date(), "spot": fv.at[t, "spot"],
                     "fair_value": fv.at[t, "fair_value"], "gap_pct": fv.at[t, "gap_pct"],
                     "z_at_top": fv.at[t, "z"], "max_z_within_8w": near["z"].max(),
                     "date_of_max_z": near["z"].idxmax().date()})
    return pd.DataFrame(rows)


def latest_snapshot(df, fv, coefs, drivers):
    """Today's FV, gap, z; and what moved FV over the last 52 weeks, by driver."""
    t = fv.index[-1]
    snap = pd.DataFrame([{"date": t.date(), "spot": fv.at[t, "spot"],
                          "fair_value": fv.at[t, "fair_value"],
                          "gap_pct": fv.at[t, "gap_pct"], "z": fv.at[t, "z"],
                          "window_r2": fv.at[t, "r2"]}])
    # Contribution of each driver to the change in log FV over 52 weeks, using the
    # CURRENT betas (so the parts add up to the change under today's model).
    t0 = df.index[df.index.get_loc(t) - 52]
    contrib = pd.DataFrame([{"driver": LABELS[d],
                             "value_52w_ago": df.at[t0, d], "value_now": df.at[t, d],
                             "beta_now": coefs.at[t, d],
                             "contribution_to_fv_pct": 100 * coefs.at[t, d] * (df.at[t, d] - df.at[t0, d])}
                            for d in drivers])
    contrib.loc[len(contrib)] = {"driver": "TOTAL change in FV (current betas)",
                                 "contribution_to_fv_pct": contrib["contribution_to_fv_pct"].sum()}
    contrib.loc[len(contrib)] = {"driver": "ACTUAL change in spot",
                                 "contribution_to_fv_pct": 100 * (df.at[t, "log_usdcad"] - df.at[t0, "log_usdcad"])}
    return snap, contrib


# ---------------------------------------------------------------------------
# 4. Charts
# ---------------------------------------------------------------------------
def shade_periods(ax):
    ax.axvspan(pd.Timestamp("2017-01-01"), pd.Timestamp("2022-12-31"), color="0.93", zorder=0)
    ax.axvspan(pd.Timestamp("2023-01-01"), pd.Timestamp("2026-12-31"), color="0.85", zorder=0)


def plot_betas(coefs, drivers, tag):
    fig, axes = plt.subplots(len(drivers), 1, figsize=(10, 2.6 * len(drivers)), sharex=True)
    for ax, d in zip(np.atleast_1d(axes), drivers):
        b, se = coefs[d], coefs[d] / coefs[d + "_t"]
        ax.plot(b.index, b, lw=1.2, color="C0")
        ax.fill_between(b.index, b - 2 * se, b + 2 * se, color="C0", alpha=0.2, lw=0)
        ax.axhline(0, color="k", lw=0.6)
        shade_periods(ax)
        ax.set_title(f"{LABELS[d]}: beta, ±2 Newey-West s.e.", fontsize=9, loc="left")
    fig.suptitle(f"Fair-value coefficients, spec {tag} (shading: validate 2017-22, holdout 2023-26)", fontsize=11)
    fig.tight_layout()
    fig.savefig(OUT / "rolling_betas.png", dpi=130)
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(10, 4.5))
    for d in drivers:
        ax.plot(coefs.index, coefs[d + "_std"], lw=1.2, label=LABELS[d])
    ax.axhline(0, color="k", lw=0.6)
    shade_periods(ax)
    ax.set_title(f"Standardised betas, spec {tag} (1-sd driver move, in sd of log USDCAD)", fontsize=10, loc="left")
    ax.legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(OUT / "standardised_betas.png", dpi=130)
    plt.close(fig)


def plot_fv(fv, tag):
    fig, ax = plt.subplots(figsize=(10, 4.5))
    ax.plot(fv.index, fv["spot"], lw=1.2, color="k", label="USDCAD spot")
    ax.plot(fv.index, fv["fair_value"], lw=1.2, color="C3", label=f"Fair value (spec {tag}, out-of-sample)")
    shade_periods(ax)
    ax.set_title("USDCAD: spot vs fair value", fontsize=10, loc="left")
    ax.legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(OUT / "fair_value_vs_spot.png", dpi=130)
    plt.close(fig)


def plot_z(fv, tops_df, tag):
    fig, ax = plt.subplots(figsize=(10, 4.5))
    ax.plot(fv.index, fv["z"], lw=1.0, color="C0", label="Residual z (spot vs FV)")
    for lvl, ls in [(1, ":"), (2, "--")]:
        ax.axhline(lvl, color="C3", ls=ls, lw=0.8)
        ax.axhline(-lvl, color="C2", ls=ls, lw=0.8)
    ax.axhline(0, color="k", lw=0.6)
    for _, r in tops_df.iterrows():
        d = pd.Timestamp(r["date"])
        ax.axvline(d, color="C1", lw=0.8)
        ax.annotate(f"{r['top']}\nspot {r['spot']:.3f}\nz {r['z_at_top']:+.1f}", (d, ax.get_ylim()[1] * 0.95),
                    fontsize=7, va="top", ha="left", xytext=(3, 0), textcoords="offset points")
    shade_periods(ax)
    ax.set_title(f"Residual z-score, spec {tag} (+ = USD rich / CAD cheap vs FV); lines at ±1, ±2",
                 fontsize=10, loc="left")
    fig.tight_layout()
    fig.savefig(OUT / "residual_z.png", dpi=130)
    plt.close(fig)


def plot_spec_comparison(results):
    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(10, 7.5), sharex=True,
                                   gridspec_kw={"height_ratios": [3, 2]})
    first = next(iter(results.values()))[0].loc["2015":]
    ax1.plot(first.index, first["spot"], color="k", lw=1.4, label="USDCAD spot")
    for k, (name, (fv, _)) in enumerate(results.items()):
        f = fv.loc["2015":]
        ax1.plot(f.index, f["fair_value"], lw=1.0, color=f"C{k}", label=f"FV {name}")
        ax2.plot(f.index, f["z"], lw=0.9, color=f"C{k}", label=name)
    for ax in (ax1, ax2):
        shade_periods(ax)
    for lvl in (1, 2):
        ax2.axhline(lvl, color="0.4", ls=":" if lvl == 1 else "--", lw=0.7)
        ax2.axhline(-lvl, color="0.4", ls=":" if lvl == 1 else "--", lw=0.7)
    ax1.set_title("Four out-of-sample fair values vs spot, 2015-2026", fontsize=10, loc="left")
    ax2.set_title("Residual z by spec", fontsize=10, loc="left")
    ax1.legend(fontsize=8, ncol=3)
    fig.tight_layout()
    fig.savefig(OUT / "spec_comparison.png", dpi=130)
    plt.close(fig)


# ---------------------------------------------------------------------------
def main():
    pd.set_option("display.width", 200, "display.precision", 3, "display.max_rows", 100)
    df = load_data()

    comparison, results = compare_specs(df)
    comparison.to_csv(OUT / "spec_comparison.csv")
    plot_spec_comparison(results)
    print("Spec comparison (all out-of-sample)\n", comparison, "\n")

    # Full output set for the primary spec.
    spec = SPECS[PRIMARY]
    fv, coefs = results[PRIMARY]
    drivers = spec["drivers"]
    tops_df = tops_table(fv)
    snap, contrib = latest_snapshot(df, fv, coefs, drivers)
    fv.to_csv(OUT / "fair_value.csv")
    coefs.to_csv(OUT / "rolling_coefficients.csv")
    driver_table(coefs, drivers).to_csv(OUT / "driver_summary_by_period.csv", index=False)
    residual_diagnostics(fv).to_csv(OUT / "residual_diagnostics.csv", index=False)
    tops_df.to_csv(OUT / "tops_147.csv", index=False)
    snap.to_csv(OUT / "latest_fair_value.csv", index=False)
    contrib.to_csv(OUT / "latest_fv_change_by_driver.csv", index=False)
    plot_betas(coefs, drivers, PRIMARY)
    plot_fv(fv, PRIMARY)
    plot_z(fv, tops_df, PRIMARY)

    print(f"PRIMARY spec {PRIMARY}: FV from {fv.index[0].date()}, z from {fv['z'].first_valid_index().date()}")
    print(driver_table(coefs, drivers), "\n")
    print(residual_diagnostics(fv), "\n")
    print(tops_df, "\n")
    print(snap, "\n")
    print(contrib)


if __name__ == "__main__":
    main()
