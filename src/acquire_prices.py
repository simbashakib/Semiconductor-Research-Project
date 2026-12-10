"""Download immutable local Yahoo Finance snapshots for the forecast study."""

import argparse
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from tempfile import gettempdir

import yfinance as yf

ROOT = Path(__file__).resolve().parents[1]
EQUITIES = ("NVDA", "AMD", "AVGO", "TSM", "MU", "INTC", "ASML")
TICKERS = (*EQUITIES, "SPY", "ENTG", "CPER")
PERIODS = {"development": ("2010-01-01", "2023-01-01"),
           "final": ("2023-01-01", "2026-01-01"),
           "trading_final": ("2025-12-01", "2026-12-01")}


def download(period):
    folder = ROOT / "data/raw"
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"supply_chain_{period}.csv"
    manifest = path.with_suffix(".json")
    if path.exists() or manifest.exists():
        raise FileExistsError(f"Move existing snapshot and manifest before refreshing {path}")

    start, end = PERIODS[period]
    settings = dict(start=start, end=end, interval="1d", auto_adjust=False,
                    actions=True, keepna=True, repair=False, threads=False,
                    progress=False, timeout=20)
    yf.set_tz_cache_location(str(Path(gettempdir()) / "supply-chain-yahoo"))
    prices = yf.download(list(TICKERS), **settings)
    adjusted = prices["Adj Close"].reindex(columns=list(TICKERS))
    empty = adjusted.columns[adjusted.notna().sum().eq(0)].tolist()
    if empty or adjusted.empty or not adjusted.index.is_unique:
        raise ValueError(f"Incomplete download. Empty instruments: {empty}")
    # Save the full vendor table with sufficient precision for a float round-trip.
    payload = prices.to_csv(float_format="%.17g").encode()
    metadata = dict(
        provider="Yahoo Finance via yfinance", yfinance=yf.__version__,
        retrieved_utc=datetime.now(timezone.utc).isoformat(), settings=settings,
        tickers=list(TICKERS), sha256=hashlib.sha256(payload).hexdigest(),
        rows=len(prices), first=str(prices.index.min().date()),
        last=str(prices.index.max().date()),
        adjusted_close_counts={k: int(v) for k, v in adjusted.count().items()},
    )
    with path.open("xb") as stream:
        stream.write(payload)
    with manifest.open("x") as stream:
        stream.write(json.dumps(metadata, indent=2) + "\n")
    print(json.dumps(metadata, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("period", choices=PERIODS)
    download(parser.parse_args().period)
