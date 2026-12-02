"""
data.py — download, clean and align public data for the USDCAD fair-value case.

Sources (no API keys needed):
  * FRED (St. Louis Fed) CSV endpoint
  * Bank of Canada Valet API
  * CFTC Socrata API (Traders in Financial Futures, CAD)

Outputs:
  data/raw/<source>_<series>.csv   one file per series (date, value)
  data/panel_daily.csv             business-day panel of daily series
  data/panel_monthly.csv           month-end panel (daily series resampled + monthly series)
  data/panel_weekly.csv            Friday panel, only data published by each Friday (for model.py)
  data/manifest.json               what was pulled, first/last date, row counts, failures

Usage:
  python data.py                 # pull everything
  python data.py --find "2-year" # search Bank of Canada Valet series names (to find IDs)
"""

import argparse
import json
import sys
import urllib.request
from io import StringIO
from pathlib import Path

import pandas as pd

START = "2005-01-01"
ROOT = Path(__file__).resolve().parent
RAW = ROOT / "data" / "raw"
RAW.mkdir(parents=True, exist_ok=True)

# ---------------------------------------------------------------------------
# Series definitions. key -> (source id, description, frequency)
# Positive USDCAD = USD up / CAD down (CAD per 1 USD).
# ---------------------------------------------------------------------------
FRED_SERIES = {
    "usdcad":     ("DEXCAUS",      "USDCAD spot, CAD per USD (H.10 noon NY)", "D"),
    "us_2y":      ("DGS2",         "US 2y Treasury yield, %",                 "D"),
    "us_5y":      ("DGS5",         "US 5y Treasury yield, %",                 "D"),
    "us_10y":     ("DGS10",        "US 10y Treasury yield, %",                "D"),
    "us_3m":      ("DTB3",         "US 3m T-bill, % (carry)",                 "D"),
    "wti":        ("DCOILWTICO",   "WTI crude, USD/bbl",                      "D"),
    "brent":      ("DCOILBRENTEU", "Brent crude, USD/bbl",                    "D"),
    "vix":        ("VIXCLS",       "VIX index",                               "D"),
    "usd_broad":  ("DTWEXBGS",     "Broad trade-weighted USD index",          "D"),
    "usd_afe":    ("DTWEXAFEGS",   "USD vs advanced foreign economies",       "D"),
    "eurusd":     ("DEXUSEU",      "EURUSD, USD per EUR",                     "D"),
    "spx":        ("SP500",        "S&P 500 (FRED keeps ~10y only)",          "D"),
    "us_cpi":     ("CPIAUCSL",     "US CPI all items, SA",                    "M"),
    "us_core":    ("CPILFESL",     "US core CPI, SA",                         "M"),
    # Credit spreads for the risk-off filter. FRED only carries the last ~3 years
    # of ICE BofA HY OAS (licensing), so BAA10Y is the long-history proxy.
    "hy_oas":     ("BAMLH0A0HYM2", "US HY OAS, % (FRED keeps ~3y only)",      "D"),
    "baa10y":     ("BAA10Y",       "Moody's Baa minus 10y Treasury, %",       "D"),
    # Exploratory phase (2026-11-26)
    "usdjpy":     ("DEXJPUS",      "USDJPY, JPY per USD",                     "D"),
    "nasdaq":     ("NASDAQCOM",    "NASDAQ Composite (equity proxy; FRED SP500 only 2016+)", "D"),
    "copper":     ("PCOPPUSDM",    "Copper, USD/tonne (IMF, monthly; no free daily source)", "M"),
    "ca_epu":     ("CANEPUINDXM",  "Economic Policy Uncertainty, Canada (Baker-Bloom-Davis)", "M"),
}
# MOVE index (ICE BofA) is not on FRED and has no free official source, so it comes from
# Yahoo (^MOVE, below). It is used only in the exploratory ML run wf3.

