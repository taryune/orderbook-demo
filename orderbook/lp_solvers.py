"""LP solver implementations.

Each function satisfies the LPSolver protocol:
    (orderbooks, prices) -> Volumes
"""

from __future__ import annotations

from orderbook.types import Orderbook, Price, Volumes
from orderbook.orderbook import exchange_rate, supply_at_rate


def solve_lp_naive(
    orderbooks: tuple[Orderbook, ...],
    prices: tuple[Price, ...],
) -> Volumes:
    """Naive mock: for each book, trade the full available supply.

    Computes exchange_rate from prices, then returns supply_at_rate
    for each orderbook. This is a useful baseline to see the pipeline
    shape, but it will NOT balance inflows/outflows across assets.

    Balance violations will be caught by validation.validate().
    """
    volumes: Volumes = {}
    for book in orderbooks:
        rate = exchange_rate(prices, book.sell, book.buy)
        vol = supply_at_rate(book, rate)
        volumes[(book.sell, book.buy)] = vol
    return volumes


def solve_lp_cvxpy(
    orderbooks: tuple[Orderbook, ...],
    prices: tuple[Price, ...],
) -> Volumes:
    """TODO: Implement cvxpy solver
    Constraints:
    - x[(s,b)] <= supply_at_rate(book, exchange_rate(prices, s, b))
    - i: inflow(i) >= outflow(i)

    Objective:
    Max(sum(x[(s,b)] * prices[s] for all (s,b)))
    """
    raise NotImplementedError
