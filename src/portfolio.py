"""Position accounting for the next-open backtest."""

import numpy as np
import pandas as pd

TRADING_BPS = 5
BORROW_BPS = 100


def apply_order(holdings, nav, target_weights, rate):
    """Solve post-fee NAV and simultaneously net old positions against new targets."""
    after_fees = nav
    for _ in range(12):
        new_holdings = target_weights * after_fees
        fee = rate * np.abs(new_holdings - holdings).sum()
        next_nav = nav - fee
        if np.isclose(next_nav, after_fees, rtol=1e-13, atol=1e-15):
            traded = np.abs(new_holdings - holdings).sum()
            return new_holdings, next_nav - new_holdings.sum(), traded, fee
        after_fees = next_nav
    raise ArithmeticError("Post-fee NAV did not converge")


def simulate(adjusted_open, orders, terminal, trading_bps=TRADING_BPS, borrow_bps=BORROW_BPS):
    """Mark positions at each open and apply orders after marking and borrow accrual."""
    if orders.empty or not orders.index.is_unique or not orders.index.is_monotonic_increasing:
        raise ValueError("Order schedule must be nonempty, sorted and unique")
    opens = adjusted_open.loc[orders.index[0] : terminal, orders.columns]
    if (
        terminal not in opens.index
        or not orders.index.isin(opens.index).all()
        or terminal in orders.index
        or len(opens) < 2
    ):
        raise ValueError("Order dates and terminal must be on the execution calendar")
    if orders.abs().sum(axis=1).gt(1 + 1e-10).any():
        raise ValueError("Gross target exceeds 100% NAV")
    if not np.isfinite(orders).all().all():
        raise ValueError("Order weights must be finite")
    if not np.isfinite(opens).all().all() or opens.le(0).any().any():
        raise ValueError("Execution prices must be positive and finite")
    if trading_bps < 0 or borrow_bps < 0:
        raise ValueError("Cost rates must be nonnegative")
    rate = trading_bps / 10_000
    borrow_rate = borrow_bps / 10_000
    holdings = np.zeros(len(orders.columns))
    cash = 1.0
    last_price = None
    last_date = None
    last_nav = 1.0
    records = []
    all_orders = orders.reindex(opens.index)
    all_orders.loc[terminal] = 0.0
    for (date, prices), (_, target) in zip(opens.iterrows(), all_orders.iterrows(), strict=True):
        borrow = 0.0
        if last_price is not None:
            borrow = np.maximum(-holdings, 0).sum() * borrow_rate * (date - last_date).days / 365
            cash -= borrow
            holdings *= prices.to_numpy() / last_price
        pretrade = cash + holdings.sum()
        if pretrade <= 0:
            raise ArithmeticError(f"Portfolio depleted on {date.date()}")
        traded = fee = 0.0
        if target.notna().all():
            holdings, cash, traded, fee = apply_order(holdings, pretrade, target.to_numpy(), rate)
        nav = cash + holdings.sum()
        records.append(
            dict(
                date=date,
                nav=nav,
                daily_return=nav / last_nav - 1,
                turnover=traded / pretrade,
                trading_fee=fee,
                borrow_fee=borrow,
                gross_exposure=np.abs(holdings).sum() / nav,
                net_exposure=holdings.sum() / nav,
            )
        )
        last_price, last_date, last_nav = prices.to_numpy(), date, nav
    return pd.DataFrame(records).set_index("date")


def portfolio_metrics(path, market_open):
    daily = path["daily_return"]
    market = market_open.pct_change(fill_method=None).reindex(path.index[1:])
    realized_beta = daily.iloc[1:].cov(market) / market.var()
    years = (len(path) - 1) / 252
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
        sessions=len(path) - 1,
        first_open=path.index[0].date(),
        last_open=path.index[-1].date(),
    )
