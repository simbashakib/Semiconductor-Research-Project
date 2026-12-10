"""Walk-forward supply-chain rankings and a next-open equity backtest."""

import numpy as np
import pandas as pd

from .acquire_prices import research_snapshots, snapshot_provenance
from .forecast_study import HORIZONS, LINKS
from .portfolio import BORROW_BPS, TRADING_BPS, ExecutionBars, portfolio_metrics, simulate

TRADED = tuple(sorted({stock for pair in LINKS for stock in pair}))
PEERS = ("AMD", "AVGO", "INTC")
ASSETS = (*TRADED, *PEERS, "SPY")
HOLD = 5
RISK_WINDOW = 126
TRAIN_WINDOW = 756
PENALTY = 0.1
PERIOD_BOUNDS = {
    "Development": ("2016-01-01", "2023-01-01"),
    "Historical replay": ("2023-01-01", "2026-01-01"),
    "2026 replay": ("2026-01-01", "2026-12-01"),
}
PAIR_BASELINES = {
    "Linked ridge": "Own ridge",
    "Linked residual momentum": "Own residual momentum",
}


def load_bars(include_2026=True):
    """Read local snapshots, verify their hashes and reconcile the series seams."""
    adjusted_closes = []
    execution = {field: [] for field in ("Open", "Close", "Dividends")}
    audit = []
    through = "trading_final" if include_2026 else "final"
    for part, raw, manifest in research_snapshots(through):
        bars = {field: raw[field][list(ASSETS)] for field in (*execution, "Adj Close")}
        if raw["Volume"][list(TRADED)].le(0).any().any():
            raise ValueError(f"A traded stock has a zero-volume session in {part}")
        if "Capital Gains" in raw:
            capital_gains = raw["Capital Gains"]
            capital_gains = capital_gains.loc[:, capital_gains.columns.isin(ASSETS)]
            if capital_gains.ne(0).any().any():
                raise ValueError(f"Unsupported capital-gains distribution in {part}")
        adjusted_close = bars["Adj Close"]
        adjusted_closes.append(adjusted_close)
        for field in execution:
            execution[field].append(bars[field].loc[adjusted_close.index])
        audit.append(
            dict(
                **snapshot_provenance(part, manifest),
                rows=manifest["rows"],
                used=len(adjusted_close),
                first=adjusted_close.index[0].date(),
                last=adjusted_close.index[-1].date(),
            )
        )
    fills = ExecutionBars(*(pd.concat(execution[field]) for field in execution))
    adjusted_close = pd.concat(adjusted_closes)
    # The dividend implied by the adjusted-close factor must match cash per
    # share in the restated OHLC units, including at snapshot boundaries.
    factor = adjusted_close / fills.close
    implied_yield = 1 - factor.shift(1).div(factor)
    cash_yield = fills.dividends.div(fills.close.shift(1))
    if not np.allclose(implied_yield.iloc[1:], cash_yield.iloc[1:], atol=5e-5):
        raise ValueError("The adjusted-close series disagrees with execution cash dividends")
    return adjusted_close, fills, pd.DataFrame(audit)


def residual_returns(returns):
    """Strip out contemporaneous market/sector moves using previously fitted betas."""
    market = returns["SPY"]
    sector = returns[list(PEERS)].mean(axis=1, skipna=False)
    market_mean = market.rolling(RISK_WINDOW).mean().shift(1)
    sector_mean = sector.rolling(RISK_WINDOW).mean().shift(1)
    market_var = market.rolling(RISK_WINDOW).var().shift(1)
    sector_var = sector.rolling(RISK_WINDOW).var().shift(1)
    factor_cov = market.rolling(RISK_WINDOW).cov(sector).shift(1)
    denominator = market_var * sector_var - factor_cov.pow(2)
    denominator = denominator.where(denominator.gt(0))
    residuals = {}
    for ticker in TRADED:
        stock = returns[ticker]
        market_cov = stock.rolling(RISK_WINDOW).cov(market).shift(1)
        sector_cov = stock.rolling(RISK_WINDOW).cov(sector).shift(1)
        market_beta = (sector_var * market_cov - factor_cov * sector_cov) / denominator
        sector_beta = (market_var * sector_cov - factor_cov * market_cov) / denominator
        average = stock.rolling(RISK_WINDOW).mean().shift(1)
        fitted = (
            average + market_beta * (market - market_mean) + sector_beta * (sector - sector_mean)
        )
        residuals[ticker] = stock - fitted
    return pd.DataFrame(residuals)


