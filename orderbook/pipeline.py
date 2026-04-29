"""Pipeline composition — the run_block function."""

from __future__ import annotations

from orderbook.types import (
    BlockResult,
    Clearer,
    LPSolver,
    Orderbook,
    Price,
    PriceFinder,
)


def run_block(
    orderbooks: tuple[Orderbook, ...],
    initial_prices: tuple[Price, ...],
    *,
    find_prices: PriceFinder,
    solve_lp: LPSolver,
    clear: Clearer,
) -> BlockResult:
    """Run the full pipeline for one block.

    1. Discover clearing prices.
    2. Solve the LP for per-book volumes.
    3. Clear individual offers against the volumes.
    """
    prices = find_prices(orderbooks, initial_prices)
    volumes = solve_lp(orderbooks, prices)
    trades = clear(orderbooks, volumes, prices)
    return BlockResult(prices=prices, volumes=volumes, trades=trades)
