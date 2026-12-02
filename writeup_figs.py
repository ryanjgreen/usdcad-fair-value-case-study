"""
writeup_figs.py: the 4 figures for the 2-page note, written to output/note/ as vector PDF (LaTeX)
and PNG (Word), half-page width.

  fig1_rolling_betas.pdf      spec (b) rolling 260w betas: 2y spread, oil, EURUSD (+/-2 NW s.e.)
  fig2_fair_value.pdf         spot vs spec (b) fair value since 2015, with today's gap
  fig3_gap_closure.pdf        who closes the gap: future change in spot vs fair value per 1% gap
  fig4_s1_ic.pdf              fast-gap signal (S1) information coefficient by horizon and sub-period

Inputs are existing outputs (model.py, backtest.py, signal_lab.py); nothing is re-estimated.
Run:  .venv/bin/python writeup_figs.py
"""

from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "output" / "note"          # where main.tex (PDF) and build_docx.py (PNG) look for them
OUT.mkdir(parents=True, exist_ok=True)

W = 3.4                                   # inches: half of a letter page's text width, slightly generous
INK, INK2, GRID = "#191919", "#666666", "#e6e6e6"
BLUE, ORANGE, AQUA = "#257de0", "#f47230", "#00b894"      # validated categorical slots 1-3 (dataviz palette)

plt.rcParams.update({
    "font.family": "serif", "font.serif": ["STIXGeneral", "DejaVu Serif"], "mathtext.fontset": "stix",
    "font.size": 7.5, "axes.titlesize": 8, "axes.labelsize": 7.5, "xtick.labelsize": 7, "ytick.labelsize": 7,
    "legend.fontsize": 6.8, "axes.edgecolor": INK2, "axes.linewidth": 0.6, "xtick.color": INK2, "ytick.color": INK2,
    "xtick.major.width": 0.6, "ytick.major.width": 0.6, "axes.spines.top": False, "axes.spines.right": False,
    "axes.titlelocation": "left", "legend.frameon": False, "pdf.fonttype": 42, "savefig.bbox": "tight",
    "savefig.pad_inches": 0.02, "lines.linewidth": 1.1,
})



def save(fig, name):
    """Vector PDF for the LaTeX note, high-resolution PNG for the Word note (~1800 px wide)."""
    fig.savefig(OUT / f"{name}.pdf")
    fig.savefig(OUT / f"{name}.png", dpi=530)

def fig1():
    c = pd.read_csv(ROOT / "output" / "rolling_coefficients.csv", index_col=0, parse_dates=True)
    panels = [("spread_2y", "US–CA 2y spread (per pp)", BLUE),
              ("log_wti", "Oil, log WTI", ORANGE),
              ("log_eurusd", "Dollar factor, log EURUSD", AQUA)]
    fig, axes = plt.subplots(3, 1, figsize=(W, 3.5), sharex=True)
    for ax, (k, lab, col) in zip(axes, panels):
        b, se = c[k], (c[k] / c[f"{k}_t"]).abs()
        ax.fill_between(b.index, b - 2 * se, b + 2 * se, color=col, alpha=0.18, lw=0)
        ax.plot(b.index, b, color=col)
        ax.axhline(0, color=INK, lw=0.5)
        if k == "spread_2y":
            ax.axhline(0.02, color=INK2, lw=0.7, ls="--")
            ax.text(b.index[-1], 0.02, " NEMO", color=INK2, fontsize=6.5, va="center", ha="left")
        ax.set_title(lab, fontsize=7.5, color=INK, pad=2)
        ax.grid(axis="y", color=GRID, lw=0.5)
    axes[-1].set_xlim(c.index[0], c.index[-1])
    fig.text(0.0, 1.0, "Rolling 260-week betas of log USDCAD (±2 Newey–West s.e.)", fontsize=8, color=INK, va="bottom")
    fig.tight_layout(h_pad=0.4)
    save(fig, "fig1_rolling_betas")
    plt.close(fig)


