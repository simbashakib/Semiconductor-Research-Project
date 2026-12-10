"""Download immutable local Yahoo Finance snapshots for the forecast study."""

import argparse
import hashlib
import json
from datetime import datetime, timezone
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory, gettempdir

import exchange_calendars as xcals
import numpy as np
import pandas as pd
import yfinance as yf

ROOT = Path(__file__).resolve().parents[1]
EQUITIES = ("NVDA", "AMD", "AVGO", "TSM", "MU", "INTC", "ASML")
TICKERS = (*EQUITIES, "SPY", "ENTG", "CPER")
PUBLISHED_DIGESTS = {
    "development": "00b9fe216a6c53f64e9341d7775bf21b7e7c6f32f412594440a14124db3648c3",
    "final": "383c7c9f1831197a8f4684c3e3aa0a87963ab3772203d95c796a2b2dc3fd511c",
    "trading_final": "8b99615561b8c3d7ca45feb20e8af5cf416d9060bf16de7ed0cf13895cd9c28f",
}
PERIODS = {
    "development": ("2010-01-01", "2023-01-01"),
    "final": ("2023-01-01", "2026-01-01"),
    "trading_final": ("2025-12-01", "2026-12-01"),
}
FINAL_OVERLAP_START = "2022-12-01"
CPER_FIRST_SESSION = "2011-11-15"
PROVIDER = "Yahoo Finance via yfinance"
PRICE_FIELDS = ("Adj Close", "Open", "High", "Low", "Close")
BAR_FIELDS = (*PRICE_FIELDS, "Dividends", "Stock Splits", "Volume")


def snapshot_path(period):
    return ROOT / "data" / "raw" / f"supply_chain_{period}.csv"


def expected_sessions(period, *, start=None):
    first, end = PERIODS[period]
    start = start or first
    sessions = xcals.get_calendar("XNYS", start=start, end=end).sessions
    return sessions[sessions < end]


def validate_bars(prices, period, start):
    if not prices.index.equals(expected_sessions(period, start=start)):
        raise ValueError(f"Unexpected exchange sessions in {period}")
    required = set(pd.MultiIndex.from_product([BAR_FIELDS, TICKERS]))
    fields = set(prices.columns)
    optional = {("Capital Gains", ticker) for ticker in TICKERS}
    if not prices.columns.is_unique or not required <= fields <= required | optional:
        raise ValueError(f"Unexpected fields or tickers in {period}")

    for ticker in TICKERS:
        panel = prices.xs(ticker, axis=1, level=1)
        if ticker == "CPER":
            before = panel.index < CPER_FIRST_SESSION
            if panel.loc[before, list(PRICE_FIELDS)].notna().any().any():
                raise ValueError("CPER prices precede its first session")
            panel = panel.loc[~before]
        values = panel[list(PRICE_FIELDS)]
        actions = panel[["Dividends", "Stock Splits", "Volume"]]
        if (
            not np.isfinite(values).all().all()
            or values.le(0).any().any()
            or not np.isfinite(actions).all().all()
            or actions.lt(0).any().any()
        ):
            raise ValueError(f"Invalid prices, actions or volume for {ticker} in {period}")
        if (
            values[["Open", "Close"]].lt(values["Low"], axis=0).any().any()
            or values[["Open", "Close"]].gt(values["High"], axis=0).any().any()
        ):
            raise ValueError(f"Inconsistent OHLC range for {ticker} in {period}")


def snapshot_counts(prices):
    return {
        "rows": len(prices),
        "first": str(prices.index[0].date()),
        "last": str(prices.index[-1].date()),
        "adjusted_close_counts": prices["Adj Close"].count().to_dict(),
    }


def read_snapshot(period):
    path = snapshot_path(period)
    metadata = json.loads(path.with_suffix(".json").read_text())
    payload = path.read_bytes()
    payload_hash = hashlib.sha256(payload).hexdigest()
    if payload_hash != metadata["sha256"]:
        raise ValueError(f"Snapshot hash mismatch for {path.name}")

    start, end = PERIODS[period]
    if period == "final" and payload_hash != PUBLISHED_DIGESTS[period]:
        start = FINAL_OVERLAP_START
    settings = metadata.get("settings", {})
    expected = dict(
        start=start,
        end=end,
        interval="1d",
        auto_adjust=False,
        actions=True,
        keepna=True,
        repair=False,
    )
    if (
        metadata.get("provider") != PROVIDER
        or metadata.get("tickers") != list(TICKERS)
        or any(settings.get(field) != value for field, value in expected.items())
    ):
        raise ValueError(f"Manifest does not identify the expected vendor capture for {path.name}")
    prices = pd.read_csv(BytesIO(payload), header=[0, 1], index_col=0, parse_dates=True)
    validate_bars(prices, period, start)
    if any(metadata.get(key) != value for key, value in snapshot_counts(prices).items()):
        raise ValueError(f"Coverage disagrees with the manifest for {path.name}")
    return prices, metadata


