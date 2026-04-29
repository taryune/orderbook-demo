"""Tests for LP solver implementations."""

from __future__ import annotations

from orderbook.lp_solvers import solve_lp_naive
from orderbook.orderbook import build_orderbook
from orderbook.types import Offer


def _two_asset_books():
    """Two books: USD->ETH and ETH->USD, with known supply at rate=0.5."""
    # USD->ETH book: offers willing to sell at rate >= 0.5
    book_01 = build_orderbook(0, 1, [
        Offer(sell=0, buy=1, amount=100.0, min_rate=0.3, owner_id=1),
        Offer(sell=0, buy=1, amount=200.0, min_rate=0.5, owner_id=2),
        Offer(sell=0, buy=1, amount=500.0, min_rate=2.0, owner_id=3),
    ])
    # ETH->USD book: offers willing to sell at rate >= 1.0
    book_10 = build_orderbook(1, 0, [
        Offer(sell=1, buy=0, amount=50.0, min_rate=1.0, owner_id=4),
        Offer(sell=1, buy=0, amount=100.0, min_rate=3.0, owner_id=5),
    ])
    return (book_01, book_10)


class TestSolveLpNaive:
    def test_returns_volume_for_each_book(self):
        books = _two_asset_books()
        prices = (1.0, 2.0)  # rate(0->1) = 0.5, rate(1->0) = 2.0
        volumes = solve_lp_naive(books, prices)
        assert (0, 1) in volumes
        assert (1, 0) in volumes

    def test_volume_equals_supply_at_rate(self):
        books = _two_asset_books()
        prices = (1.0, 2.0)  # rate(0->1) = 0.5, rate(1->0) = 2.0
        volumes = solve_lp_naive(books, prices)
        # Book (0,1): rate=0.5, offers with min_rate <= 0.5 are [0.3, 0.5]
        # supply = 100 + 200 = 300
        assert volumes[(0, 1)] == 300.0
        # Book (1,0): rate=2.0, offers with min_rate <= 2.0 are [1.0]
        # supply = 50
        assert volumes[(1, 0)] == 50.0

    def test_empty_books(self):
        book = build_orderbook(0, 1, [])
        volumes = solve_lp_naive((book,), (1.0, 2.0))
        assert volumes[(0, 1)] == 0.0

    def test_no_books(self):
        volumes = solve_lp_naive((), (1.0,))
        assert volumes == {}

    def test_rate_below_all_offers(self):
        """If price ratio is below all min_rates, volume should be 0."""
        book = build_orderbook(0, 1, [
            Offer(sell=0, buy=1, amount=100.0, min_rate=5.0, owner_id=1),
        ])
        # rate(0->1) = 1/10 = 0.1, below min_rate=5.0
        volumes = solve_lp_naive((book,), (1.0, 10.0))
        assert volumes[(0, 1)] == 0.0