def make_panel(adjusted_close, bars):
    if not adjusted_close.index.equals(bars.open.index):
        raise ValueError("The signal and execution session calendars must match")
    if not np.isfinite(adjusted_close).all().all() or adjusted_close.le(0).any().any():
        raise ValueError("Signal close prices must be positive and finite")
    raw_returns = adjusted_close.pct_change(fill_method=None)
    residuals = residual_returns(raw_returns)
    feature_columns = []
    for horizon in HORIZONS:
        feature_columns.append(
            (
                adjusted_close[list(TRADED)].pct_change(periods=horizon, fill_method=None),
                f"raw_{horizon}",
            )
        )
        feature_columns.append((residuals.rolling(horizon).sum(), f"own_{horizon}"))
    n_own = len(feature_columns)
    linked = neighbor_returns(residuals, LINKS)
    for horizon in HORIZONS:
        feature_columns.append((linked.rolling(horizon).sum(), f"linked_{horizon}"))
    correlation = residuals.rolling(60).corr(linked, pairwise=False)
    feature_columns.extend(
        [(correlation, "link_corr"), (correlation * linked.rolling(5).sum(), "link_x_corr")]
    )
    features = np.stack([frame[list(TRADED)].to_numpy() for frame, _ in feature_columns], axis=2)
    names = [name for _, name in feature_columns]
    opens = bars.open[list(TRADED)]
    dividends = bars.dividends[list(TRADED)].rolling(HOLD).sum()
    exit_value = (opens + dividends).shift(-(HOLD + 1))
    forwards = exit_value.div(opens.shift(-1)) - 1
    target = forwards.sub(forwards.mean(axis=1, skipna=False), axis=0)
    return features, names, n_own, target


def neighbor_returns(residuals, links):
    return pd.DataFrame(
        {
            ticker: residuals[[b if a == ticker else a for a, b in links if ticker in (a, b)]].mean(
                axis=1, skipna=False
            )
            for ticker in TRADED
        }
    )


def regression_predict(train_x, train_y, test_x, penalty):
    average = train_x.mean(axis=0)
    spread = train_x.std(axis=0)
    spread = np.where(spread > 0, spread, 1.0)
    train_z = np.clip((train_x - average) / spread, -4, 4)
    test_z = np.clip((test_x - average) / spread, -4, 4)
    # Center again after clipping so the intercept is never penalized.
    clipped_mean = train_z.mean(axis=0)
    centered = train_z - clipped_mean
    y_mean = train_y.mean()
    if penalty == 0:
        coefficients = np.linalg.lstsq(centered, train_y - y_mean, rcond=None)[0]
    else:
        gram = centered.T @ centered / len(train_y)
        cross = centered.T @ (train_y - y_mean) / len(train_y)
        coefficients = np.linalg.solve(gram + penalty * np.eye(gram.shape[0]), cross)
    return y_mean + (test_z - clipped_mean) @ coefficients