def fig2():
    fv = pd.read_csv(ROOT / "output" / "fair_value.csv", index_col=0, parse_dates=True).loc["2015":]
    t = fv.index[-1]
    fig, ax = plt.subplots(figsize=(W, 2.2))
    ax.plot(fv.index, fv["spot"], color=INK, lw=1.0, label="USDCAD spot")
    ax.plot(fv.index, fv["fair_value"], color=BLUE, lw=1.0, label="Fair value (out-of-sample)")
    ax.scatter([t], [fv.at[t, "spot"]], color=INK, s=10, zorder=5)
    ax.scatter([t], [fv.at[t, "fair_value"]], color=BLUE, s=10, zorder=5)
    ax.annotate(f"{t:%d %b %Y}: spot {fv.at[t, 'spot']:.3f}, FV {fv.at[t, 'fair_value']:.3f}\n"
                f"gap {fv.at[t, 'gap_pct']:+.1f}% (z = {fv.at[t, 'z']:+.1f})",
                xy=(t, fv.at[t, "fair_value"]), xytext=(0.98, 0.06), textcoords="axes fraction", fontsize=6.5,
                color=INK, ha="right", va="bottom", arrowprops=dict(arrowstyle="-", color=INK2, lw=0.5))
    ax.set_ylim(1.12, 1.56)
    ax.grid(axis="y", color=GRID, lw=0.5)
    ax.legend(loc="upper left", ncol=2)
    ax.set_title("USDCAD vs spec (b) fair value, weekly", color=INK)
    fig.tight_layout()
    save(fig, "fig2_fair_value")
    plt.close(fig)


def fig3():
    ew = pd.read_csv(ROOT / "output" / "bt_engel_west.csv")
    series = [("spot (log %)", "Spot", INK2), ("fair value, actual (log %)", "Fair value (total)", BLUE),
              ("fair value, drivers only (log %)", "Fair value (drivers only)", AQUA)]
    hs = [4, 13, 26]
    fig, ax = plt.subplots(figsize=(W, 2.2))
    w = 0.26
    for k, (key, lab, col) in enumerate(series):
        dd = ew[ew["future change in"] == key].set_index("horizon wks").loc[hs]
        x = np.arange(len(hs)) + (k - 1) * w
        ax.bar(x, dd["coef per 1% gap"], w * 0.92, color=col, label=lab, zorder=3)
        ax.errorbar(x, dd["coef per 1% gap"], yerr=2 * dd["NW se"], fmt="none", ecolor=INK, elinewidth=0.6, capsize=1.5, zorder=4)
    ax.axhline(0, color=INK, lw=0.5)
    ax.axhline(1, color=INK2, lw=0.5, ls=":")
    ax.axhline(-1, color=INK2, lw=0.5, ls=":")
    ax.set_xticks(range(len(hs)), [f"{h} weeks" for h in hs])
    ax.set_ylabel("change per 1% gap")
    ax.set_ylim(-1.15, 1.25)
    ax.text(-0.45, 1.03, "fair value closes the whole gap", fontsize=6, color=INK2, va="bottom", ha="left")
    ax.text(-0.45, -0.97, "spot closes the whole gap", fontsize=6, color=INK2, va="bottom", ha="left")
    ax.grid(axis="y", color=GRID, lw=0.5, zorder=0)
    ax.legend(loc="lower right", bbox_to_anchor=(1.0, 0.06), ncol=1)
    ax.set_title("Who closes the gap? Future change per 1% gap (2011–22, ±2 s.e.)", color=INK)
    fig.tight_layout()
    save(fig, "fig3_gap_closure")
    plt.close(fig)


def fig4():
    ic = pd.read_csv(ROOT / "output" / "signal_lab" / "s1_check_c_ic.csv")
    ic = ic[ic["signal"] == "S1 (-z)"]
    periods = [("2011-16", "2013–16", BLUE), ("2017-22", "2017–22", ORANGE), ("2011-22", "2013–22 (all)", INK2)]
    hs = ["1w", "2w", "4w"]
    fig, ax = plt.subplots(figsize=(W, 2.2))
    w = 0.26
    for k, (per, lab, col) in enumerate(periods):
        dd = ic[ic["period"] == per].set_index("horizon").loc[hs]
        se = dd["IC"] / dd["NW t"]
        x = np.arange(len(hs)) + (k - 1) * w
        ax.bar(x, dd["IC"], w * 0.92, color=col, label=lab, zorder=3)
        ax.errorbar(x, dd["IC"], yerr=2 * se, fmt="none", ecolor=INK, elinewidth=0.6, capsize=1.5, zorder=4)
    ax.axhline(0, color=INK, lw=0.5)
    ax.set_xticks(range(len(hs)), ["1 week", "2 weeks", "4 weeks"])
    ax.set_ylabel("Spearman IC")
    ax.grid(axis="y", color=GRID, lw=0.5, zorder=0)
    ax.legend(loc="upper left", ncol=3)
    ax.set_ylim(-0.05, 0.62)
    ax.set_title("Fast-gap signal: IC vs forward USDCAD return (±2 Newey–West s.e.)", color=INK)
    fig.tight_layout()
    save(fig, "fig4_s1_ic")
    plt.close(fig)


if __name__ == "__main__":
    for f in (fig1, fig2, fig3, fig4):
        f()
    print("saved:", sorted(p.name for p in OUT.glob("fig*_*.*")))