def verify_adjustment_seam(previous, next_, tickers):
    """Check adjustment factors on the original nonoverlapping pair."""
    actions = next_[["Dividends", "Stock Splits"]].iloc[0].loc[:, list(tickers)]
    if actions.ne(0).any():
        raise ValueError("A corporate action requires review at the 2023 seam")
    before = previous["Adj Close"].iloc[-1] / previous["Close"].iloc[-1]
    after = next_["Adj Close"].iloc[0] / next_["Close"].iloc[0]
    before, after = before.loc[list(tickers)], after.loc[list(tickers)]
    if not np.allclose(before, after, rtol=5e-5, atol=0):
        raise ValueError("Adjusted-close basis changes across the 2023 seam")


def join_basis(previous, current, period, previous_digest, digest):
    overlap = previous.index.intersection(current.index)
    if overlap.empty:
        if (
            period == "final"
            and previous_digest == PUBLISHED_DIGESTS["development"]
            and digest == PUBLISHED_DIGESTS["final"]
        ):
            verify_adjustment_seam(previous, current, TICKERS)
            return current
        raise ValueError(f"{period} must overlap the preceding snapshot")
    if len(overlap) < 10:
        raise ValueError(f"Insufficient overlap for {period}")
    for field in ("Open", "Close", "Dividends", "Stock Splits"):
        before = previous[field].loc[overlap, list(TICKERS)]
        after = current[field].loc[overlap, list(TICKERS)]
        if not np.allclose(before, after, rtol=5e-5, atol=0):
            raise ValueError(f"{field} differs over the overlap for {period}")
    ratio = previous["Adj Close"].loc[overlap] / current["Adj Close"].loc[overlap]
    scale = ratio.median()
    if not np.allclose(ratio.div(scale), 1.0, rtol=5e-5, atol=0):
        raise ValueError(f"Adjusted-close revisions change returns over the overlap for {period}")
    trimmed = current.loc[current.index > previous.index[-1]].copy()
    trimmed["Adj Close"] = trimmed["Adj Close"].mul(scale)
    return trimmed


def research_snapshots(through):
    """Yield the fixed analysis panels, stitching only after basis checks."""
    if through not in PERIODS:
        raise ValueError(f"Unknown analysis endpoint: {through}")
    previous = None
    previous_digest = None
    for period in PERIODS:
        raw, manifest = read_snapshot(period)
        digest = manifest["sha256"]
        if previous is not None:
            raw = join_basis(previous, raw, period, previous_digest, digest)
        yield period, raw, manifest
        if period == through:
            break
        previous = raw
        previous_digest = digest


def snapshot_provenance(snapshot, manifest):
    return dict(
        snapshot=snapshot,
        vintage=(
            "Published snapshot"
            if manifest["sha256"] == PUBLISHED_DIGESTS[snapshot]
            else "Refreshed snapshot"
        ),
        retrieved_utc=manifest["retrieved_utc"],
        sha256=manifest["sha256"],
    )


def snapshot_vintages(through):
    """Show the observed snapshot identities beside figures quoted in notebook prose."""
    captures = []
    for snapshot in PERIODS:
        manifest = json.loads(snapshot_path(snapshot).with_suffix(".json").read_text())
        captures.append(snapshot_provenance(snapshot, manifest))
        if snapshot == through:
            break
    return pd.DataFrame(captures)


def download(period):
    path = snapshot_path(period)
    path.parent.mkdir(parents=True, exist_ok=True)
    manifest = path.with_suffix(".json")
    if path.exists() or manifest.exists():
        raise FileExistsError(f"Move existing snapshot and manifest before refreshing {path}")

    start, end = PERIODS[period]
    if period == "final":
        start = FINAL_OVERLAP_START
    settings = dict(
        start=start,
        end=end,
        interval="1d",
        auto_adjust=False,
        actions=True,
        keepna=True,
        repair=False,
        threads=False,
        progress=False,
        timeout=20,
    )
    yf.set_tz_cache_location(str(Path(gettempdir()) / "supply-chain-yahoo"))
    prices = yf.download(list(TICKERS), **settings)
    validate_bars(prices, period, start)
    # Save the full vendor table with sufficient precision for a float round-trip.
    payload = prices.to_csv(float_format="%.17g").encode()
    metadata = dict(
        provider=PROVIDER,
        yfinance=yf.__version__,
        retrieved_utc=datetime.now(timezone.utc).isoformat(),
        settings=settings,
        tickers=list(TICKERS),
        sha256=hashlib.sha256(payload).hexdigest(),
        **snapshot_counts(prices),
    )
    with TemporaryDirectory(dir=path.parent) as folder:
        staged_csv = Path(folder) / path.name
        staged_manifest = Path(folder) / manifest.name
        staged_csv.write_bytes(payload)
        staged_manifest.write_text(json.dumps(metadata, indent=2) + "\n")
        path.hardlink_to(staged_csv)
        try:
            manifest.hardlink_to(staged_manifest)
        except OSError:
            path.unlink()
            raise
    print(json.dumps(metadata, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("period", choices=PERIODS)
    download(parser.parse_args().period)
