import unittest

import numpy as np
import pandas as pd
import statsmodels.api as sm

from src.forecast_study import (
    EQUITIES,
    HORIZONS,
    feature_table,
    forecast_pair,
    score,
    trading_candidates,
)


class ForecastTimingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        rng = np.random.default_rng(581)
        dates = pd.bdate_range("2012-01-01", "2017-03-31")
        columns = [*EQUITIES, "SPY", "ENTG", "CPER"]
        cls.returns = pd.DataFrame(
            rng.normal(0, 0.01, (len(dates), len(columns))), index=dates, columns=columns
        )

    def test_features_are_trailing_and_partial_correlation_matches_residuals(self):
        decision = pd.Timestamp("2016-05-10")
        returns = self.returns
        features, _ = feature_table(returns, "ENTG", "TSM")
        prefix, _ = feature_table(returns.loc[:decision], "ENTG", "TSM")
        pd.testing.assert_series_equal(features.loc[decision], prefix.loc[decision])
        trailing = returns.loc[:decision].tail(60)
        X = sm.add_constant(trailing["SPY"])
        residual_target = sm.OLS(trailing["TSM"], X).fit().resid
        residual_source = sm.OLS(trailing["ENTG"], X).fit().resid
        self.assertAlmostEqual(
            features.loc[decision, "partial_corr"], residual_target.corr(residual_source), places=12
        )
        self.assertAlmostEqual(
            features.loc[decision, "linked_20"], (1 + trailing["ENTG"].tail(20)).prod() - 1
        )

    def test_targets_and_training_completion_at_all_horizons(self):
        for horizon in HORIZONS:
            with self.subTest(horizon=horizon):
                prices = self.returns
                forecasts = forecast_pair(prices, "ENTG", "TSM", horizon, "development", 504)
                row = forecasts.iloc[0]
                decision = prices.index.get_loc(row.origin)
                expected_actual = (
                    1 + prices["TSM"].iloc[decision + 1 : decision + 1 + horizon]
                ).prod() - 1
                self.assertEqual(row.target_date, prices.index[decision + horizon])
                self.assertAlmostEqual(row.actual, expected_actual)
                self.assertTrue(forecasts["train_last_target"].le(forecasts["origin"]).all())
                altered = prices.copy()
                altered.iloc[decision + 1 :] += 0.025
                altered_row = forecast_pair(
                    altered, "ENTG", "TSM", horizon, "development", 504
                ).iloc[0]
                np.testing.assert_array_equal(
                    row[["mean", "baseline", "signal", "relationship"]].to_numpy(dtype=float),
                    altered_row[["mean", "baseline", "signal", "relationship"]].to_numpy(
                        dtype=float
                    ),
                )
                self.assertNotAlmostEqual(row.actual, altered_row.actual)

    def test_forecast_gate_requires_unique_evidence_at_each_window_and_period(self):
        base = dict(
            source="ENTG",
            target="TSM",
            horizon=1,
            model="signal",
            reference="baseline",
            gain_pct=1,
            gain_vs_mean_pct=1,
            p_holm=0.01,
        )
        first = dict(base, period="development", window=504)
        self.assertTrue(trading_candidates(pd.DataFrame([first])).empty)
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            trading_candidates(pd.DataFrame([first] * 4))
        rows = [
            dict(base, period=period, window=window)
            for period in ("development", "final")
            for window in (504, 252)
        ]
        self.assertEqual(len(trading_candidates(pd.DataFrame(rows))), 1)

    def test_score_rejects_calendar_gaps_and_wrong_horizons(self):
        returns = self.returns
        predictions = forecast_pair(returns, "ENTG", "TSM", 5, "development", 504)
        self.assertEqual(len(score(predictions, returns.index)), 3)
        with self.assertRaisesRegex(ValueError, "consecutive and unique"):
            score(predictions.drop(index=5), returns.index)
        with self.assertRaisesRegex(ValueError, "scored horizon"):
            score(predictions.assign(target_date=predictions["origin"]), returns.index)


if __name__ == "__main__":
    unittest.main()