# Yahoo Finance via yfinance (unofficial API; used where no free official source exists).
# Stooq was the first choice for USDCAD OHLC but now serves a JavaScript bot check, so
# Yahoo's CAD=X is used. Cached under data/raw/yf_*.csv. A failed symbol is logged, not fatal.
YF_SYMBOLS = {
    "usdcad_ohlc": "CAD=X",    # USDCAD daily OHLC (for the exhaustion strategy)
    "move":        "^MOVE",    # ICE BofA MOVE index (Treasury implied vol)
    "copper_d":    "HG=F",     # COMEX copper front-month futures
    "gspc":        "^GSPC",    # S&P 500
    "gsptse":      "^GSPTSE",  # S&P/TSX Composite
    "ewc":         "EWC",      # iShares MSCI Canada (cached only)
    "spy":         "SPY",      # (cached only)
    "hyg":         "HYG",      # iShares HY corporate bond ETF (cached only)
    "ief":         "IEF",      # iShares 7-10y Treasury ETF (cached only)
}
YF_INTO_PANEL = ["move", "copper_d", "gspc", "gsptse"]     # close prices added to the daily/weekly panels

# Trade Policy Uncertainty (Caldara, Iacoviello et al.), monthly sheet of the public workbook.
TPU_URL = "https://www.matteoiacoviello.com/tpu_files/tpu_web_latest.xlsx"

# Event calendars live in data/events/*.csv (built by build_events.py from Fed, BoC,
# BLS and Statistics Canada sources). data.py turns them into event-day rate changes.
EVENTS = {"boc": "boc_decisions.csv", "fomc": "fomc.csv", "us_cpi": "us_cpi.csv",
          "us_payrolls": "us_payrolls.csv", "ca_cpi": "ca_cpi.csv", "ca_lfs": "ca_lfs.csv"}

BOC_SERIES = {
    "boc_usdcad": ("FXUSDCAD",            "USDCAD, BoC daily rate (2017+)",   "D"),
    "ca_2y":      ("BD.CDN.2YR.DQ.YLD",   "Canada 2y benchmark bond yield, %", "D"),
    "ca_5y":      ("BD.CDN.5YR.DQ.YLD",   "Canada 5y benchmark bond yield, %",  "D"),
    "ca_10y":     ("BD.CDN.10YR.DQ.YLD",  "Canada 10y benchmark bond yield, %", "D"),
    "ca_3m":      ("TB.CDN.90D.MID",      "Canada 3m T-bill, % (carry)",       "D"),
}

# Valet groups pull every series in the group at once.
BOC_GROUPS = {
    "bcpi":   ("BCPI_MONTHLY", "BoC commodity price index (total, energy, non-energy...)", "M"),
    "ca_cpi": ("CPI_MONTHLY",  "Canada CPI and BoC core measures",                        "M"),
}

# CFTC Traders in Financial Futures (TFF), CAD futures on CME.
CFTC_TFF = "https://publicreporting.cftc.gov/resource/gpe5-46if.json"
CFTC_CAD_CODE = "090741"

# COT reports are "as of" Tuesday and released Friday (Tue + 3 days). During US
# government shutdowns releases stopped and the backlog came out weeks later, so
# Tue + 3 would leak information. We blank report dates in these windows.
# Windows are approximate (shutdown start -> CFTC back on normal schedule).
COT_SHUTDOWNS = [("2013-09-30", "2013-11-08"),
                 ("2018-12-21", "2019-03-08"),
                 ("2025-09-30", "2026-01-23")]

# Monthly series are stamped at the end of the reference month but published
# during the following month. We treat month M as usable only from the end of
# month M+1 (conservative: e.g. Oct BCPI/CPI first used on Nov 30).
MONTHLY_RELEASE_LAG_MONTHS = 1

VALET = "https://www.bankofcanada.ca/valet"
UA = {"User-Agent": "Mozilla/5.0 (usdcad-fair-value research)"}


def _get(url: str) -> bytes:
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read()


def fetch_fred(series_id: str) -> pd.Series:
    url = f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={series_id}&cosd={START}"
    df = pd.read_csv(StringIO(_get(url).decode()))
    df.columns = ["date", "value"]                      # handles DATE / observation_date
    df["date"] = pd.to_datetime(df["date"])
    df["value"] = pd.to_numeric(df["value"], errors="coerce")  # FRED uses "." for missing
    return df.dropna().set_index("date")["value"]


