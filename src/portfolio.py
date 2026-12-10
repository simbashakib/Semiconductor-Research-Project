"""Account for share orders entered at the next open."""

from dataclasses import dataclass

import numpy as np
import pandas as pd

TRADING_BPS = 5
BORROW_BPS = 100


@dataclass(frozen=True)
class ExecutionBars:
    """OHLC prices and dividends in the same split-restated share units."""

    open: pd.DataFrame
    close: pd.DataFrame
    dividends: pd.DataFrame

    def __post_init__(self):
        dates = self.open.index
        columns = self.open.columns
        if (
            self.open.empty
            or not isinstance(dates, pd.DatetimeIndex)
            or dates.hasnans
            or not dates.is_unique
            or not dates.is_monotonic_increasing
            or not columns.is_unique
        ):
            raise ValueError("Execution bar sessions must be sorted and unique, with unique assets")
        for field in (self.close, self.dividends):
            if not dates.equals(field.index) or not columns.equals(field.columns):
                raise ValueError("Execution field sessions and asset columns must align")
        for field in (self.open, self.close):
            if not np.isfinite(field).all().all() or field.le(0).any().any():
                raise ValueError("Execution prices must be positive and finite")
        if not np.isfinite(self.dividends).all().all() or self.dividends.lt(0).any().any():
            raise ValueError("Dividends must be nonnegative and finite")

    def open_return(self, ticker):
        opens = self.open[ticker]
        return (opens + self.dividends[ticker]).div(opens.shift(1)) - 1


def simulate(bars, orders, terminal, trading_bps=TRADING_BPS, borrow_bps=BORROW_BPS):
    """Size at the prior close, fill at the next open, and carry share quantities."""
    if orders.empty or not orders.index.is_unique or not orders.index.is_monotonic_increasing:
        raise ValueError("Order schedule must be nonempty, sorted and unique")
    if not orders.columns.is_unique or not orders.columns.isin(bars.open.columns).all():
        raise ValueError("Order assets must be unique and present in the execution bars")
    if not np.isfinite(orders).all().all():
        raise ValueError("Order weights must be finite")
    if orders.abs().sum(axis=1).gt(1 + 1e-10).any():
        raise ValueError("Gross target exceeds 100% of reference NAV")
    opens = bars.open.loc[orders.index[0] : terminal, orders.columns]
    if (
        terminal not in opens.index
        or not orders.index.isin(opens.index).all()
        or terminal in orders.index
        or len(opens) < 2
    ):
        raise ValueError("Order dates and terminal must be on the execution calendar")
    reference = bars.close[orders.columns].shift(1).reindex(opens.index)
    dividends = bars.dividends.loc[opens.index, orders.columns]
    if reference.isna().any().any():
        raise ValueError("Orders require execution bars from the preceding close")
    if not np.isfinite([trading_bps, borrow_bps]).all() or min(trading_bps, borrow_bps) < 0:
        raise ValueError("Cost rates must be finite and nonnegative")

    all_orders = orders.reindex(opens.index)
    all_orders.loc[terminal] = 0.0
    trading_rate = trading_bps / 10_000
    borrow_rate = borrow_bps / 10_000
    shares = np.zeros(len(orders.columns))
    cash = 1.0
    last_price = opens.iloc[0].to_numpy()
    last_date = opens.index[0]
    # The entry fee belongs to the first holding-period return.
    last_nav = np.nan
    records = []
    for date, prices, prior_close, distribution, weights in zip(
        opens.index,
        opens.to_numpy(),
        reference.to_numpy(),
        dividends.to_numpy(),
        all_orders.to_numpy(),
        strict=True,
    ):
        prior_nav = cash + shares @ prior_close
        dividend_cash = shares @ distribution
        borrow = (
            np.maximum(-shares * last_price, 0).sum() * borrow_rate * (date - last_date).days / 365
        )
        cash += dividend_cash - borrow
        pretrade = cash + shares @ prices
        if pretrade <= 0 or prior_nav <= 0:
            raise ArithmeticError(f"Portfolio depleted on {date.date()}")

        pre_holdings = shares * prices
        traded = fee = 0.0
        if np.isfinite(weights).all():
            target_shares = weights * prior_nav / prior_close
            order_values = (target_shares - shares) * prices
            traded = np.abs(order_values).sum()
            fee = trading_rate * traded
            cash -= order_values.sum() + fee
            shares = target_shares
        holdings = shares * prices
        nav = cash + holdings.sum()
        if nav <= 0:
            raise ArithmeticError(f"Fees depleted portfolio on {date.date()}")
        records.append(
            dict(
                date=date,
                nav=nav,
                daily_return=nav / last_nav - 1,
                turnover=traded / pretrade,
                dividend_cash=dividend_cash,
                trading_fee=fee,
                borrow_fee=borrow,
                pretrade_gross_exposure=np.abs(pre_holdings).sum() / pretrade,
                pretrade_net_exposure=pre_holdings.sum() / pretrade,
                gross_exposure=np.abs(holdings).sum() / nav,
                net_exposure=holdings.sum() / nav,
            )
        )
        last_nav = 1.0 if date == opens.index[0] else nav
        last_price, last_date = prices, date
    return pd.DataFrame(records).set_index("date")


def portfolio_metrics(path, market_returns):
    daily = path["daily_return"].iloc[1:]
    market = market_returns.reindex(daily.index)
    realized_beta = daily.cov(market) / market.var() if market.var() > 0 else np.nan
    years = len(daily) / 252
    drawdown = path.nav.div(path.nav.cummax().clip(lower=1)) - 1
    volatility = daily.std() * np.sqrt(252)
    return dict(
        total_return=path.nav.iloc[-1] - 1,
        annual_return=path.nav.iloc[-1] ** (1 / years) - 1,
        volatility=volatility,
        sharpe=(252 * daily.mean() / volatility) if volatility > 0 else np.nan,
        max_drawdown=drawdown.min(),
        annual_turnover=path.turnover.sum() / years,
        market_beta=realized_beta,
        peak_gross=path[["pretrade_gross_exposure", "gross_exposure"]].max().max(),
        peak_abs_net=path[["pretrade_net_exposure", "net_exposure"]].abs().max().max(),
        sessions=len(daily),
        first_open=path.index[0].date(),
        last_open=path.index[-1].date(),
    )