def walk_forward(panel, window=TRAIN_WINDOW, penalty=PENALTY, include_ols=True):
    features, names, n_own, target = panel
    dates = target.index
    values = target.to_numpy()
    if not np.isfinite(values[: -(HOLD + 1)]).all():
        raise ValueError("A scheduled holding period has a missing return")
    # Truncate only the tail whose scheduled exit is beyond the replay cutoff.
    eligible_origins = np.flatnonzero(np.isfinite(features[: -(HOLD + 1)]).all(axis=(1, 2)))
    output = []
    for origin in eligible_origins:
        if dates[origin].year < 2016:
            continue
        # A row with origin j has its target known at open j+6.
        stop = eligible_origins.searchsorted(origin - (HOLD + 1), side="right")
        if stop < window:
            continue
        fit_rows = eligible_origins[stop - window : stop]
        train_x = features[fit_rows].reshape(-1, features.shape[2])
        train_y = values[fit_rows].reshape(-1)
        test_x = features[origin]
        result = {
            "actual": values[origin],
            "Linked ridge": regression_predict(train_x, train_y, test_x, penalty),
            "Own ridge": regression_predict(
                train_x[:, :n_own], train_y, test_x[:, :n_own], penalty
            ),
            "Linked residual momentum": test_x[:, names.index("linked_5")],
            "Own residual momentum": test_x[:, names.index("own_5")],
        }
        if include_ols:
            result["Linked OLS"] = regression_predict(train_x, train_y, test_x, 0)
        output.append(
            pd.DataFrame(result, index=pd.Index(TRADED, name="ticker")).assign(
                origin=dates[origin],
                entry=dates[origin + 1],
                exit=dates[origin + HOLD + 1],
                train_last_exit=dates[fit_rows[-1] + HOLD + 1],
            )
        )
    if not output:
        raise ValueError("No eligible forecast origins")
    return pd.concat(output).reset_index().set_index(["origin", "ticker"]).sort_index()


def select_schedule(scores, period, offset=0, *, sessions=None):
    if not isinstance(offset, (int, np.integer)) or not 0 <= offset < HOLD:
        raise ValueError(f"Rebalance offset must be an integer from 0 to {HOLD - 1}")
    tickers = scores.index.get_level_values("ticker")
    if (
        not scores.index.is_unique
        or not tickers.isin(TRADED).all()
        or not scores.groupby(level="origin").size().eq(len(TRADED)).all()
    ):
        raise ValueError("Each origin must contain one score for each traded stock")
    if (
        "train_last_exit" in scores
        and not scores["train_last_exit"].le(scores.index.get_level_values("origin")).all()
    ):
        raise ValueError("Training exits must be known when scores are formed")
    dates = (
        scores[["entry", "exit"]]
        .reset_index()
        .drop(columns="ticker")
        .drop_duplicates()
        .set_index("origin")
        .sort_index()
    )
    if (
        not dates.index.is_unique
        or not dates["entry"].is_unique
        or not dates["exit"].is_unique
        or not (dates["entry"].gt(dates.index) & dates["exit"].gt(dates["entry"])).all()
    ):
        raise ValueError("Stock scores must share one chronological entry and exit per origin")
    if sessions is not None:
        if not sessions.is_unique or not sessions.is_monotonic_increasing:
            raise ValueError("Execution sessions must be sorted and unique")
        origin, entry, exit_ = (
            sessions.get_indexer(series) for series in (dates.index, dates["entry"], dates["exit"])
        )
        if np.any(origin < 0) or np.any(entry - origin != 1) or np.any(exit_ - entry != HOLD):
            raise ValueError(
                "Scores must enter next session and exit after the fixed holding period"
            )
        if np.any(np.diff(origin) != 1):
            raise ValueError(
                "Scores must cover consecutive sessions before selecting rebalance dates"
            )

    start, end = PERIOD_BOUNDS[period]
    dates = dates.loc[(dates.index >= start) & dates["exit"].lt(end)].iloc[offset::HOLD]
    if dates.empty:
        raise ValueError(f"No eligible trades for {period} at offset {offset}")
    if not np.array_equal(dates["entry"].iloc[1:], dates["exit"].iloc[:-1]):
        raise ValueError("Strategy schedule must have adjacent nonoverlapping holding periods")
    selected = scores.loc[scores.index.get_level_values("origin").isin(dates.index)].sort_index()
    return selected, dates