def _valet_obs_to_frame(payload: dict) -> pd.DataFrame:
    rows = []
    for obs in payload.get("observations", []):
        row = {"date": obs["d"]}
        for k, v in obs.items():
            if k != "d" and isinstance(v, dict):
                row[k] = v.get("v")
        rows.append(row)
    df = pd.DataFrame(rows)
    if df.empty:
        return df
    df["date"] = pd.to_datetime(df["date"])
    df = df.set_index("date").apply(pd.to_numeric, errors="coerce")
    return df


def fetch_boc_series(series_id: str) -> pd.Series:
    url = f"{VALET}/observations/{series_id}/json?start_date={START}"
    df = _valet_obs_to_frame(json.loads(_get(url)))
    return df[series_id].dropna()


def fetch_boc_group(group: str):
    url = f"{VALET}/observations/group/{group}/json?start_date={START}"
    payload = json.loads(_get(url))
    df = _valet_obs_to_frame(payload)
    labels = {k: v.get("label", k) for k, v in payload.get("seriesDetail", {}).items()}
    return df, labels


def fetch_cftc_tff_cad() -> pd.DataFrame:
    """Leveraged-fund and asset-manager CAD futures positions, indexed by RELEASE date."""
    url = (f"{CFTC_TFF}?cftc_contract_market_code={CFTC_CAD_CODE}"
           "&$order=report_date_as_yyyy_mm_dd&$limit=5000")
    raw = pd.DataFrame(json.loads(_get(url)))
    df = pd.DataFrame({
        "report_date": pd.to_datetime(raw["report_date_as_yyyy_mm_dd"]),
        "lev_long":  pd.to_numeric(raw["lev_money_positions_long"]),
        "lev_short": pd.to_numeric(raw["lev_money_positions_short"]),
        "am_long":   pd.to_numeric(raw["asset_mgr_positions_long"]),
        "am_short":  pd.to_numeric(raw["asset_mgr_positions_short"]),
        "oi":        pd.to_numeric(raw["open_interest_all"]),
    })
    df["release_date"] = df["report_date"] + pd.Timedelta(days=3)   # Tuesday -> Friday
    for start, end in COT_SHUTDOWNS:
        bad = df["report_date"].between(start, end)
        df.loc[bad, ["lev_long", "lev_short", "am_long", "am_short", "oi"]] = float("nan")
    # Net leveraged-fund position as a share of open interest (+ = long CAD).
    df["cot_lev_net_oi"] = (df["lev_long"] - df["lev_short"]) / df["oi"]
    df["cot_am_net_oi"] = (df["am_long"] - df["am_short"]) / df["oi"]
    return df.set_index("release_date")


def fetch_tpu() -> pd.Series:
    """Monthly TPU index (reference month start)."""
    from io import BytesIO
    df = pd.read_excel(BytesIO(_get(TPU_URL)), sheet_name="TPU_MONTHLY")
    return df.set_index(pd.to_datetime(df["DATE"]))["TPU"].dropna()


def fetch_yf(symbol: str) -> pd.DataFrame:
    import yfinance as yf
    df = yf.download(symbol, start=START, progress=False, auto_adjust=False)
    if isinstance(df.columns, pd.MultiIndex):
        df.columns = df.columns.get_level_values(0)
    df = df[["Open", "High", "Low", "Close", "Adj Close"]].dropna(subset=["Close"])
    # Yahoo sometimes has a high/low that does not bracket the open/close: widen them.
    df["High"] = df[["High", "Open", "Close"]].max(axis=1)
    df["Low"] = df[["Low", "Open", "Close"]].min(axis=1)
    df.index = pd.to_datetime(df.index).tz_localize(None).normalize()
    df.index.name = "date"
    return df


