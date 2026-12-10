"""Compare the documented network with all labelings of the same tree."""

from collections import Counter
from itertools import permutations

import pandas as pd

from .forecast_study import LINKS
from .portfolio import portfolio_metrics, simulate
from .trading_study import (
    TRADED,
    neighbor_returns,
    rank_weights,
    residual_returns,
    select_schedule,
)


def matching_trees():
    # The degree-three hub and degree-two bridge are adjacent. One leaf
    # attaches to the bridge and the other two attach to the hub.
    for hub, bridge in permutations(TRADED, 2):
        leaves = set(TRADED) - {hub, bridge}
        for bridge_leaf in sorted(leaves):
            yield tuple(
                sorted(
                    tuple(sorted(edge))
                    for edge in (
                        (hub, bridge),
                        (bridge, bridge_leaf),
                        *((hub, leaf) for leaf in leaves - {bridge_leaf}),
                    )
                )
            )


def compare_networks(scores, adjusted_close, bars):
    documented_edges = frozenset(frozenset(edge) for edge in LINKS)
    documented_degrees = Counter(ticker for edge in LINKS for ticker in edge)
    residuals = residual_returns(adjusted_close.pct_change(fill_method=None))
    periods = ("Historical replay", "2026 replay")
    schedules = {
        period: select_schedule(scores, period, sessions=bars.open.index) for period in periods
    }

    market = bars.open_return("SPY")
    rows = []
    for edges in matching_trees():
        edge_set = frozenset(frozenset(edge) for edge in edges)
        linked = neighbor_returns(residuals, edges).rolling(5).sum()
        linked.index.name = "origin"
        linked.columns.name = "ticker"
        signal = linked.stack()
        for period, (schedule, dates) in schedules.items():
            ranked = schedule.assign(placebo=signal.reindex(schedule.index))
            if ranked["placebo"].isna().any():
                raise ValueError("All networks must use the same forecast dates")
            orders = rank_weights(ranked, "placebo")
            path = simulate(bars, orders, dates["exit"].iloc[-1])
            rows.append(
                dict(
                    period=period,
                    edges=", ".join(f"{a}–{b}" for a, b in edges),
                    documented=edge_set == documented_edges,
                    same_named_degrees=Counter(ticker for edge in edges for ticker in edge)
                    == documented_degrees,
                    **portfolio_metrics(path, market),
                )
            )
    results = pd.DataFrame(rows)
    results["rank"] = (
        results.groupby("period")["annual_return"]
        .rank(
            ascending=False,
            method="min",
        )
        .astype(int)
    )
    return results.sort_values(["period", "rank", "edges"])
