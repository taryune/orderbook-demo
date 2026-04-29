"""Tests for orderbook construction and queries."""

from __future__ import annotations

import pytest

from orderbook.types import Offer
from orderbook.orderbook import build_orderbook, supply_at_rate, exchange_rate


# ── Fixtures ──────────────────────────────────────────────────────────


def _make_offers() -> list[Offer]:
    """Three offers on the (0 -> 1) book with distinct min_rates."""
    return [
        Offer(sell=0, buy=1, amount=100.0, min_rate=0.5, owner_id=1),
        Offer(sell=0, buy=1, amount=200.0, min_rate=1.0, owner_id=2),
        Offer(sell=0, buy=1, amount=300.0, min_rate=2.0, owner_id=3),
    ]


# ── build_orderbook ──────────────────────────────────────────────────


class TestBuildOrderbook:
    def test_sorts_by_min_rate(self):
        # Feed offers in reverse order; should come out sorted ascending
        offers = list(reversed(_make_offers()))
        book = build_orderbook(0, 1, offers)
        rates = [o.min_rate for o in book.offers_sorted]
        assert rates == [0.5, 1.0, 2.0]

    def test_cumulative_amount(self):
        book = build_orderbook(0, 1, _make_offers())
        assert book.cumulative_amount == (0.0, 100.0, 300.0, 600.0)

    def test_cumulative_amount_starts_at_zero(self):
        book = build_orderbook(0, 1, _make_offers())
        assert book.cumulative_amount[0] == 0.0

    def test_cumulative_amount_length(self):
        book = build_orderbook(0, 1, _make_offers())
        assert len(book.cumulative_amount) == len(book.offers_sorted) + 1

    def test_empty_book(self):
        book = build_orderbook(0, 1, [])
        assert book.offers_sorted == ()
        assert book.cumulative_amount == (0.0,)

    def test_rejects_mismatched_pair(self):
        bad_offer = Offer(sell=0, buy=2, amount=10.0, min_rate=1.0, owner_id=1)
        with pytest.raises(ValueError, match="doesn't match"):
            build_orderbook(0, 1, [bad_offer])

    def test_rejects_zero_amount(self):
        bad_offer = Offer(sell=0, buy=1, amount=0.0, min_rate=1.0, owner_id=1)
        with pytest.raises(ValueError, match="amount must be > 0"):
            build_orderbook(0, 1, [bad_offer])

    def test_rejects_negative_min_rate(self):
        bad_offer = Offer(sell=0, buy=1, amount=10.0, min_rate=-1.0, owner_id=1)
        with pytest.raises(ValueError, match="min_rate must be > 0"):
            build_orderbook(0, 1, [bad_offer])

    def test_sell_buy_fields(self):
        book = build_orderbook(0, 1, _make_offers())
        assert book.sell == 0
        assert book.buy == 1


# ── supply_at_rate ───────────────────────────────────────────────────


class TestSupplyAtRate:
    def test_below_all_rates(self):
        book = build_orderbook(0, 1, _make_offers())
        assert supply_at_rate(book, 0.1) == 0.0

    def test_at_first_rate(self):
        book = build_orderbook(0, 1, _make_offers())
        assert supply_at_rate(book, 0.5) == 100.0

    def test_between_rates(self):
        book = build_orderbook(0, 1, _make_offers())
        assert supply_at_rate(book, 0.7) == 100.0

    def test_at_second_rate(self):
        book = build_orderbook(0, 1, _make_offers())
        assert supply_at_rate(book, 1.0) == 300.0

    def test_above_all_rates(self):
        book = build_orderbook(0, 1, _make_offers())
        assert supply_at_rate(book, 10.0) == 600.0

    def test_empty_book(self):
        book = build_orderbook(0, 1, [])
        assert supply_at_rate(book, 1.0) == 0.0


# ── exchange_rate ────────────────────────────────────────────────────


class TestExchangeRate:
    def test_simple_rate(self):
        prices = (1.0, 2.0, 4.0)
        assert exchange_rate(prices, 2, 0) == 4.0  # 4.0 / 1.0

    def test_symmetric(self):
        prices = (1.0, 3000.0)
        r_01 = exchange_rate(prices, 0, 1)
        r_10 = exchange_rate(prices, 1, 0)
        assert abs(r_01 * r_10 - 1.0) < 1e-12

    def test_zero_buy_price_raises(self):
        prices = (1.0, 0.0)
        with pytest.raises(ZeroDivisionError):
            exchange_rate(prices, 0, 1)
