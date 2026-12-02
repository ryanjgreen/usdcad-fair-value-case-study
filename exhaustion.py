"""
exhaustion.py: EXPLORATORY Part A, range-regime exhaustion strategy on daily USDCAD (2011-2024).

Rules are fixed in notes/decisions.md #44 (set before any result was seen). In short:
  triggers   (a) TD Sequential perfected setup 9, (b) RSI(15, OHLC4) divergence (pivots 20-60 bars apart)
  filters    range regime ADX(14) < 20; fair-value sign (sell only if z > 0, buy only if z < 0)
  entry      next day's open; stop 3 pips beyond the setup extreme; skip if stop > 0.5 x ADR(20)
  exits      stop; at +2 ADR trim 50% and move stop to breakeven, then trail the rest with EMA(12)
             (exit on a close back through it); full exit at next open on any opposite raw signal
  sizing     risk 1% of capital per trade; costs 2bp/fill (5bp stress); 3m T-bill carry
The fresh final-test window (2025-01 onward) is never read.

Run:  .venv/bin/python exhaustion.py
"""

from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

import backtest
import model

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "output"
FINAL_TEST_START = pd.Timestamp("2025-01-01")
START = pd.Timestamp("2011-01-01")
PIP = 0.0001
STOP_BUFFER = 3 * PIP
RISK = 0.01                       # 1% of capital at risk per trade = 1R
COST, COST_STRESS = 0.0002, 0.0005
ADX_N, RSI_N, ADR_N, EMA_N = 14, 15, 20, 12
ADX_RANGE = 20
PIVOT_K = 5                       # pivot = strict extreme of 5 bars each side; confirmed 5 bars later
DIV_MIN, DIV_MAX = 20, 60
MAX_STOP_ADR = 0.5
TARGET_ADR = 2.0
TRIM_FRAC = 0.5
SAMPLE_CHART = ("2018-01-01", "2019-12-31")
N_PRIOR_TRIALS = 15


# ---------------------------------------------------------------------------
# 1. Data and indicators
# ---------------------------------------------------------------------------
def wilder(x: pd.Series, n: int) -> pd.Series:
    return x.ewm(alpha=1 / n, adjust=False).mean()


def indicators(px: pd.DataFrame) -> pd.DataFrame:
    """Daily OHLC (columns Open, High, Low, Close) -> indicator frame used by the signals and filters."""
    O, H, L, C = px["Open"], px["High"], px["Low"], px["Close"]
    d = pd.DataFrame(index=px.index)
    d["O"], d["H"], d["L"], d["C"] = O, H, L, C

    # ADX(14), Wilder
    up, dn = H.diff(), -L.diff()
    plus_dm = up.where((up > dn) & (up > 0), 0.0)
    minus_dm = dn.where((dn > up) & (dn > 0), 0.0)
    tr = pd.concat([H - L, (H - C.shift()).abs(), (L - C.shift()).abs()], axis=1).max(axis=1)
    atr = wilder(tr, ADX_N)
    pdi, mdi = 100 * wilder(plus_dm, ADX_N) / atr, 100 * wilder(minus_dm, ADX_N) / atr
    d["adx"] = wilder(100 * (pdi - mdi).abs() / (pdi + mdi), ADX_N)

    # RSI(15) on OHLC4, Wilder
    src = (O + H + L + C) / 4
    chg = src.diff()
    rs = wilder(chg.clip(lower=0), RSI_N) / wilder(-chg.clip(upper=0), RSI_N)
    d["rsi"] = 100 - 100 / (1 + rs)

    d["adr"] = (H - L).rolling(ADR_N).mean()
    d["ema"] = C.ewm(span=EMA_N, adjust=False).mean()
    r = np.log(C).diff()
    d["rvol"] = r.rolling(20).std()
    d["high_vol"] = d["rvol"] > d["rvol"].rolling(252).median()
    return d