def rank_weights(schedule, score_name):
    orders = {}
    for _, group in schedule.groupby(level="origin"):
        entries = group["entry"].unique()
        if len(entries) != 1 or pd.isna(entries[0]) or entries[0] in orders:
            raise ValueError("Stock scores must share a unique entry date per origin")
        scores = group[score_name].droplevel("origin")
        if set(scores.index) != set(TRADED) or not scores.index.is_unique:
            raise ValueError("Each origin must contain one score for each traded stock")
        if not np.isfinite(scores).all():
            raise ValueError("Scores must be finite")
        target = pd.Series(0.0, index=scores.index)
        for direction in (-1, 1):
            signed = direction * scores
            cutoff = signed.nlargest(2).iloc[-1]
            inside = signed.gt(cutoff)
            tied = signed.eq(cutoff)
            slots = inside + tied * (2 - inside.sum()) / tied.sum()
            target += 0.25 * direction * slots
        orders[entries[0]] = target
    return pd.DataFrame.from_dict(orders, orient="index").reindex(columns=list(TRADED))


def backtest(scores, bars, period, offset=0, trading_bps=TRADING_BPS, borrow_bps=BORROW_BPS):
    schedule, dates = select_schedule(scores, period, offset, sessions=bars.open.index)
    terminal = dates["exit"].iloc[-1]
    paths = {
        name: simulate(bars, rank_weights(schedule, name), terminal, trading_bps, borrow_bps)
        for name in (*PAIR_BASELINES, *PAIR_BASELINES.values())
    }
    start = dates["entry"].iloc[0]
    buy_hold = pd.DataFrame(
        [np.repeat(1 / len(TRADED), len(TRADED))], index=[start], columns=list(TRADED)
    )
    paths["Buy and hold"] = simulate(bars, buy_hold, terminal, trading_bps, 0)
    paths["Cash"] = simulate(bars, buy_hold * 0, terminal, 0, 0)
    return paths, schedule


def forecast_metrics(schedule):
    actual = schedule["actual"]
    zero_mse = actual.pow(2).mean()
    own_mse = (actual - schedule["Own ridge"]).pow(2).mean()
    ranked_actual = actual.groupby(level="origin").rank()
    rows = []
    for model in ("Own ridge", "Linked ridge", "Linked OLS"):
        if model not in schedule:
            continue
        estimate = schedule[model]
        mse = (actual - estimate).pow(2).mean()
        ranked = estimate.groupby(level="origin").rank()
        ranks = pd.DataFrame({"prediction": ranked, "actual": ranked_actual})
        rank_ic = ranks.groupby(level="origin").apply(
            lambda group: group["prediction"].corr(group["actual"])
        )
        rows.append(
            dict(
                model=model,
                origins=len(rank_ic),
                observations=len(actual),
                mse=mse,
                gain_vs_zero=1 - mse / zero_mse,
                gain_vs_own=1 - mse / own_mse,
                rank_ic=rank_ic.mean(),
            )
        )
    return pd.DataFrame(rows)


def block_intervals(paths, draws=4000, block_size=20):
    """Resample aligned daily returns with common circular time blocks."""
    daily = pd.DataFrame({name: path.daily_return.iloc[1:] for name, path in paths.items()})
    if daily.isna().any().any():
        raise ValueError("All strategy paths must share identical execution dates")
    count = len(daily)
    rng = np.random.default_rng(20261210)
    starts = rng.integers(0, count, (draws, int(np.ceil(count / block_size))))
    blocks = (starts[:, :, None] + np.arange(block_size)) % count
    sampled = blocks.reshape(draws, -1)[:, :count]
    estimates = np.column_stack(
        [daily[name].to_numpy()[sampled].mean(axis=1) * 252 for name in daily]
    )
    rows = []
    for i, name in enumerate(daily):
        sample = estimates[:, i]
        low, high = np.quantile(sample, [0.025, 0.975])
        result = dict(
            strategy=name,
            annual_arithmetic_return=daily[name].mean() * 252,
            return_low=low,
            return_high=high,
        )
        if name in PAIR_BASELINES:
            baseline = PAIR_BASELINES[name]
            difference = sample - estimates[:, daily.columns.get_loc(baseline)]
            low, high = np.quantile(difference, [0.0125, 0.9875])
            result.update(
                paired_baseline=baseline,
                annual_paired_difference=(daily[name] - daily[baseline]).mean() * 252,
                paired_low=low,
                paired_high=high,
            )
        rows.append(result)
    return pd.DataFrame(rows)


