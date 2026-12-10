import hashlib
import json
import tempfile
import unittest
from collections import Counter
from pathlib import Path
from unittest.mock import patch

import pandas as pd

from src.acquire_prices import expected_sessions, read_snapshot
from src.forecast_study import LINKS
from src.network_check import matching_trees


class SnapshotTests(unittest.TestCase):
    def test_valid_hash_cannot_substitute_for_complete_session_coverage(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "test.csv"
            sessions = expected_sessions("trading_final")
            columns = pd.MultiIndex.from_tuples([("Adj Close", "SPY")])
            prices = pd.DataFrame(100.0, index=sessions, columns=columns)

            def write(frame):
                frame.to_csv(path)
                path.with_suffix(".json").write_text(
                    json.dumps(
                        {
                            "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                            "rows": len(frame),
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
