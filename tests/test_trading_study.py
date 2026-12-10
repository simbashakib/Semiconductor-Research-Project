import unittest

import numpy as np
import pandas as pd
import statsmodels.api as sm

from src.trading_study import (
    ASSETS,
    HOLD,
    PEERS,
    RISK_WINDOW,
    TRADED,
    make_panel,
    residual_returns,
    simulate,
    walk_forward,
)


class TradingStudyTests(unittest.TestCase):
    def test_position_accounting_with_drift_and_liquidation(self):
        dates = pd.to_datetime(["2026-01-02", "2026-01-05", "2026-01-06"])
        prices = pd.DataFrame({"Long": [100, 110, 121], "Short": [100, 90, 81]}, index=dates)
        orders = pd.DataFrame({"Long": [0.5], "Short": [-0.5]}, index=dates[:1])
        gross = simulate(prices, orders, dates[-1], trading_bps=0, borrow_bps=0)
        np.testing.assert_allclose(gross["nav"], [1, 1.1, 1.2])
        self.assertAlmostEqual(gross["turnover"].iloc[-1], (0.605 + 0.405) / 1.2)
        self.assertEqual(gross["gross_exposure"].iloc[-1], 0)
        net = simulate(prices, orders, dates[-1], trading_bps=5, borrow_bps=100)
        invested = 1 / (1 + 0.0005)
        expected_borrow = (0.5 * invested * 3 + 0.45 * invested) * 0.01 / 365
        expected_exit_fee = 1.01 * invested * 0.0005
        self.assertAlmostEqual(net["borrow_fee"].sum(), expected_borrow)
        self.assertAlmostEqual(
            net["nav"].iloc[-1], 1.2 * invested - expected_borrow - expected_exit_fee
        )
        self.assertAlmostEqual((1 + net["daily_return"]).prod(), net["nav"].iloc[-1])

    def test_rebalance_nets_existing_holdings(self):
        dates = pd.date_range("2026-01-01", periods=3)
        prices = pd.DataFrame(100.0, index=dates, columns=["Long", "Short"])
        orders = pd.DataFrame({"Long": [0.5, 0.5], "Short": [-0.5, -0.5]}, index=dates[:2])
        path = simulate(prices, orders, dates[-1], trading_bps=5, borrow_bps=0)
        self.assertAlmostEqual(path["turnover"].iloc[1], 0)
        self.assertAlmostEqual(path["nav"].iloc[-1], (1 - 0.0005) / (1 + 0.0005))

    def test_market_residual_and_forecast_use_only_available_data(self):
        rng = np.random.default_rng(671)
        dates = pd.bdate_range("2014-01-01", "2016-02-01")
        returns = pd.DataFrame(
            rng.normal(0, 0.014, (len(dates), len(ASSETS))), index=dates, columns=ASSETS
        )
        close = 100 * (1 + returns).cumprod()
        open_ = close * rng.uniform(0.99, 1.01, close.shape)
        origin = dates.get_indexer([pd.Timestamp("2016-01-04")])[0]
        history = returns.iloc[origin - RISK_WINDOW : origin]
        factors = returns[["SPY"]].assign(peer=returns[list(PEERS)].mean(axis=1))
        fitted = sm.OLS(history["TSM"], sm.add_constant(factors.loc[history.index])).fit()
        expected = (
            returns["TSM"].iloc[origin]
            - fitted.predict(sm.add_constant(factors.iloc[[origin]], has_constant="add")).iloc[0]
        )
        self.assertAlmostEqual(residual_returns(returns)["TSM"].iloc[origin], expected)

        original = walk_forward(make_panel(close, open_), window=35)
        altered = open_.copy()
        altered.loc[dates[origin + 1], "TSM"] *= 1.15
        revised = walk_forward(make_panel(close, altered), window=35)
        fixed = ["Linked ridge", "Own ridge", "Linked OLS"]
        pd.testing.assert_frame_equal(
            original.loc[dates[origin], fixed], revised.loc[dates[origin], fixed]
        )
        row = original.loc[(dates[origin], "TSM")]
        forward = (
            open_[list(TRADED)].iloc[origin + HOLD + 1] / open_[list(TRADED)].iloc[origin + 1] - 1
        )
        self.assertAlmostEqual(row.actual, forward["TSM"] - forward.mean())
        self.assertEqual(row.entry, dates[origin + 1])
        self.assertEqual(row.exit, dates[origin + HOLD + 1])
        self.assertLessEqual(row.train_last_exit, dates[origin])


if __name__ == "__main__":
    unittest.main()
