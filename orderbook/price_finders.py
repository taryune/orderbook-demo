"""Price-finder implementations.

Each function satisfies the PriceFinder protocol:
    (orderbooks, initial_prices) -> prices

"""

from __future__ import annotations

from orderbook.types import Orderbook, Price


def find_prices_hardcoded(
    orderbooks: tuple[Orderbook, ...],
    initial_prices: tuple[Price, ...],
) -> tuple[Price, ...]:
    """Pass initial_prices through unchanged.

    Useful for testing the LP and clearer in isolation —
    you supply the "correct" prices and skip price discovery entirely.
    """
    return initial_prices


def find_prices_tatonnement(
    orderbooks: tuple[Orderbook, ...],
    initial_prices: tuple[Price, ...],
    *,
    n_iters: int = 2000,
    initial_step: float = 0.1,
    step_up: float = 1.4,
    step_down: float = 0.8,
    tol: float = 1e-4,
) -> tuple[Price, ...]:
    """TODO: Implement tatonnement price finder
    loop:
        query the market: at current prices, what is supply and demand for each asset?
        for each asset i:
          if demand[i] > supply[i]:  raise price[i]
          else:                       lower price[i]
        the magnitude of the change is: step * price * |demand - supply|
        evaluate objective = ||supply - demand||²
        if it improved:  accept, grow step (×1.4)
        else:            reject, shrink step (×0.8)
        every 1000 rounds: ask the LP "is there any feasible trade volume at these prices?" — if yes, done
    """
    raise NotImplementedError