def add_context(d: pd.DataFrame, end: pd.Timestamp) -> pd.DataFrame:
    """Carry, MOVE regime and the spec (b) fair-value z, using data before `end` only."""
    daily = pd.read_csv(ROOT / "data" / "panel_daily.csv", index_col=0, parse_dates=True)
    daily = daily[daily.index < end]
    d["carry_ann"] = ((daily["us_3m"] - daily["ca_3m"]) / 100).reindex(d.index, method="ffill")
    move = daily["move"].dropna()
    d["high_move"] = (move > move.rolling(252).median()).reindex(d.index, method="ffill")
    # Fair-value z (spec b), computed on data before `end` only; a Friday's z is usable from that Friday.
    df = model.load_data()
    df = df[df.index < end]
    spec = model.SPECS["b_260w"]
    fv, _ = model.fair_value(df, spec["drivers"], spec["window"])
    d["fv_z"] = fv["z"].reindex(d.index, method="ffill")
    return d


def load():
    px = pd.read_csv(ROOT / "data" / "raw" / "yf_usdcad_ohlc.csv", index_col=0, parse_dates=True)
    px = px[px.index < FINAL_TEST_START][["Open", "High", "Low", "Close"]].dropna()
    return add_context(indicators(px), FINAL_TEST_START)


# ---------------------------------------------------------------------------
# 2. Signals (all known at the signal bar's close)
# ---------------------------------------------------------------------------
def td_signals(d: pd.DataFrame) -> pd.DataFrame:
    C, H, L = d["C"].values, d["H"].values, d["L"].values
    n = len(d)
    out = []
    up = dn = 0
    for t in range(4, n):
        up = up + 1 if C[t] > C[t - 4] else 0
        dn = dn + 1 if C[t] < C[t - 4] else 0
        if up == 9:          # bars t-8..t; bar 9 = t, bar 8 = t-1, bar 7 = t-2, bar 6 = t-3
            if (H[t - 1] > H[t - 3] and H[t - 1] > H[t - 2]) or (H[t] > H[t - 3] and H[t] > H[t - 2]):
                out.append((d.index[t], -1, H[t - 8:t + 1].max() + STOP_BUFFER, "TD9 sell"))
        if dn == 9:
            if (L[t - 1] < L[t - 3] and L[t - 1] < L[t - 2]) or (L[t] < L[t - 3] and L[t] < L[t - 2]):
                out.append((d.index[t], +1, L[t - 8:t + 1].min() - STOP_BUFFER, "TD9 buy"))
    return pd.DataFrame(out, columns=["date", "dir", "stop", "kind"])


def rsi_div_signals(d: pd.DataFrame) -> pd.DataFrame:
    H, L, R = d["H"].values, d["L"].values, d["rsi"].values
    n, k = len(d), PIVOT_K
    ph = [i for i in range(k, n - k) if H[i] > H[i - k:i].max() and H[i] > H[i + 1:i + k + 1].max()]
    pl = [i for i in range(k, n - k) if L[i] < L[i - k:i].min() and L[i] < L[i + 1:i + k + 1].min()]
    out = []
    for piv, price, sign in [(ph, H, -1), (pl, L, +1)]:
        for idx, i in enumerate(piv):
            prev = [j for j in piv[:idx] if DIV_MIN <= i - j <= DIV_MAX]
            if not prev:
                continue
            j = prev[-1]                                   # most recent earlier pivot 20-60 bars back
            t = i + k                                      # confirmation (signal) bar
            if t >= n:
                continue
            if sign == -1 and price[i] > price[j] and R[i] < R[j]:
                out.append((d.index[t], -1, H[i] + STOP_BUFFER, "RSI bear div"))
            if sign == +1 and price[i] < price[j] and R[i] > R[j]:
                out.append((d.index[t], +1, L[i] - STOP_BUFFER, "RSI bull div"))
    return pd.DataFrame(out, columns=["date", "dir", "stop", "kind"]).sort_values("date")


