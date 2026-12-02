"""
build_events.py: rebuild the macro event calendars in data/events/ (2011-2024).

Sources and method (each output CSV has a `source` column per row):
  fomc.csv            Federal Reserve FOMC statement pages: dates of "monetaryYYYYMMDDa"
                      press releases on federalreserve.gov/monetarypolicy/fomchistoricalYYYY.htm
                      and fomccalendars.htm. Non-decision statements are dropped
                      (2019-10-11 bill purchases, 2020-03-31 FIMA repo, 2020-08-27 framework);
                      the Sunday 2020-03-15 cut is mapped to Monday 2020-03-16.
  boc_decisions.csv   Bank of Canada: every Tue/Wed 2011-2024 (plus 2012 Thursdays) probed for
                      the press-release URL /YYYY/MM/fad-press-release-YYYY-MM-DD/ (200 = a fixed
                      announcement date), plus the two unscheduled March 2020 cuts. Checked:
                      every change in the policy rate (Valet V39079) falls on or 1 day after a date.
  us_cpi.csv,         BLS news-release archives (bls.gov/bls/news-release/cpi.htm, empsit.htm):
  us_payrolls.csv     release dates from the archive file names. bls.gov blocks scripted access,
                      so these were collected with a web fetcher on 2026-11-26 and are stored as
                      data, not re-downloaded here.
  ca_cpi.csv          Statistics Canada "The Daily": for each reference month, the day whose Daily
                      article is "Consumer Price Index, <Month Year>". (WDS releaseTime is unusable:
                      it was re-stamped for many months.) Starts ~2012 (older Daily URLs differ).
  ca_lfs.csv          Statistics Canada "The Daily": for each month, the first day (Fri, then Thu,
                      then other weekdays, days 1-14) whose Daily article is "Labour Force Survey,
                      <previous month>". Starts April 2012 (older Daily pages use another URL scheme).

Run:  .venv/bin/python build_events.py          (re-downloads FOMC, BoC, CA CPI, CA LFS)
"""

import datetime as dt
import re
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent
EV = ROOT / "data" / "events"
UA = {"User-Agent": "Mozilla/5.0"}
YEARS = range(2011, 2025)


def get(url: str) -> str:
    return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60).read().decode("utf8", "ignore")


def status(url: str) -> int:
    try:
        return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30).status
    except urllib.error.HTTPError as e:
        return e.code
    except Exception:
        return 0


def build_fomc():
    pages = [f"https://www.federalreserve.gov/monetarypolicy/fomchistorical{y}.htm" for y in range(2011, 2021)]
    pages.append("https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm")
    dates = set()
    for p in pages:
        dates |= set(re.findall(r"monetary(20[0-9]{6})a", get(p)))
    drop = {"2019-10-11", "2020-03-31", "2020-08-27"}
    rows = []
    for d in sorted(pd.to_datetime(list(dates), format="%Y%m%d")):
        iso = d.date().isoformat()
        if d.year not in YEARS or iso in drop:
            continue
        note = "FOMC statement (federalreserve.gov monetaryYYYYMMDDa)"
        if iso == "2020-03-15":
            iso, note = "2020-03-16", "unscheduled Sunday cut 2020-03-15 -> first trading day"
        elif iso in ("2020-03-03", "2020-03-23"):
            note = "unscheduled FOMC action"
        rows.append((iso, note))
    pd.DataFrame(rows, columns=["date", "source"]).to_csv(EV / "fomc.csv", index=False)
    return len(rows)


def build_boc():
    cands = []
    d = dt.date(2011, 1, 1)
    while d <= dt.date(2024, 12, 31):
        if d.weekday() in (1, 2) or (d.year == 2012 and d.weekday() == 3):
            cands.append(d)
        d += dt.timedelta(days=1)
    url = lambda d: f"https://www.bankofcanada.ca/{d:%Y}/{d:%m}/fad-press-release-{d.isoformat()}/"
    with ThreadPoolExecutor(4) as ex:
        ok = [d for d, c in zip(cands, ex.map(lambda d: status(url(d)), cands)) if c == 200]
    rows = [(d.isoformat(), "scheduled (bankofcanada.ca fad-press-release URL exists)") for d in ok]
    rows += [("2020-03-13", "unscheduled (policy rate cut 50bp)"), ("2020-03-27", "unscheduled (policy rate cut 50bp)")]
    pd.DataFrame(sorted(rows), columns=["date", "source"]).to_csv(EV / "boc_decisions.csv", index=False)
    return len(rows)


def daily_title(day, letter):
    y = day.strftime("%y%m%d")
    try:
        h = get(f"https://www150.statcan.gc.ca/n1/daily-quotidien/{y}/dq{y}{letter}-eng.htm")
    except Exception:
        return ""
    m = re.search(r"<title>([^<]*)", h)
    return m.group(1).replace("&#160;", " ").replace("&#8212;", "-") if m else ""


def daily_has(day, pattern):
    for letter in "abc":
        t = daily_title(day, letter)
        if re.search(pattern, t, re.I):
            return t
    return None


def build_ca_cpi():
    """
    For each reference month, the Daily release "Consumer Price Index, <Month Year>" in the
    following month (weekdays, days 8-30). WDS releaseTime is NOT used: it was re-stamped
    for many months (e.g. every month from Sep 2017 to 2021 shows 2021-07-28).
    """
    def one(ref_month):
        title = r"Consumer Price Index, " + ref_month.strftime("%B %Y")
        nxt = ref_month + pd.offsets.MonthBegin(1)
        for k in range(7, 30):
            d = nxt + pd.Timedelta(days=k)
            if d.weekday() < 5 and d.month == nxt.month:
                t = daily_has(d, title)
                if t:
                    return (d.date().isoformat(), ref_month.strftime("%Y-%m"), "The Daily: " + t)
        return (None, ref_month.strftime("%Y-%m"), "NOT FOUND")
    with ThreadPoolExecutor(4) as ex:
        rows = list(ex.map(one, pd.date_range("2010-12-01", "2024-11-01", freq="MS")))
    df = pd.DataFrame(rows, columns=["date", "ref_month", "source"]).dropna(subset=["date"])
    df.to_csv(EV / "ca_cpi.csv", index=False)
    return len(df)


def build_ca_lfs():
    def one(month):
        ref = (month - pd.offsets.MonthBegin(1)).strftime("%B %Y")
        days = [month + pd.Timedelta(days=k) for k in range(14)]
        days = [x for x in days if x.weekday() == 4] + [x for x in days if x.weekday() == 3] + \
               [x for x in days if x.weekday() in (0, 1, 2)]
        for d in days:
            t = daily_has(d, r"Labour Force Survey, " + ref)
            if t:
                return (d.date().isoformat(), ref, "The Daily: " + t)
        return (None, ref, "NOT FOUND")
    with ThreadPoolExecutor(4) as ex:
        rows = list(ex.map(one, pd.date_range("2011-01-01", "2024-12-01", freq="MS")))
    df = pd.DataFrame(rows, columns=["date", "ref_month", "source"]).dropna(subset=["date"])
    df.to_csv(EV / "ca_lfs.csv", index=False)
    return len(df)


if __name__ == "__main__":
    EV.mkdir(parents=True, exist_ok=True)
    print("fomc", build_fomc())
    print("boc", build_boc())
    print("ca_cpi", build_ca_cpi())
    print("ca_lfs", build_ca_lfs())
    for f in ("us_cpi.csv", "us_payrolls.csv"):
        print(f, "kept as stored data (BLS blocks scripts):", (EV / f).exists())
