import hashlib
import json
import tempfile
import unittest
from collections import Counter
from pathlib import Path
from unittest.mock import patch

import pandas as pd

from src.acquire_prices import (
    BAR_FIELDS,
    FINAL_OVERLAP_START,
    PROVIDER,
    TICKERS,
    download,
    expected_sessions,
    join_basis,
    read_snapshot,
    snapshot_counts,
    verify_adjustment_seam,
)
from src.forecast_study import LINKS
from src.network_check import matching_trees


def vendor_bars(sessions):
    columns = pd.MultiIndex.from_product([BAR_FIELDS, TICKERS])
    bars = pd.DataFrame(100.0, index=sessions, columns=columns)
    bars[["Dividends", "Stock Splits"]] = 0.0
    return bars


class SnapshotTests(unittest.TestCase):
    def test_valid_hash_cannot_substitute_for_complete_session_coverage(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "test.csv"
            sessions = expected_sessions("trading_final")
            prices = vendor_bars(sessions)

            def write(frame):
                frame.to_csv(path)
                path.with_suffix(".json").write_text(
                    json.dumps(
                        {
                            "provider": PROVIDER,
                            "tickers": list(TICKERS),
                            "settings": {
                                "start": "2025-12-01",
                                "end": "2026-12-01",
                                "interval": "1d",
                                "auto_adjust": False,
                                "actions": True,
                                "keepna": True,
                                "repair": False,
                            },
                            "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                            **snapshot_counts(frame),
                        }
                    )
                )

            with patch("src.acquire_prices.snapshot_path", return_value=path):
                write(prices)
                frame, _ = read_snapshot("trading_final")
                self.assertEqual(len(frame), len(sessions))
                path.write_bytes(path.read_bytes() + b"\n")
                with self.assertRaisesRegex(ValueError, "hash mismatch"):
                    read_snapshot("trading_final")
                write(prices.drop(sessions[40]))
                with self.assertRaisesRegex(ValueError, "exchange sessions"):
                    read_snapshot("trading_final")
                bad_volume = prices.copy()
                bad_volume.loc[sessions[40], ("Volume", "NVDA")] = float("nan")
                write(bad_volume)
                with self.assertRaisesRegex(ValueError, "Invalid .* NVDA"):
                    read_snapshot("trading_final")

                write(prices)
                manifest_path = path.with_suffix(".json")
                manifest = json.loads(manifest_path.read_text())
                manifest["adjusted_close_counts"]["NVDA"] -= 1
                manifest_path.write_text(json.dumps(manifest))
                with self.assertRaisesRegex(ValueError, "Coverage disagrees"):
                    read_snapshot("trading_final")

    def test_snapshot_download_can_retry_after_manifest_publication_fails(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "test.csv"
            period = "final"
            prices = vendor_bars(expected_sessions(period, start=FINAL_OVERLAP_START))
            link = Path.hardlink_to

            def fail_manifest(destination, target):
                if destination.suffix == ".json":
                    raise PermissionError("manifest write blocked")
                return link(destination, target)

            with (
                patch("src.acquire_prices.snapshot_path", return_value=path),
                patch("src.acquire_prices.yf.download", return_value=prices) as provider,
                patch("src.acquire_prices.yf.set_tz_cache_location"),
                patch("builtins.print"),
            ):
                with patch.object(Path, "hardlink_to", fail_manifest):
                    with self.assertRaisesRegex(PermissionError, "manifest"):
                        download(period)
                self.assertEqual(list(path.parent.iterdir()), [])
                download(period)
                self.assertEqual(provider.call_args.kwargs["start"], FINAL_OVERLAP_START)
                observed, _ = read_snapshot(period)
                self.assertTrue(observed.index.equals(prices.index))
                pd.testing.assert_frame_equal(
                    observed.reset_index(drop=True),
                    prices.reset_index(drop=True),
                    check_dtype=False,
                )

    def test_snapshot_seam_rejects_adjustment_breaks(self):
        columns = pd.MultiIndex.from_product(
            [["Adj Close", "Close", "Dividends", "Stock Splits"], ["SPY"]]
        )
        before = pd.DataFrame([[99.0, 100.0, 0.0, 0.0]], columns=columns)
        after = pd.DataFrame([[198.0, 200.0, 0.0, 0.0]], columns=columns)
        verify_adjustment_seam(before, after, ("SPY",))
        after.loc[0, ("Adj Close", "SPY")] = 199.0
        with self.assertRaisesRegex(ValueError, "basis"):
            verify_adjustment_seam(before, after, ("SPY",))

    def test_fresh_snapshot_aligns_adjusted_levels_and_rejects_raw_restatements(self):
        sessions = pd.bdate_range("2022-12-14", periods=20)
        before = vendor_bars(sessions[:13])
        after = vendor_bars(sessions[1:])
        after["Adj Close"] = 90.0
        restored = join_basis(before, after, "final", "prior", "fresh")
        pd.testing.assert_frame_equal(restored, vendor_bars(sessions[13:]))
        after.loc[:, ("Close", "TSM")] = 10.0
        after.loc[:, ("Adj Close", "TSM")] = 9.0
        with self.assertRaisesRegex(ValueError, "Close differs"):
            join_basis(before, after, "final", "prior", "fresh")
        with self.assertRaisesRegex(ValueError, "must overlap"):
            join_basis(before, after.iloc[12:], "final", "prior", "fresh")


class NetworkTests(unittest.TestCase):
    def test_labelings_keep_topology_and_include_documented_network_once(self):
        graphs = list(matching_trees())
        documented = frozenset(frozenset(edge) for edge in LINKS)
        observed = Counter(ticker for edge in LINKS for ticker in edge)
        self.assertEqual(len(set(graphs)), 60)
        self.assertEqual(sum(frozenset(map(frozenset, graph)) == documented for graph in graphs), 1)
        self.assertEqual(
            sum(
                Counter(ticker for edge in graph for ticker in edge) == observed for graph in graphs
            ),
            3,
        )
        for graph in graphs:
            degrees = Counter(ticker for edge in graph for ticker in edge)
            self.assertEqual(sorted(degrees.values()), [1, 1, 1, 2, 3])


if __name__ == "__main__":
    unittest.main()