def build_event_days(pd_daily: pd.DataFrame) -> pd.DataFrame:
    """
    One row per (event type, date): the event-day change in US 2y, CA 2y and the
    US-CA spread (bp), close-to-close on end-of-day yields (DGS2, BoC benchmark 2y).
    """
    rows = []
    for kind, fname in EVENTS.items():
        f = ROOT / "data" / "events" / fname
        if not f.exists():
            # The calendars ship with the repo (data/events/); FOMC, BoC, CA CPI and CA LFS can be
            # rebuilt with build_events.py. US CPI and payrolls can't be re-downloaded (bls.gov
            # blocks scripts), so a missing file is an error, not a silent skip.
            raise FileNotFoundError(f"missing event calendar {f.relative_to(ROOT)}: restore it from the "
                                    "repo (data/events/) or run build_events.py")
        for d in pd.to_datetime(pd.read_csv(f)["date"].dropna()):
            if d not in pd_daily.index:
                continue
            i = pd_daily.index.get_loc(d)
            prev, cur = pd_daily.iloc[i - 1], pd_daily.iloc[i]
            rows.append({"date": d, "event": kind,
                         "d_us2y_bp": 100 * (cur["us_2y"] - prev["us_2y"]),
                         "d_ca2y_bp": 100 * (cur["ca_2y"] - prev["ca_2y"]),
                         "d_spread_bp": 100 * ((cur["us_2y"] - cur["ca_2y"]) - (prev["us_2y"] - prev["ca_2y"]))})
    return pd.DataFrame(rows).sort_values(["date", "event"])


def find_boc(keyword: str) -> None:
    payload = json.loads(_get(f"{VALET}/lists/series/json"))
    kw = keyword.lower()
    for sid, meta in payload.get("series", {}).items():
        text = f"{sid} {meta.get('label','')} {meta.get('description','')}".lower()
        if kw in text:
            print(f"{sid:35s} {meta.get('label','')}")


