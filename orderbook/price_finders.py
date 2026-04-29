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
