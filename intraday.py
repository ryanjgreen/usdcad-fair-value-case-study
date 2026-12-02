"""
intraday.py: Dukascopy hourly bid/ask data for 9 FX pairs: download, build, validate.

  pairs            hourly BID and ASK candles from Dukascopy (dukascopy-python), 2011 to today,
                   saved raw to data/intraday/pairs/<PAIR>_<bid|ask>_1h_<YYYY>.parquet.
                   Resumable: years already on disk are skipped (the current year is refreshed).
  build_pairs      daily bars ending 17:00 New York (bid, ask, mid OHLC) per pair, plus the
                   cleaned hourly file: data/intraday/pairs_daily.parquet, pairs_hourly.parquet.
                   Research years only (2011-2022); add --final to also build 2023+.
  validate_hourly  data-quality report for 2011-2022: coverage and spreads by pair and year,
                   USDCAD spread by New York hour, daily closes vs FRED, BoC and (optional)
                   IBKR / Yahoo. Aggregate tables go to output/validation_*.csv; row-level
                   price tables (flagged days, mismatches) go to output/local/, which git ignores.

LOCK: data from 2023-01-01 onward is the final-test window. It is downloaded but not built
or validated unless --final is passed.

(An earlier 1-minute USDCAD engine was dropped: no published result used it.)

Run:  python intraday.py pairs | build_pairs [--final] | validate_hourly
"""

import argparse
import datetime as dt
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent
IDIR = ROOT / "data" / "intraday"
START_YEAR = 2011
RESEARCH_YEARS = range(2011, 2023)
NY = "America/New_York"
PIP = 0.0001


# ---------------------------------------------------------------------------
# Download and build
# ---------------------------------------------------------------------------
PAIRS = ["USD-CAD", "AUD-USD", "NZD-USD", "USD-NOK", "EUR-USD", "USD-JPY", "GBP-USD", "USD-CHF", "USD-SEK"]
PDIR = IDIR / "pairs"


def download_pairs():
    import dukascopy_python as dk
    PDIR.mkdir(parents=True, exist_ok=True)
    utc = dt.timezone.utc
    today = dt.datetime.now(utc)
    for pair in PAIRS:
        for y in range(START_YEAR, today.year + 1):
            for side, off in [("bid", dk.OfferSide.BID), ("ask", dk.OfferSide.ASK)]:
                f = PDIR / f"{pair.replace('-', '')}_{side}_1h_{y}.parquet"
                if f.exists() and y != today.year:
                    continue
                end = min(dt.datetime(y + 1, 1, 1, tzinfo=utc), today)
                for attempt in range(3):
                    try:
                        df = dk.to_dataframe(dk.fetch_candles(pair, 1, dk.TimeUnit.HOUR, off,
                                                              dt.datetime(y, 1, 1, tzinfo=utc), end))
                        df[["open", "high", "low", "close", "volume"]].astype(float).to_parquet(f)
                        print(f"{pair} {side} {y}: {len(df)} hours", flush=True)
                        break
                    except Exception as e:
                        print(f"{pair} {side} {y}: attempt {attempt + 1} failed: {e}", flush=True)


def build_pairs(final: bool = False):
    """Daily bars ending 17:00 New York (bid, ask, mid OHLC) per pair; hourly weekend and holiday
    filler (flat, zero-volume hours) flagged and excluded, counted per day."""
    years = list(RESEARCH_YEARS) + (list(range(2023, dt.date.today().year + 1)) if final else [])
    out, hourly_out = [], []
    for pair in PAIRS:
        code = pair.replace("-", "")
        sides = {}
        for side in ("bid", "ask"):
            sides[side] = pd.concat([pd.read_parquet(PDIR / f"{code}_{side}_1h_{y}.parquet") for y in years]).sort_index()
        h = sides["bid"][["open", "high", "low", "close"]].add_prefix("bid_").join(
            sides["ask"][["open", "high", "low", "close"]].add_prefix("ask_"), how="inner")
        h["volume"] = sides["bid"]["volume"]
        for c in ("open", "high", "low", "close"):
            h[f"mid_{c}"] = (h[f"bid_{c}"] + h[f"ask_{c}"]) / 2
        ny = h.index.tz_convert(NY)
        weekend = (ny.dayofweek == 5) | ((ny.dayofweek == 4) & (ny.hour >= 17)) | ((ny.dayofweek == 6) & (ny.hour < 17))
        filler = (h["bid_high"] == h["bid_low"]) & (h["volume"].fillna(0) == 0)
        h["crossed"] = h["ask_close"] < h["bid_close"]
        live = h[~(weekend | filler)]
        live = live.assign(tday=ny_trading_date(live.index))
        agg = {}
        for p in ("bid", "ask", "mid"):
            agg.update({f"{p}_open": "first", f"{p}_high": "max", f"{p}_low": "min", f"{p}_close": "last"})
        hourly_out.append(live.assign(pair=code)[["pair", "tday"] + list(agg) + ["volume", "crossed"]])
        d = live.groupby("tday").agg({**agg, "crossed": "sum"})
        d["n_hours"] = live.groupby("tday").size()
        d = d[d.index.dayofweek < 5]
        d.insert(0, "pair", code)
        out.append(d.reset_index())
        print(f"{code}: {len(d)} days, {int(filler.sum())} filler hours flagged, {int(h['crossed'].sum())} crossed hours")
    all_ = pd.concat(out)
    all_.to_parquet(IDIR / ("pairs_daily_final.parquet" if final else "pairs_daily.parquet"))
    pd.concat(hourly_out).to_parquet(IDIR / ("pairs_hourly_final.parquet" if final else "pairs_hourly.parquet"))


