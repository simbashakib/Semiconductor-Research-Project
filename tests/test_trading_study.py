import unittest

import numpy as np
import pandas as pd
import statsmodels.api as sm

from src.portfolio import ExecutionBars, portfolio_metrics, simulate
from src.trading_study import (
    ASSETS,
    HOLD,
    PEERS,
    RISK_WINDOW,
    TRADED,
    make_panel,
    qualifying_strategies,
    rank_weights,
    residual_returns,
    select_schedule,
    walk_forward,
)


class TradingStudyTests(unittest.TestCase):
    def test_position_accounting_with_drift_and_liquidation(self):
        dates = pd.to_datetime(["2025-12-31", "2026-01-02", "2026-01-05", "2026-01-06"])
        prices = pd.DataFrame(
            {"Long": [100, 110, 121, 132], "Short": [100, 90, 81, 70]}, index=dates
        )
        dividends = prices * 0
        dividends.loc[dates[1]] = [12, 3]
        dividends.loc[dates[2]] = [4, 1]
        dividends.loc[dates[3]] = [1, 3]
        bars = ExecutionBars(prices, prices, dividends)
        orders = pd.DataFrame({"Long": [0.5], "Short": [-0.5]}, index=dates[1:2])
        gross = simulate(bars, orders, dates[-1], trading_bps=0, borrow_bps=0)
        # Target shares are ±0.005 from the previous close of 100. The
        # opening gap changes weights and incoming shares miss the entry dividend.
        np.testing.assert_allclose(gross["nav"], [1.0, 1.115, 1.215])
        self.assertAlmostEqual(gross["gross_exposure"].iloc[0], 1.0)
        self.assertAlmostEqual(gross["net_exposure"].iloc[0], 0.1)
        np.testing.assert_allclose(gross["dividend_cash"], [0, 0.015, -0.01])
        self.assertAlmostEqual(gross["turnover"].iloc[-1], 1.01 / 1.215)
        self.assertEqual(gross["gross_exposure"].iloc[-1], 0)
        net = simulate(bars, orders, dates[-1], trading_bps=5, borrow_bps=100)
        expected_borrow = (0.45 * 3 + 0.405) * 0.01 / 365
        expected_fees = (1.0 + 1.01) * 0.0005
        self.assertAlmostEqual(net["borrow_fee"].sum(), expected_borrow)
        self.assertAlmostEqual(net["nav"].iloc[-1], 1.215 - expected_borrow - expected_fees)
        self.assertEqual(net["daily_return"].count(), 2)
        self.assertAlmostEqual(net["daily_return"].iloc[1], net["nav"].iloc[1] - 1)
        self.assertAlmostEqual((1 + net["daily_return"]).prod(), net["nav"].iloc[-1])

    def test_rebalance_nets_existing_shares(self):
        dates = pd.date_range("2026-01-01", periods=4)
        prices = pd.DataFrame(100.0, index=dates, columns=["Long", "Short"])
        bars = ExecutionBars(prices, prices, prices * 0)
        orders = pd.DataFrame({"Long": [0.5, 0.5], "Short": [-0.5, -0.5]}, index=dates[1:3])
        path = simulate(bars, orders, dates[-1], trading_bps=5, borrow_bps=0)
        self.assertAlmostEqual(path["turnover"].iloc[1] * path["nav"].iloc[0], 0.0005)
        self.assertAlmostEqual(path["nav"].iloc[-1], 0.999)

    def test_peak_exposure_includes_position_before_open_liquidation(self):
        dates = pd.date_range("2026-01-01", periods=3)
        prices = pd.DataFrame({"Long": [100, 100, 30], "Short": [100, 100, 200]}, index=dates)
        bars = ExecutionBars(prices, prices, prices * 0)
        orders = pd.DataFrame({"Long": [0.5], "Short": [-0.5]}, index=dates[1:2])
        path = simulate(bars, orders, dates[-1], trading_bps=0, borrow_bps=0)
        metrics = portfolio_metrics(path, prices.Long.pct_change())
        self.assertAlmostEqual(path.nav.iat[-1], 0.15)
        self.assertEqual(path.gross_exposure.iat[-1], 0)
        self.assertAlmostEqual(metrics["peak_gross"], 1.15 / 0.15)
        self.assertAlmostEqual(metrics["peak_abs_net"], 0.85 / 0.15)

    def test_out_of_order_reference_closes_are_rejected(self):
        dates = pd.date_range("2026-01-01", periods=3)
        prices = pd.DataFrame({"Long": [100, 200, 300]}, index=dates)
        with self.assertRaisesRegex(ValueError, "align"):
            ExecutionBars(prices, prices.iloc[[0, 2, 1]], prices * 0)

    def test_trade_schedule_rejects_inconsistent_stock_dates_and_missing_origin(self):
        dates = pd.bdate_range("2026-01-05", periods=HOLD + 4)
        index = pd.MultiIndex.from_product([dates[:3], TRADED], names=["origin", "ticker"])
        scores = pd.DataFrame(
            {
                "entry": dates[1:4].repeat(len(TRADED)),
                "exit": dates[HOLD + 1 : HOLD + 4].repeat(len(TRADED)),
                "train_last_exit": index.get_level_values("origin"),
            },
            index=index,
        )
        _, schedule = select_schedule(scores, "2026 replay", sessions=dates)
        self.assertEqual(schedule["entry"].tolist(), [dates[1]])

        inconsistent = scores.copy()
        inconsistent.loc[(dates[0], "TSM"), "entry"] = dates[2]
        with self.assertRaisesRegex(ValueError, "share one"):
            select_schedule(inconsistent, "2026 replay", sessions=dates)
        with self.assertRaisesRegex(ValueError, "consecutive"):
            select_schedule(scores.drop(dates[1], level="origin"), "2026 replay", sessions=dates)
        with self.assertRaisesRegex(ValueError, "known"):
            select_schedule(scores.assign(train_last_exit=dates[-1]), "2026 replay", sessions=dates)

    def test_equal_scores_split_crossed_rank_slots(self):
        start = pd.Timestamp("2026-01-05")
        entry = pd.Timestamp("2026-01-06")
        index = pd.MultiIndex.from_product([[start], TRADED], names=["origin", "ticker"])
        scores = pd.DataFrame({"entry": entry, "signal": [-3, 0, 0, 2, 3]}, index=index)
        target = rank_weights(scores, "signal")
        np.testing.assert_array_equal(target.loc[entry], [-0.25, -0.125, -0.125, 0.25, 0.25])
        pd.testing.assert_frame_equal(target, rank_weights(scores.iloc[::-1], "signal"))
        self.assertEqual(rank_weights(scores.assign(signal=0), "signal").abs().sum().sum(), 0)

    def test_trading_gate_requires_two_distinct_periods(self):
        base = dict(strategy="Linked ridge", annual_return=0.05, paired_low=0.01)
        first = dict(base, period="Historical replay")
        self.assertEqual(qualifying_strategies(pd.DataFrame([first])), [])
        with self.assertRaises(ValueError):
            qualifying_strategies(pd.DataFrame([first, first]))
        self.assertEqual(
            qualifying_strategies(pd.DataFrame([first, dict(base, period="2026 replay")])),
            ["Linked ridge"],
        )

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

        dividends = open_ * 0
        dividends.loc[dates[[origin + 1, origin + 2, origin + HOLD + 1]], "TSM"] = [9, 1, 3]
        original = walk_forward(
            make_panel(close, ExecutionBars(open_, close, dividends)), window=35
        )
        altered = open_.copy()
        altered.loc[dates[origin + 1], "TSM"] *= 1.15
        revised = walk_forward(
            make_panel(close, ExecutionBars(altered, close, dividends)), window=35
        )
        fixed = ["Linked ridge", "Own ridge", "Linked OLS"]
        pd.testing.assert_frame_equal(
            original.loc[dates[origin], fixed], revised.loc[dates[origin], fixed]
        )
        row = original.loc[(dates[origin], "TSM")]
        forward = (
            open_[list(TRADED)].iloc[origin + HOLD + 1]
            + dividends[list(TRADED)].iloc[origin + 2 : origin + HOLD + 2].sum()
        ) / open_[list(TRADED)].iloc[origin + 1] - 1
        self.assertAlmostEqual(row.actual, forward["TSM"] - forward.mean())
        self.assertEqual(row.entry, dates[origin + 1])
        self.assertEqual(row.exit, dates[origin + HOLD + 1])
        self.assertLessEqual(row.train_last_exit, dates[origin])


if __name__ == "__main__":
    unittest.main()