# ---------------------------------------------------------------------------
# 3. Trade simulation
# ---------------------------------------------------------------------------
def simulate(d, entries, opposite, use_range, use_fv, trim, cost=COST):
    """
    entries: signals of this trigger; opposite: ALL raw signals (both triggers) for opposite-signal exits.
    Returns daily capital P&L (fraction of capital), trade list, skipped list.
    """
    idx = d.index
    pos_in = {t: g for t, g in entries.groupby("date")}
    opp_dirs = opposite.groupby("date")["dir"].apply(set).to_dict()
    O, H, L, C = (d[c].values for c in ("O", "H", "L", "C"))
    EMA, ADR, ADX, Z, CARRY = (d[c].values for c in ("ema", "adr", "adx", "fv_z", "carry_ann"))
    pnl = np.zeros(len(idx))
    trades, skipped = [], []
    trade = None
    pending_entry = None
    first = idx.searchsorted(START)

    for k in range(first, len(idx)):
        # ---- open a pending entry at this bar's open ----
        if pending_entry is not None and trade is None:
            sig = pending_entry
            pending_entry = None
            E, S, dirn = O[k], sig["stop"], sig["dir"]
            dist = abs(E - S)
            if (dirn == -1 and S <= E) or (dirn == +1 and S >= E):
                skipped.append({**sig, "reason": "open beyond stop"})
            elif dist > MAX_STOP_ADR * sig["adr"]:
                skipped.append({**sig, "reason": f"stop {dist / PIP:.0f} pips > 0.5 ADR ({0.5 * sig['adr'] / PIP:.0f})"})
            else:
                notional = RISK / (dist / E)                  # capital-fraction notional so that 1R = 1%
                trade = {"signal_date": sig["date"], "kind": sig["kind"], "dir": dirn, "entry_date": idx[k],
                         "E": E, "S0": S, "S": S, "T": E + dirn * TARGET_ADR * sig["adr"], "notional": notional,
                         "frac": 1.0, "reached": False, "trail_from": None, "pnl": -cost * notional,
                         "fills": [("entry", idx[k], E, 1.0)], "fv_z": sig["fv_z"], "adx": sig["adx_v"],
                         "high_vol": bool(d["high_vol"].iloc[k - 1]), "high_move": d["high_move"].iloc[k - 1],
                         "ref": E}
                pnl[k] -= cost * notional

        if trade is not None:
            t_ = trade
            dirn, nt = t_["dir"], t_["notional"]

            def fill(price, frac, label):
                gain = dirn * (price - t_["ref"]) / t_["E"] * nt * t_["frac"]
                pnl[k] += gain - cost * nt * frac
                t_["pnl"] += gain - cost * nt * frac
                t_["fills"].append((label, idx[k], price, frac))

            closed = False
            # carry for the night(s) since the previous bar (position held at the previous close)
            if t_["entry_date"] != idx[k]:
                days = (idx[k] - idx[k - 1]).days
                c = dirn * CARRY[k - 1] * days / 365 * nt * t_["frac"]
                pnl[k] += c
                t_["pnl"] += c
            # 1) exit at the open on an opposite signal from the previous bar
            if t_.get("exit_next_open"):
                fill(O[k], t_["frac"], "opposite signal")
                closed = True
            # 2) gaps at the open
            elif (dirn == 1 and O[k] <= t_["S"]) or (dirn == -1 and O[k] >= t_["S"]):
                fill(O[k], t_["frac"], "stop (gap)" if not t_["reached"] else "breakeven stop (gap)")
                closed = True
            else:
                if not t_["reached"] and ((dirn == 1 and O[k] >= t_["T"]) or (dirn == -1 and O[k] <= t_["T"])):
                    hit_price = O[k]
                    target_now = True
                else:
                    target_now = False
                # 3) intrabar: stop first if both could have traded
                if (dirn == 1 and L[k] <= t_["S"]) or (dirn == -1 and H[k] >= t_["S"]):
                    if not target_now:
                        fill(t_["S"], t_["frac"], "stop" if not t_["reached"] else "breakeven stop")
                        closed = True
                if not closed and not t_["reached"] and (target_now or (dirn == 1 and H[k] >= t_["T"]) or
                                                         (dirn == -1 and L[k] <= t_["T"])):
                    price = hit_price if target_now else t_["T"]
                    if trim:
                        # realise half at the target
                        gain = dirn * (price - t_["ref"]) / t_["E"] * nt * TRIM_FRAC
                        pnl[k] += gain - cost * nt * TRIM_FRAC
                        t_["pnl"] += gain - cost * nt * TRIM_FRAC
                        t_["fills"].append(("trim 50%", idx[k], price, TRIM_FRAC))
                        t_["frac"] -= TRIM_FRAC
                    t_["reached"] = True
                    t_["S"] = t_["E"]
                    t_["trail_from"] = k + 1
                # 4) close: EMA trail (active from the bar after the target) or mark-to-market
                if not closed:
                    if t_["trail_from"] is not None and k >= t_["trail_from"] and \
                            ((dirn == 1 and C[k] < EMA[k]) or (dirn == -1 and C[k] > EMA[k])):
                        fill(C[k], t_["frac"], "EMA12 trail")
                        closed = True
                    else:
                        gain = dirn * (C[k] - t_["ref"]) / t_["E"] * nt * t_["frac"]
                        pnl[k] += gain
                        t_["pnl"] += gain
                        t_["ref"] = C[k]
            if closed:
                t_["exit_date"] = idx[k]
                t_["R"] = t_["pnl"] / RISK
                trades.append(t_)
                trade = None
            elif idx[k] in opp_dirs and (-dirn) in opp_dirs[idx[k]]:
                t_["exit_next_open"] = True

        # ---- new signal at this bar's close (only when flat) ----
        if trade is None and pending_entry is None and idx[k] in pos_in and k + 1 < len(idx):
            for _, s in pos_in[idx[k]].iterrows():
                ok = True
                if use_range and not (ADX[k] < ADX_RANGE):
                    ok = False
                if use_fv and not ((s["dir"] == -1 and Z[k] > 0) or (s["dir"] == 1 and Z[k] < 0)):
                    ok = False
                if ok:
                    pending_entry = {"date": idx[k], "dir": s["dir"], "stop": s["stop"], "kind": s["kind"],
                                     "adr": ADR[k], "fv_z": Z[k], "adx_v": ADX[k]}
                    break

    if trade is not None:                                      # open at the end of 2024: marked at last close
        trade["exit_date"] = idx[-1]
        trade["R"] = trade["pnl"] / RISK
        trade["fills"].append(("open at end (marked)", idx[-1], C[-1], trade["frac"]))
        trades.append(trade)
    daily = pd.Series(pnl, index=idx).loc[START:]
    return daily, pd.DataFrame(trades), pd.DataFrame(skipped)


