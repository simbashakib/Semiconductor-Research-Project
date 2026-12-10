"""Build dated features and compare rolling forecast rules on identical rows."""

from itertools import product

import numpy as np
import pandas as pd
import statsmodels.api as sm
from scipy.stats import norm
from statsmodels.stats.multitest import multipletests

from .acquire_prices import EQUITIES, TICKERS, research_snapshots

HORIZONS = (1, 5, 20, 60)
WINDOWS = (504, 252)
LINKS = (("ENTG", "TSM"), ("ASML", "TSM"), ("TSM", "NVDA"), ("MU", "NVDA"))
DIRECTIONS = tuple(direction for a, b in LINKS for direction in ((a, b), (b, a)))
DIRECTIONS += (("CPER", "Semiconductor basket"),)
COMPARISONS = (("signal", "baseline"), ("relationship", "signal"), ("relationship", "baseline"))
EVAL = {"development": ("2016-01-01", "2023-01-01"), "final": ("2023-01-01", "2026-01-01")}


def load_prices(through="final"):
    if through not in ("development", "final"):
        raise ValueError(f"Unknown forecast sample: {through}")
    tables = []
    audit = []
    for period, raw, _ in research_snapshots(through):
        close = raw["Adj Close"][list(TICKERS)]
        volume = raw["Volume"][list(TICKERS)]
        for ticker in TICKERS:
            series = close[ticker]
            first = series.first_valid_index()
            last = series.last_valid_index()
            if first is None or ((series.dropna() <= 0) | ~np.isfinite(series.dropna())).any():
                raise ValueError(f"Missing or invalid prices for {ticker} in {period}")
            audit.append(
                dict(
                    period=period,
                    ticker=ticker,
                    sessions=len(raw),
                    first=first.date(),
                    last=last.date(),
                    missing=int(series.isna().sum()),
                    missing_inside=int(series.loc[first:last].isna().sum()),
                    zero_volume=int((volume[ticker].eq(0) & series.notna()).sum()),
                )
            )
        tables.append(close)
    return pd.concat(tables), pd.DataFrame(audit)


def daily_returns(prices):
    return prices.pct_change(fill_method=None)


def spy_residuals(returns, equities):
    sample = returns[[*equities, "SPY"]].dropna()
    stocks = sample[list(equities)]
    design = sm.add_constant(sample[["SPY"]]).to_numpy()
    coefficients = np.linalg.lstsq(design, stocks, rcond=None)[0]
    return stocks - design @ coefficients


def equity_description(returns):
    output = []
    dates = {"2010–2015": ("2010", "2015"), "2016–2022": ("2016", "2022")}
    groups = [
        ("Designers", ("NVDA", "AMD", "AVGO")),
        ("Foundry", ("TSM",)),
        ("Integrated", ("MU", "INTC")),
        ("Equipment", ("ASML",)),
    ]
    for period, (start, end) in dates.items():
        sample = returns.loc[start:end, [*EQUITIES, "SPY"]].dropna()
        stocks = sample[list(EQUITIES)]
        residuals = spy_residuals(sample, EQUITIES)
        for name, panel in (("raw", stocks), ("SPY adjusted", residuals)):
            corr = panel.corr()
            upper = corr.to_numpy()[np.triu_indices(len(EQUITIES), k=1)]
            output.append(
                dict(
                    period=period,
                    adjustment=name,
                    group_a="All",
                    group_b="All",
                    pairs=len(upper),
                    correlation=upper.mean(),
                )
            )
            for i, (group_a, members_a) in enumerate(groups):
                for group_b, members_b in groups[i:]:
                    values = [
                        corr.loc[a, b]
                        for j, a in enumerate(members_a)
                        for b in (members_b[j + 1 :] if group_a == group_b else members_b)
                    ]
                    if values:
                        output.append(
                            dict(
                                period=period,
                                adjustment=name,
                                group_a=group_a,
                                group_b=group_b,
                                pairs=len(values),
                                correlation=np.mean(values),
                            )
                        )
    return pd.DataFrame(output)


def feature_table(returns, source, target):
    series = returns.assign(
        **{"Semiconductor basket": returns[list(EQUITIES)].mean(axis=1, skipna=False)}
    )
    selected = {"own": series[target], "market": series["SPY"], "linked": series[source]}
    if target != "Semiconductor basket":
        peers = [ticker for ticker in EQUITIES if ticker not in (source, target)]
        selected["sector"] = returns[peers].mean(axis=1, skipna=False)
    daily = pd.DataFrame(selected)
    log_returns = np.log1p(daily)
    trailing = {h: np.expm1(log_returns.rolling(h).sum()) for h in HORIZONS}
    features = pd.concat([trailing[h].add_suffix(f"_{h}") for h in HORIZONS], axis=1)
    windows = daily.rolling(60, min_periods=60)
    pair = windows["own"].corr(daily["linked"])
    own_market = windows["own"].corr(daily["market"])
    linked_market = windows["linked"].corr(daily["market"])
    denominator = np.sqrt((1 - own_market.pow(2)) * (1 - linked_market.pow(2)))
    features["partial_corr"] = (
        (pair - own_market * linked_market) / denominator.where(denominator > 0)
    ).clip(-1, 1)
    features["relative_x_corr"] = features["partial_corr"] * (
        features["linked_20"] - features["own_20"]
    )
    return features, trailing