def evaluate_trades(scores, bars, periods=tuple(PERIOD_BOUNDS)):
    main, forecasts, sensitivity, ledgers = [], [], [], []
    scenarios = [
        ("Base", 0, TRADING_BPS, BORROW_BPS),
        ("Gross", 0, 0, 0),
        ("Borrow stress", 0, TRADING_BPS, 300),
    ]
    scenarios += [("Trading cost", 0, bps, BORROW_BPS) for bps in (0, 2, 10, 20)]
    scenarios += [("Schedule offset", offset, TRADING_BPS, BORROW_BPS) for offset in range(1, HOLD)]
    market = bars.open_return("SPY")
    for period in periods:
        for label, offset, trading_bps, borrow_bps in scenarios:
            paths, schedule = backtest(scores, bars, period, offset, trading_bps, borrow_bps)
            all_metrics = pd.DataFrame(
                [
                    dict(strategy=name, **portfolio_metrics(ledger, market))
                    for name, ledger in paths.items()
                ]
            )
            tagged = all_metrics.assign(
                period=period,
                scenario=label,
                offset=offset,
                trading_bps=trading_bps,
                borrow_bps=borrow_bps,
            )
            sensitivity.append(tagged)
            if label == "Base":
                main.append(
                    tagged.merge(block_intervals(paths), on="strategy", validate="one_to_one")
                )
                forecasts.append(forecast_metrics(schedule).assign(period=period))
                for name, ledger in paths.items():
                    ledgers.append(ledger.reset_index().assign(strategy=name, period=period))
    return tuple(
        pd.concat(tables, ignore_index=True) for tables in (main, forecasts, sensitivity, ledgers)
    )


def model_sensitivity(panel, bars):
    rows = []
    market = bars.open_return("SPY")
    for window, penalty in ((504, 0.1), (756, 0.01), (756, 1.0)):
        alternative = walk_forward(panel, window, penalty, include_ols=False)
        for period in PERIOD_BOUNDS:
            schedule, dates = select_schedule(alternative, period, sessions=bars.open.index)
            forecasts = forecast_metrics(schedule).set_index("model")
            for name in ("Linked ridge", "Own ridge"):
                ledger = simulate(bars, rank_weights(schedule, name), dates["exit"].iloc[-1])
                rows.append(
                    dict(
                        period=period,
                        window=window,
                        penalty=penalty,
                        strategy=name,
                        gain_vs_zero=forecasts.loc[name, "gain_vs_zero"],
                        gain_vs_own=forecasts.loc[name, "gain_vs_own"],
                        **portfolio_metrics(ledger, market),
                    )
                )
    return pd.DataFrame(rows)


def qualifying_strategies(main):
    core = main.loc[
        main["period"].isin(["Historical replay", "2026 replay"])
        & main["strategy"].isin(PAIR_BASELINES)
    ].copy()
    core["qualifies"] = core["annual_return"].gt(0) & core["paired_low"].gt(0)
    checks = core.pivot(index="strategy", columns="period", values="qualifies")
    checks = checks.reindex(columns=["Historical replay", "2026 replay"])
    return checks.index[checks.eq(True).all(axis=1)].tolist()