def ny_trading_date(idx_utc: pd.DatetimeIndex) -> pd.DatetimeIndex:
    """FX trading day ending 17:00 New York: shift NY time by +7h and take the date."""
    return (idx_utc.tz_convert(NY) + pd.Timedelta(hours=7)).tz_localize(None).normalize()


# ---------------------------------------------------------------------------
# Validate
# ---------------------------------------------------------------------------
def validate_hourly():
    """Data-quality report from the hourly build, 2011-2022 only (2023+ is locked)."""
    out = ROOT / "output"
    local = out / "local"          # row-level licensed prices: kept out of git (see .gitignore)
    local.mkdir(parents=True, exist_ok=True)
    h = pd.read_parquet(IDIR / "pairs_hourly.parquet")
    dly = pd.read_parquet(IDIR / "pairs_daily.parquet")
    assert dly["tday"].max() < pd.Timestamp("2023-01-01"), "lock violated"
    rows, flags = [], []
    for code, g in dly.groupby("pair"):
        g = g.set_index("tday").sort_index()
        hh = h[h["pair"] == code]
        r = np.log(g["mid_close"]).diff()
        sd = r.rolling(60, min_periods=20).std().shift(1)
        adr = (g["mid_high"] - g["mid_low"]).rolling(20, min_periods=10).mean().shift(1)
        f = pd.DataFrame({
            "jump > 6 sd": r.abs() > 6 * sd,
            "range > 6 ADR": (g["mid_high"] - g["mid_low"]) > 6 * adr,
            "short day (< 18 hours)": g["n_hours"] < 18,
            "crossed hours": g["crossed"] > 0,
            "OHLC inconsistent": (g["mid_high"] < g[["mid_open", "mid_close"]].max(axis=1)) |
                                 (g["mid_low"] > g[["mid_open", "mid_close"]].min(axis=1)),
        })
        for col in f:
            for day in f.index[f[col].fillna(False)]:
                flags.append({"pair": code, "tday": day.date(), "flag": col,
                              "mid_close": g.at[day, "mid_close"], "n_hours": g.at[day, "n_hours"],
                              "ret_pct": 100 * r.get(day, np.nan)})
        for y, gy in g.groupby(g.index.year):
            hy = hh[hh["tday"].dt.year == y]
            sp = (hy["ask_close"] - hy["bid_close"]) / (0.01 if code.endswith("JPY") else PIP)
            rows.append({"pair": code, "year": y, "trading days": len(gy), "hours": len(hy),
                         "median hours/day": gy["n_hours"].median(),
                         "days < 18 hours": int((gy["n_hours"] < 18).sum()),
                         "median spread (pips, hourly close)": sp.median(),
                         "flagged days": int(f.loc[gy.index].any(axis=1).sum())})
    cov = pd.DataFrame(rows)
    flags = pd.DataFrame(flags)

    # USDCAD: spread by New York hour, and daily closes vs reference series
    u = h[h["pair"] == "USDCAD"].copy()
    ny = u.index.tz_convert(NY)
    u["ny_hour"] = ny.hour
    u["spread_pips"] = (u["ask_close"] - u["bid_close"]) / PIP
    by_hour = u.groupby("ny_hour")["spread_pips"].describe(percentiles=[0.5, 0.9])[["50%", "90%", "mean"]]
    by_hour.columns = ["median spread", "p90 spread", "mean spread"]
    ud = dly[dly["pair"] == "USDCAD"].set_index("tday")
    # FRED DEXCAUS is a noon NY rate: hourly bar starting 11:00 NY closes at 12:00 NY
    noon = u[(ny.hour == 11)]["mid_close"]
    noon.index = noon.index.tz_convert(NY).tz_localize(None).normalize()
    daymean = u[(ny.hour >= 9) & (ny.hour < 17)]
    daymean = daymean["mid_close"].groupby(daymean.index.tz_convert(NY).tz_localize(None).normalize()).mean()
    fred = pd.read_csv(ROOT / "data" / "raw" / "fred_usdcad.csv", index_col=0, parse_dates=True)["usdcad"]
    boc = pd.read_csv(ROOT / "data" / "raw" / "boc_boc_usdcad.csv", index_col=0, parse_dates=True)["boc_usdcad"]
    # Optional references: the IBKR file needs an IBKR login (ib_fetch.py), Yahoo is best-effort.
    yf_path, ib_path = ROOT / "data" / "raw" / "yf_usdcad_ohlc.csv", ROOT / "data" / "raw" / "ib_USDCAD_ib_daily.csv"
    yahoo = pd.read_csv(yf_path, index_col=0, parse_dates=True) if yf_path.exists() else None
    ibm = pd.read_csv(ib_path, parse_dates=["date"]).set_index("date") if ib_path.exists() else None
    refs = [("FRED DEXCAUS (noon NY) vs Dukascopy mid at 12:00 NY", fred, noon),
            ("BoC FXUSDCAD (daily avg, 2017+) vs Dukascopy mean mid 09-17 NY", boc, daymean)]
    if ibm is not None:
        refs.append(("IB IDEALPRO midpoint close vs Dukascopy 17:00 NY close", ibm["close"], ud["mid_close"]))
    else:
        print("no IBKR file (optional): skipping the IB comparison")
    if yahoo is not None:
        refs += [("Yahoo CAD=X close vs Dukascopy 17:00 NY close", yahoo["Close"], ud["mid_close"]),
                 ("Yahoo CAD=X open vs Dukascopy 17:00 NY open", yahoo["Open"], ud["mid_open"])]
    else:
        print("no Yahoo CAD=X file: skipping the Yahoo comparisons")
    comp = []
    for name, ref, mine in refs:
        j = pd.concat([ref.rename("ref"), mine.rename("duk")], axis=1).dropna().loc["2011":"2022"]
        dp = (j["duk"] - j["ref"]) / PIP
        comp.append({"comparison": name, "days": len(j), "median diff (pips)": dp.median(),
                     "median |diff|": dp.abs().median(), "p95 |diff|": dp.abs().quantile(0.95),
                     "max |diff|": dp.abs().max(), "days > 20 pips": int((dp.abs() > 20).sum()),
                     "days > 50 pips": int((dp.abs() > 50).sum())})
        j.assign(diff_pips=dp)[dp.abs() > 50].to_csv(local / f"validation_mismatch_{name.split()[0].lower()}.csv")
    comp = pd.DataFrame(comp)
    gap_y = ((yahoo["Open"] - yahoo["Close"].shift()).abs() / PIP).loc["2011":"2022"].median() if yahoo is not None else np.nan
    gap_d = ((ud["mid_open"] - ud["mid_close"].shift()).abs() / PIP).loc["2011":"2022"].median()

    cov.to_csv(out / "validation_coverage.csv", index=False)
    flags.to_csv(local / "validation_flagged_days.csv", index=False)
    by_hour.to_csv(out / "validation_usdcad_spread_by_hour.csv")
    comp.to_csv(out / "validation_usdcad_vs_reference.csv", index=False)
    pd.set_option("display.width", 250, "display.precision", 2, "display.max_rows", 200)
    print(cov.groupby("pair")[["trading days", "hours", "days < 18 hours", "median spread (pips, hourly close)", "flagged days"]]
          .agg({"trading days": "sum", "hours": "sum", "days < 18 hours": "sum",
                "median spread (pips, hourly close)": "median", "flagged days": "sum"}).to_string(), "\n")
    print(flags.groupby(["pair", "flag"]).size().unstack(fill_value=0).to_string(), "\n")
    print(by_hour.round(2).to_string(), "\n")
    print(comp.to_string(index=False), "\n")
    print(f"median |open - previous close|: Yahoo {gap_y:.1f} pips vs Dukascopy {gap_d:.2f} pips")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["pairs", "build_pairs", "validate_hourly"])
    ap.add_argument("--final", action="store_true", help="also build 2023+ (final-test window)")
    a = ap.parse_args()
    if a.cmd == "pairs":
        download_pairs()
    elif a.cmd == "build_pairs":
        build_pairs(final=a.final)
    else:
        validate_hourly()
