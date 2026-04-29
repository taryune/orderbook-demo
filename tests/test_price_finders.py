"""Tests for price finder implementations."""

from __future__ import annotations

from orderbook.price_finders import find_prices_hardcoded
from orderbook.orderbook import build_orderbook
from orderbook.types import Offer


class TestFindPricesHardcoded:
    def test_passthrough(self):
        """Hardcoded finder returns initial_prices unchanged."""
        prices = (1.0, 3000.0, 94000.0)
        result = find_prices_hardcoded((), prices)
        assert result == prices

    def test_ignores_orderbooks(self):
        """Result is independent of orderbook contents."""
        book = build_orderbook(
            0,
            1,
            [Offer(sell=0, buy=1, amount=100.0, min_rate=0.5, owner_id=1)],
        )
        prices = (1.0, 2.0)
        assert find_prices_hardcoded((book,), prices) == prices

    def test_single_asset(self):
        prices = (42.0,)
        assert find_prices_hardcoded((), prices) == prices

    def test_empty_prices(self):
        assert find_prices_hardcoded((), ()) == ()