def forecast_pair(returns, source, target, horizon, period, window):
    features, trailing = feature_table(returns, source, target)
    baseline = [column for column in features if column.startswith(("own_", "market_", "sector_"))]
    linked = [column for column in features if column.startswith("linked_")]
    data = features.assign(
        actual=trailing[horizon]["own"].shift(-horizon),
        target_date=returns.index.to_series().shift(-horizon),
    ).dropna()
    start, end = map(pd.Timestamp, EVAL[period])
    eligible = (data.index >= start) & (data["target_date"] < end)
    endpoints = pd.DatetimeIndex(data["target_date"])
    design = np.column_stack(
        (
            np.ones(len(data)),
            data[baseline + linked + ["partial_corr", "relative_x_corr"]].to_numpy(),
        )
    )
    actual = data["actual"].to_numpy()
    sizes = {
        "baseline": 1 + len(baseline),
        "signal": 1 + len(baseline) + len(linked),
        "relationship": design.shape[1],
    }
    rows = []
    for position in np.flatnonzero(eligible):
        origin = data.index[position]
        stop = endpoints.searchsorted(origin, side="right")
        if stop < window:
            continue
        training = slice(stop - window, stop)
        train_y = actual[training]
        output = dict(
            origin=origin,
            target_date=endpoints[position],
            actual=actual[position],
            train_last_target=endpoints[stop - 1],
            mean=train_y.mean(),
        )
        for name, width in sizes.items():
            fit = np.linalg.lstsq(design[training, :width], train_y, rcond=None)
            if fit[2] < width:
                raise ValueError(f"Rank-deficient model: {source}, {target}, {horizon}, {origin}")
            output[name] = design[position, :width] @ fit[0]
        rows.append(output)
    if not rows:
        raise ValueError(f"No predictions for {source}, {target}, {horizon}, {period}, {window}")
    return pd.DataFrame(rows).assign(
        source=source, target=target, horizon=horizon, period=period, window=window
    )


def evaluate(returns, period):
    return pd.concat(
        [
            forecast_pair(returns, a, b, horizon, period, window)
            for a, b in DIRECTIONS
            for horizon in HORIZONS
            for window in WINDOWS
        ],
        ignore_index=True,
    )


def loss_inference(difference, lags):
    fit = sm.OLS(difference, np.ones(len(difference))).fit(
        cov_type="HAC", cov_kwds={"maxlags": lags, "use_correction": True}
    )
    mean, se = float(fit.params[0]), float(fit.bse[0])
    return mean - 1.96 * se, mean + 1.96 * se, norm.sf(mean / se) if se > 0 else 1.0


def score(predictions, sessions):
    """Score forecasts spaced on a complete exchange calendar for Bartlett HAC."""
    if not sessions.is_unique or not sessions.is_monotonic_increasing:
        raise ValueError("Scoring sessions must be sorted and unique")
    metrics = []
    keys = ["period", "window", "source", "target", "horizon"]
    for key, block in predictions.groupby(keys, sort=False):
        block = block.sort_values("origin")
        horizon = key[-1]
        origin = sessions.get_indexer(block["origin"])
        target = sessions.get_indexer(block["target_date"])
        if np.any(origin < 0) or np.any(target - origin != horizon):
            raise ValueError(f"Forecast dates do not match the scored horizon: {key}")
        if np.any(np.diff(origin) != 1):
            raise ValueError(f"Forecast origins must be consecutive and unique for HAC: {key}")
        if (
            "train_last_target" in block
            and not block["train_last_target"].le(block["origin"]).all()
        ):
            raise ValueError(f"Training outcomes must be known at the forecast origin: {key}")
        squared = (
            block[["mean", "baseline", "signal", "relationship"]]
            .sub(block["actual"], axis=0)
            .pow(2)
        )
        losses = squared.mean()
        for model, reference in COMPARISONS:
            difference = (squared[reference] - squared[model]).to_numpy()
            bandwidth = max(20, 2 * horizon - 1)
            low, high, p_value = loss_inference(difference, bandwidth)
            _, _, p_wider = loss_inference(difference, 2 * bandwidth)
            stride = squared.iloc[::horizon].mean()
            metrics.append(
                dict(
                    zip(keys, key),
                    model=model,
                    reference=reference,
                    n=len(block),
                    mse=losses[model],
                    reference_mse=losses[reference],
                    mean_mse=losses["mean"],
                    baseline_mse=losses["baseline"],
                    gain_pct=100 * (1 - losses[model] / losses[reference]),
                    gain_vs_mean_pct=100 * (1 - losses[model] / losses["mean"]),
                    loss_diff_low=low,
                    loss_diff_high=high,
                    p_value=p_value,
                    p_value_wider=p_wider,
                    nonoverlap_n=len(squared.iloc[::horizon]),
                    nonoverlap_gain_pct=100 * (1 - stride[model] / stride[reference]),
                )
            )
    result = pd.DataFrame(metrics)
    for _, indices in result.groupby(["period", "window"]).groups.items():
        result.loc[indices, "p_holm"] = multipletests(
            result.loc[indices, "p_value"], method="holm"
        )[1]
        result.loc[indices, "p_holm_wider"] = multipletests(
            result.loc[indices, "p_value_wider"], method="holm"
        )[1]
    return result


def trading_candidates(metrics):
    rows = metrics.loc[metrics["reference"].eq("baseline")].copy()
    rows["passes"] = rows["gain_pct"].gt(0) & (
        rows["window"].eq(252) | (rows["gain_vs_mean_pct"].gt(0) & rows["p_holm"].lt(0.05))
    )
    spec = ["source", "target", "horizon", "model"]
    passes = rows.set_index([*spec, "period", "window"])["passes"]
    expected = pd.MultiIndex.from_tuples(product(EVAL, WINDOWS), names=["period", "window"])
    if not passes.index.is_unique:
        raise ValueError("Duplicate forecast scores in the trading gate")
    by_spec = passes.unstack(["period", "window"]).reindex(columns=expected)
    return by_spec.loc[by_spec.eq(True).all(axis=1)]