# ---------------------------------------------------------------------------
# 4. Reporting
# ---------------------------------------------------------------------------
def r_stats(tr: pd.DataFrame) -> dict:
    if not len(tr):
        return {"# trades": 0}
    R = tr["R"]
    wins, losses = R[R > 0], R[R <= 0]
    # Descriptive only (not a rule change): R before costs and carry, from the fills.
    dist = (tr["E"] - tr["S0"]).abs()
    gross = [sum(fr * t["dir"] * (px - t["E"]) for lab, _, px, fr in t["fills"][1:]) / dd
             for (_, t), dd in zip(tr.iterrows(), dist)]
    bins = pd.cut(R, [-np.inf, -1.0, 0, 1, 2, 3, np.inf], labels=["<=-1", "(-1,0]", "(0,1]", "(1,2]", "(2,3]", ">3"])
    return {"# trades": len(tr), "win rate %": 100 * (R > 0).mean(),
            "avg win R": wins.mean() if len(wins) else np.nan, "avg loss R": losses.mean() if len(losses) else np.nan,
            "expectancy R": R.mean(), "total R": R.sum(), "largest R": R.max(), "2nd largest R": R.nlargest(2).iloc[-1],
            "% reached target": 100 * tr["reached"].mean(),
            "expectancy R before costs+carry": float(np.mean(gross)),
            "median stop pips": float((dist / PIP).median()), "% stops < 5 pips": float(100 * (dist / PIP < 5).mean()),
            "R dist": " ".join(f"{k}:{v}" for k, v in bins.value_counts().sort_index().items())}


