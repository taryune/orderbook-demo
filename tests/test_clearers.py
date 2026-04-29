"""Tests for clearer implementations."""

from __future__ import annotations

from orderbook.clearers import clear_simple
from orderbook.orderbook import build_orderbook
from orderbook.types import Offer, Volumes


def _single_book():
    """One book (0->1) with three offers at different min_rates."""
    return build_orderbook(
        0,
        1,
        [
            Offer(sell=0, buy=1, amount=100.0, min_rate=0.3, owner_id=1),
            Offer(sell=0, buy=1, amount=200.0, min_rate=0.5, owner_id=2),
            Offer(sell=0, buy=1, amount=300.0, min_rate=1.0, owner_id=3),
        ],
    )


class TestClearSimple:
    def test_full_fill_all(self):
        """Volume covers all eligible offers -> all fully filled."""
        book = _single_book()
        prices = (1.0, 2.0)  # rate = 0.5
        # supply at rate 0.5 = 100 + 200 = 300 (offers with min_rate <= 0.5)
        volumes: Volumes = {(0, 1): 300.0}
        trades = clear_simple((book,), volumes, prices)

        assert len(trades) == 2  # only 2 offers have min_rate <= 0.5
        assert all(t.fully_filled for t in trades)
        assert trades[0].amount_sold == 100.0
        assert trades[1].amount_sold == 200.0

    def test_partial_fill_boundary(self):
        """Volume doesn't cover the second offer entirely."""
        book = _single_book()
        prices = (1.0, 2.0)  # rate = 0.5
        volumes: Volumes = {(0, 1): 150.0}  # 100 + 50 partial
        trades = clear_simple((book,), volumes, prices)

        assert len(trades) == 2
        assert trades[0].fully_filled is True
        assert trades[0].amount_sold == 100.0
        assert trades[1].fully_filled is False
        assert trades[1].amount_sold == 50.0

    def test_zero_volume(self):
        """No volume allocated -> no trades."""
        book = _single_book()
        prices = (1.0, 2.0)
        volumes: Volumes = {(0, 1): 0.0}
        trades = clear_simple((book,), volumes, prices)
        assert len(trades) == 0

    def test_missing_pair_in_volumes(self):
        """If the pair isn't in volumes dict, no trades."""
        book = _single_book()
        prices = (1.0, 2.0)
        volumes: Volumes = {}
        trades = clear_simple((book,), volumes, prices)
        assert len(trades) == 0

    def test_amount_received_uses_rate(self):
        """amount_received = amount_sold * exchange_rate."""
        book = _single_book()
        prices = (1.0, 2.0)  # rate = 0.5
        volumes: Volumes = {(0, 1): 100.0}
        trades = clear_simple((book,), volumes, prices)

        assert len(trades) == 1
        assert trades[0].amount_sold == 100.0
        assert abs(trades[0].amount_received - 50.0) < 1e-12  # 100 * 0.5

    def test_stops_at_rate_boundary(self):
        """Offers with min_rate > clearing rate are NOT filled."""
        book = _single_book()
        prices = (1.0, 2.0)  # rate = 0.5
        # Give more volume than eligible supply, but clearer should stop
        volumes: Volumes = {(0, 1): 1000.0}
        trades = clear_simple((book,), volumes, prices)

        # Only offers with min_rate <= 0.5: two offers (0.3, 0.5)
        assert len(trades) == 2
        total_sold = sum(t.amount_sold for t in trades)
        assert total_sold == 300.0  # 100 + 200

    def test_trade_result_fields(self):
        """Check all TradeResult fields are populated correctly."""
        book = _single_book()
        prices = (1.0, 2.0)
        volumes: Volumes = {(0, 1): 100.0}
        trades = clear_simple((book,), volumes, prices)

        t = trades[0]
        assert t.offer_index == 0
        assert t.sell == 0
        assert t.buy == 1
        assert t.amount_sold == 100.0
        assert t.fully_filled is True

    def test_multiple_books(self):
        """clear_simple processes all books."""
        book_01 = build_orderbook(
            0,
            1,
            [
                Offer(sell=0, buy=1, amount=100.0, min_rate=0.5, owner_id=1),
            ],
        )
        book_10 = build_orderbook(
            1,
            0,
            [
                Offer(sell=1, buy=0, amount=50.0, min_rate=1.0, owner_id=2),
            ],
        )
        prices = (1.0, 2.0)
        volumes: Volumes = {(0, 1): 100.0, (1, 0): 50.0}
        trades = clear_simple((book_01, book_10), volumes, prices)

        assert len(trades) == 2
        sell_assets = {t.sell for t in trades}
        assert sell_assets == {0, 1}