def main() -> None:
    manifest, failures = {}, {}
    daily, monthly = {}, {}

    def record(key, src, sid, desc, freq, s):
        s.to_frame(key).to_csv(RAW / f"{src}_{key}.csv", index_label="date")
        (daily if freq == "D" else monthly)[key] = s
        manifest[key] = {"source": src, "id": sid, "desc": desc, "freq": freq,
                         "first": str(s.index.min().date()), "last": str(s.index.max().date()),
                         "rows": int(s.shape[0])}
        print(f"  ok   {key:12s} {sid:22s} {manifest[key]['first']} -> {manifest[key]['last']}  ({s.shape[0]} rows)")

    print("FRED")
    for key, (sid, desc, freq) in FRED_SERIES.items():
        try:
            record(key, "fred", sid, desc, freq, fetch_fred(sid))
        except Exception as e:
            failures[key] = f"FRED {sid}: {e}"
            print(f"  FAIL {key:12s} {sid}: {e}")

    print("Bank of Canada")
    for key, (sid, desc, freq) in BOC_SERIES.items():
        try:
            record(key, "boc", sid, desc, freq, fetch_boc_series(sid))
        except Exception as e:
            failures[key] = f"BoC {sid}: {e}"
            print(f"  FAIL {key:12s} {sid}: {e}")

    for key, (group, desc, freq) in BOC_GROUPS.items():
        try:
            df, labels = fetch_boc_group(group)
            for col in df.columns:
                s = df[col].dropna()
                if s.empty:
                    continue
                subkey = f"{key}__{col}"
                record(subkey, "boc", col, labels.get(col, desc), freq, s)
        except Exception as e:
            failures[key] = f"BoC group {group}: {e}"
            print(f"  FAIL {key:12s} group {group}: {e}")

    print("Yahoo Finance (yfinance)")
    for key, sym in YF_SYMBOLS.items():
        try:
            df = fetch_yf(sym)
            df.to_csv(RAW / f"yf_{key}.csv")
            manifest[key] = {"source": "yahoo/yfinance", "id": sym, "desc": key, "freq": "D",
                             "first": str(df.index.min().date()), "last": str(df.index.max().date()),
                             "rows": int(df.shape[0])}
            if key in YF_INTO_PANEL:
                daily[key] = df["Close"]
            print(f"  ok   {key:12s} {sym:22s} {manifest[key]['first']} -> {manifest[key]['last']}  ({df.shape[0]} rows)")
        except Exception as e:
            failures[key] = f"yfinance {sym}: {e}"
            print(f"  FAIL {key:12s} {sym}: {e}")

    print("Trade Policy Uncertainty")
    try:
        tpu = fetch_tpu()
        record("tpu", "iacoviello", "TPU_MONTHLY", "Trade Policy Uncertainty index", "M", tpu)
    except Exception as e:
        failures["tpu"] = f"TPU: {e}"
        print(f"  FAIL tpu          {e}")

    print("CFTC")
    cot = None
    try:
        cot = fetch_cftc_tff_cad()
        cot.to_csv(RAW / "cftc_tff_cad.csv", index_label="release_date")
        s_ = cot["cot_lev_net_oi"].dropna()
        manifest["cot_lev_net_oi"] = {"source": "cftc", "id": f"TFF {CFTC_CAD_CODE}",
                                      "desc": "Leveraged funds net CAD / OI, dated to Friday release",
                                      "freq": "W", "first": str(s_.index.min().date()),
                                      "last": str(s_.index.max().date()), "rows": int(s_.shape[0])}
        print(f"  ok   cot_lev_net_oi TFF {CFTC_CAD_CODE}  {manifest['cot_lev_net_oi']['first']} -> "
              f"{manifest['cot_lev_net_oi']['last']}  ({s_.shape[0]} rows, shutdown weeks blanked)")
    except Exception as e:
        failures["cftc"] = f"CFTC TFF: {e}"
        print(f"  FAIL cftc         {e}")

    # --- Align -------------------------------------------------------------
    if daily:
        bdays = pd.bdate_range(START, max(s.index.max() for s in daily.values()))
        pd_daily = pd.DataFrame(daily).reindex(bdays)
        # Carry forward across holidays/missing prints only (max 5 business days).
        pd_daily = pd_daily.ffill(limit=5)
        pd_daily.index.name = "date"
        pd_daily.to_csv(ROOT / "data" / "panel_daily.csv")

        pd_monthly = pd_daily.resample("ME").last()
        if monthly:
            m = pd.DataFrame(monthly)
            m.index = m.index.to_period("M").to_timestamp("M")  # month-end stamp
            pd_monthly = pd_monthly.join(m, how="left")
        pd_monthly.index.name = "date"
        pd_monthly.to_csv(ROOT / "data" / "panel_monthly.csv")

        # Weekly (Friday) panel containing ONLY what was published by each Friday.
        #   daily series   -> Friday value (already forward-filled max 5 business days)
        #   monthly series -> shifted to their assumed release date, then last known value
        #   CFTC           -> last report released on or before that Friday
        fridays = pd.date_range(START, pd_daily.index.max(), freq="W-FRI")
        pd_weekly = pd_daily.reindex(fridays)
        if monthly:
            m_avail = m.copy()
            m_avail.index = m_avail.index + pd.offsets.MonthEnd(MONTHLY_RELEASE_LAG_MONTHS)
            pd_weekly = pd_weekly.join(m_avail.reindex(fridays, method="ffill"))
        if cot is not None:
            c = cot[["cot_lev_net_oi", "cot_am_net_oi"]].sort_index()
            pd_weekly = pd_weekly.join(c.reindex(fridays, method="ffill", tolerance=pd.Timedelta(days=13)))
        pd_weekly.index.name = "date"
        pd_weekly.to_csv(ROOT / "data" / "panel_weekly.csv")

        # Raw (not forward-filled) daily panel for event studies: real prints only.
        raw_daily = pd.DataFrame(daily).sort_index()
        ev = build_event_days(raw_daily.dropna(subset=["us_2y", "ca_2y"]))
        ev.to_csv(ROOT / "data" / "event_days.csv", index=False)
        print(f"event_days.csv    {ev.shape}  {ev['event'].value_counts().to_dict()}")

        print(f"\npanel_daily.csv   {pd_daily.shape}")
        print(f"panel_monthly.csv {pd_monthly.shape}  (reference-month stamps, NOT release-lagged)")
        print(f"panel_weekly.csv  {pd_weekly.shape}  (Fridays, release-lagged: use this for modelling)")

    with open(ROOT / "data" / "manifest.json", "w") as f:
        json.dump({"start": START, "series": manifest, "failures": failures}, f, indent=2)

    if failures:
        print(f"\n{len(failures)} failure(s) — see data/manifest.json. "
              f"Use `python data.py --find <keyword>` to look up BoC IDs.")
    else:
        print("\nAll series pulled.")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--find", help="search Bank of Canada Valet series by keyword")
    args = ap.parse_args()
    if args.find:
        find_boc(args.find)
        sys.exit(0)
    main()