def capital_stats(daily: pd.Series, daily_stress: pd.Series) -> dict:
    vol = daily.std() * np.sqrt(252)
    return {"ann return %": 100 * daily.mean() * 252, "ann vol %": 100 * vol,
            "Sharpe": daily.mean() * 252 / vol if vol > 0 else np.nan,
            "Sharpe @5bp": daily_stress.mean() * 252 / vol if vol > 0 else np.nan,
            "max DD %": 100 * backtest.max_drawdown(daily), "% days in market": 100 * (daily != 0).mean()}


def prior_trial_sharpes() -> pd.Series:
    bt = pd.read_csv(OUT / "bt_results.csv")
    a = bt[(bt["period"] == "combined 2011-22") & ~bt["variant"].str.startswith("BENCH")]["Sharpe"]
    ml = pd.read_csv(OUT / "ex_ml_results.csv")
    b = ml[(ml["period"] == "ALL 2013-24") & ml["model"].isin(["logistic", "ridge", "gbt"])]["Sharpe"]
    return pd.concat([a, b], ignore_index=True)


def plot_sample(d, results, names):
    fig, axes = plt.subplots(len(names), 1, figsize=(12, 4.2 * len(names)), sharex=True)
    a, b = SAMPLE_CHART
    s = d.loc[a:b]
    for ax, name in zip(np.atleast_1d(axes), names):
        ax.plot(s.index, s["C"], color="#191919", lw=0.9, label="USDCAD close (Yahoo CAD=X)")
        ax.plot(s.index, s["ema"], color="#666666", lw=0.7, ls="--", label="EMA(12)")
        tr = results[name]["trades"]
        tr = tr[(tr["entry_date"] >= a) & (tr["entry_date"] <= b)]
        for _, t in tr.iterrows():
            col = "#257de0" if t["dir"] == 1 else "#f47230"
            ax.scatter(t["entry_date"], t["E"], marker="^" if t["dir"] == 1 else "v", color=col, s=45, zorder=5)
            ax.hlines(t["S0"], t["entry_date"], t["exit_date"], color="#ec4647", lw=1.0)
            for label, date, price, _ in t["fills"][1:]:
                m = "o" if label.startswith("trim") else "x"
                ax.scatter(date, price, marker=m, color="#191919" if m == "x" else "#00b894", s=30, zorder=6)
        ax.set_title(f"{name}: entries (▲ buy, ▼ sell), initial stop (red), trims (●), exits (×)", fontsize=9, loc="left")
        ax.spines[["top", "right"]].set_visible(False)
    np.atleast_1d(axes)[0].legend(fontsize=8, loc="upper left")
    fig.tight_layout()
    fig.savefig(OUT / "exh_sample_trades.png", dpi=130)
    plt.close(fig)


def plot_equity_R(results, names):
    fig, ax = plt.subplots(figsize=(11, 4.8))
    colors = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647"]
    for c, name in zip(colors, names):
        tr = results[name]["trades"]
        if not len(tr):
            continue
        cum = tr.set_index("exit_date")["R"].sort_index().cumsum()
        ax.step(cum.index, cum.values, where="post", lw=1.3, color=c, label=f"{name} ({len(tr)} trades)")
    ax.axhline(0, color="#191919", lw=0.6)
    ax.set_title("Cumulative R by trade exit date, 2011-2024 (with trim; costs and carry included)", fontsize=10, loc="left")
    ax.legend(fontsize=7, ncol=2)
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    fig.savefig(OUT / "exh_equity_R.png", dpi=130)
    plt.close(fig)


