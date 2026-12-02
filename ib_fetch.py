"""
ib_fetch.py: daily bars from Interactive Brokers (TWS with an IBKR login, read-only API), DATA ONLY.
Optional: no result in the note depends on it (see README).

Safety rules:
  * data requests only: never place, modify or cancel orders; never request account or
    position data.
  * ib_async's IB.connect() ALWAYS calls reqPositions() at startup (even with readonly=True
    and fetchFields=NONE), so this script does NOT use it. It opens the API session with the
    low-level client handshake (ib.client.connectAsync) and only sends:
      - reqContractDetails (qualify contracts), reqHeadTimeStamp, reqHistoricalData.
    TWS itself pushes the managed-account list during the handshake (server-initiated);
    we never ask for it or use it.
  * clientId is not 0 (clientId 0 would bind manual TWS orders).
  * any IB error on a request -> report it and STOP (no workarounds).
  * pacing: one request at a time with pauses; daily bars only.

Steps:
  head    earliest available date for 6C (CONTFUT), EWC, SPY. Prints years of history.
  fetch   daily bars (6C: TRADES bars incl. volume; EWC, SPY: TRADES bars with volume),
          cached to data/raw/ib_*.csv. Refuses 6C if head shows < 5 years (stops).

Run:  .venv/bin/python ib_fetch.py head | fetch [6C_contfut EWC SPY]
"""

import asyncio
import sys
from pathlib import Path

import pandas as pd
from ib_async import IB, ContFuture, Forex, Index, Stock, util

ROOT = Path(__file__).resolve().parent
RAW = ROOT / "data" / "raw"
HOST, PORT, CLIENT_ID = "127.0.0.1", 7497, 17
PAUSE = 11                    # seconds between historical requests (well inside IB pacing limits)
INFO_CODES = {2104, 2106, 2107, 2108, 2158, 2119}   # "market data farm connection is OK" etc.

CONTRACTS = {
    "6C_contfut": ContFuture(symbol="CAD", exchange="CME", currency="USD"),
    "DX_contfut": ContFuture(symbol="DX", exchange="NYBOT", currency="USD"),   # ICE US Dollar Index futures
    "EWC": Stock("EWC", "SMART", "USD", primaryExchange="ARCA"),
    "SPY": Stock("SPY", "SMART", "USD", primaryExchange="ARCA"),
    # Added 2026-11-26: long-history instruments tied to earlier tests (daily, data only)
    "UUP": Stock("UUP", "SMART", "USD", primaryExchange="ARCA"),     # US dollar index bullish ETF (DXY proxy with volume)
    "FXC": Stock("FXC", "SMART", "USD", primaryExchange="ARCA"),     # CurrencyShares Canadian dollar
    "HYG": Stock("HYG", "SMART", "USD", primaryExchange="ARCA"),
    "IEF": Stock("IEF", "SMART", "USD", primaryExchange="NASDAQ"),
    "TLT": Stock("TLT", "SMART", "USD", primaryExchange="NASDAQ"),
    "USO": Stock("USO", "SMART", "USD", primaryExchange="ARCA"),
    "CPER": Stock("CPER", "SMART", "USD", primaryExchange="ARCA"),
    "XLE": Stock("XLE", "SMART", "USD", primaryExchange="ARCA"),
    "GLD": Stock("GLD", "SMART", "USD", primaryExchange="ARCA"),
    "USDCAD_ib": Forex("USDCAD"),                                    # IDEALPRO midpoint (third validation source)
    "VIX": Index("VIX", "CBOE", "USD"),
}
WHAT = {"USDCAD_ib": "MIDPOINT"}           # everything else: TRADES


class IBRequestError(RuntimeError):
    pass


async def session():
    ib = IB()
    errors = []

    def on_error(reqId, code, msg, contract):
        if code not in INFO_CODES:
            errors.append((reqId, code, msg))
    ib.errorEvent += on_error
    # Low-level handshake only: no positions / account / order requests (see module docstring).
    await ib.client.connectAsync(HOST, PORT, CLIENT_ID, timeout=10)
    return ib, errors


def check(errors, what):
    if errors:
        raise IBRequestError(f"{what}: IB error(s) {errors} -> stopping as instructed")


async def head(names=None):
    ib, errors = await session()
    out = {}
    prev = RAW / "ib_head_timestamps.csv"
    if prev.exists():
        out = pd.read_csv(prev, index_col=0).T.to_dict()
    try:
        for name in (names or list(CONTRACTS)):
            c = CONTRACTS[name]
            q = await ib.qualifyContractsAsync(c)
            check(errors, f"qualify {name}")
            if not q or q[0] is None:
                raise IBRequestError(f"could not qualify {name}")
            ts = await ib.reqHeadTimeStampAsync(q[0], whatToShow="TRADES", useRTH=False, formatDate=1)
            check(errors, f"head timestamp {name}")
            first = pd.Timestamp(ts) if ts else None
            years = (pd.Timestamp.today() - first).days / 365.25 if first is not None else None
            out[name] = {"contract": repr(q[0]), "first_date": first, "years": years}
            print(f"{name:12s} first available {first}  ({years:.1f} years)" if first is not None
                  else f"{name:12s} no head timestamp returned")
            await asyncio.sleep(PAUSE)
    finally:
        ib.disconnect()
    pd.DataFrame(out).T.to_csv(RAW / "ib_head_timestamps.csv")
    return out


async def fetch(names):
    heads = pd.read_csv(RAW / "ib_head_timestamps.csv", index_col=0)
    if "6C_contfut" in names and float(heads.loc["6C_contfut", "years"]) < 5:
        sys.exit("6C history < 5 years: stopping (fetch it deliberately only if a short sample is acceptable).")
    ib, errors = await session()
    try:
        for name in names:
            c = CONTRACTS[name]
            q = (await ib.qualifyContractsAsync(c))[0]
            check(errors, f"qualify {name}")
            years = int(min(20, float(heads.loc[name, "years"]) + 1)) if name in heads.index else 20
            bars = await ib.reqHistoricalDataAsync(
                q, endDateTime="", durationStr=f"{years} Y", barSizeSetting="1 day",
                whatToShow=WHAT.get(name, "TRADES"), useRTH=name not in WHAT, formatDate=1, keepUpToDate=False)
            check(errors, f"historical {name}")
            df = util.df(bars)
            if df is None or df.empty:
                raise IBRequestError(f"{name}: empty history")
            df.to_csv(RAW / f"ib_{name}_daily.csv", index=False)
            print(f"{name:12s} {len(df)} daily bars {df['date'].min()} -> {df['date'].max()}  cols {list(df.columns)}")
            await asyncio.sleep(PAUSE)
    finally:
        ib.disconnect()


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "head"
    try:
        names = sys.argv[2:] or list(CONTRACTS)
        asyncio.run(head(sys.argv[2:] or None) if cmd == "head" else fetch(names))
    except IBRequestError as e:
        print("STOPPED:", e)
        sys.exit(2)