def main():
    d = load()
    assert d.index.max() < FINAL_TEST_START
    td, rsi = td_signals(d), rsi_div_signals(d)
    allsig = pd.concat([td, rsi])
    print(f"signals 2011-24: TD9 {int((td['date'] >= START).sum())}, RSI div {int((rsi['date'] >= START).sum())}\n")

    results, rows = {}, []
    for trig_name, sigs in [("TD9", td), ("RSI div", rsi)]:
        for fname, (use_range, use_fv) in {"alone": (0, 0), "+range": (1, 0), "+FV": (0, 1), "+both": (1, 1)}.items():
            for trim in (True, False):
                name = f"{trig_name} {fname} {'trim' if trim else 'no-trim'}"
                daily, trades, skipped = simulate(d, sigs, allsig, use_range, use_fv, trim)
                daily_s, _, _ = simulate(d, sigs, allsig, use_range, use_fv, trim, cost=COST_STRESS)
                results[name] = {"daily": daily, "trades": trades, "skipped": skipped}
                rows.append({"variant": name, **r_stats(trades),
                             "# skipped (stop > 0.5 ADR)": int(skipped["reason"].str.startswith("stop").sum()) if len(skipped) else 0,
                             "# skipped (open beyond stop)": int((skipped["reason"] == "open beyond stop").sum()) if len(skipped) else 0,
                             **capital_stats(daily, daily_s)})
    res = pd.DataFrame(rows)

    # Deflated Sharpe with every strategy trial so far (15 prior + 16 here).
    all_sr = pd.concat([prior_trial_sharpes(), res["Sharpe"]], ignore_index=True)
    n_trials = N_PRIOR_TRIALS + len(res)
    for i, r in res.iterrows():
        res.loc[i, "DSR"] = backtest.deflated_sharpe(results[r["variant"]]["daily"], all_sr.var() / 252, n_trials)
    res.to_csv(OUT / "exh_results.csv", index=False)

    # Report-only splits by regime at entry (unfiltered triggers, with trim).
    split_rows = []
    for name in ["TD9 alone trim", "RSI div alone trim", "TD9 +both trim", "RSI div +both trim"]:
        tr = results[name]["trades"]
        if not len(tr):
            continue
        for col, lab in [("high_vol", "realised vol"), ("high_move", "MOVE"), ("adx", "ADX<20")]:
            flag = tr[col] < ADX_RANGE if col == "adx" else tr[col].astype(bool)
            for state in (True, False):
                g = tr[flag == state]
                split_rows.append({"variant": name, "split": lab, "state": "above median / yes" if state else "below / no",
                                   "# trades": len(g), "win rate %": 100 * (g["R"] > 0).mean() if len(g) else np.nan,
                                   "expectancy R": g["R"].mean() if len(g) else np.nan, "total R": g["R"].sum()})
    splits = pd.DataFrame(split_rows)
    splits.to_csv(OUT / "exh_regime_splits.csv", index=False)

    alltr = pd.concat([v["trades"].assign(variant=k) for k, v in results.items() if len(v["trades"])])
    alltr.drop(columns=["fills"]).to_csv(OUT / "exh_trades.csv", index=False)
    pd.concat([v["skipped"].assign(variant=k) for k, v in results.items() if len(v["skipped"])]).to_csv(
        OUT / "exh_skipped.csv", index=False)

    # Benchmarks (weekly engine), 2011-2024.
    backtest.HARD_END = pd.Timestamp("2024-12-31")
    sig, *_ = backtest.load_inputs()
    bench = backtest.run_benchmarks(sig)
    bench_rows = [{"benchmark": k, **backtest.stats(w, None, "2011-01-01", "2024-12-31")} for k, w in bench.items()]
    pd.DataFrame(bench_rows).to_csv(OUT / "exh_benchmarks.csv", index=False)

    plot_sample(d, results, ["TD9 alone trim", "RSI div alone trim"])
    plot_equity_R(results, [n for n in results if n.endswith(" trim")])

    pd.set_option("display.width", 260, "display.max_columns", 40, "display.precision", 2)
    print(res.drop(columns=["R dist"]).to_string(index=False), "\n")
    print(res[["variant", "R dist"]].to_string(index=False), "\n")
    print(splits.to_string(index=False), "\n")
    print(pd.DataFrame(bench_rows)[["benchmark", "ann return %", "ann vol %", "Sharpe", "max DD %"]].to_string(index=False))
    print(f"\nTrials counted for DSR: {n_trials}")


if __name__ == "__main__":
    main()
