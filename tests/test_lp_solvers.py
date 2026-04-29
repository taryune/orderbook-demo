"""Tests for LP solver implementations."""

from __future__ import annotations

from collections import defaultdict

from orderbook.lp_solvers import solve_lp_naive, solve_lp_cvxpy
from orderbook.orderbook import build_orderbook, exchange_rate, supply_at_rate
from orderbook.types import Offer


def _two_asset_books():
    """Two books: USD->ETH and ETH->USD, with known supply at rate=0.5."""
    # USD->ETH book: offers willing to sell at rate >= 0.5
    book_01 = build_orderbook(
        0,
        1,
        [
            Offer(sell=0, buy=1, amount=100.0, min_rate=0.3, owner_id=1),
            Offer(sell=0, buy=1, amount=200.0, min_rate=0.5, owner_id=2),
            Offer(sell=0, buy=1, amount=500.0, min_rate=2.0, owner_id=3),
        ],
    )
    # ETH->USD book: offers willing to sell at rate >= 1.0
    book_10 = build_orderbook(
        1,
        0,
        [
            Offer(sell=1, buy=0, amount=50.0, min_rate=1.0, owner_id=4),
            Offer(sell=1, buy=0, amount=100.0, min_rate=3.0, owner_id=5),
        ],
    )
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
        book = build_orderbook(
            0,
            1,
            [
                Offer(sell=0, buy=1, amount=100.0, min_rate=5.0, owner_id=1),
            ],
        )
        # rate(0->1) = 1/10 = 0.1, below min_rate=5.0
        volumes = solve_lp_naive((book,), (1.0, 10.0))
        assert volumes[(0, 1)] == 0.0


# ── Helpers for cvxpy tests ──────────────────────────────────────────


def _assert_balanced(volumes, prices, *, tol=1e-6):
    """Assert inflow >= outflow for every asset."""
    outflow: dict[int, float] = defaultdict(float)
    inflow: dict[int, float] = defaultdict(float)
    for (s, b), vol in volumes.items():
        outflow[s] += vol
        rate = exchange_rate(prices, s, b)
        inflow[b] += vol * rate
    all_assets = set(outflow.keys()) | set(inflow.keys())
    for asset in all_assets:
        inf = inflow.get(asset, 0.0)
        out = outflow.get(asset, 0.0)
        assert inf >= out - tol, (
            f"Asset {asset} imbalanced: inflow={inf:.6f} < outflow={out:.6f}"
        )


def _assert_supply_bounds(volumes, orderbooks, prices, *, tol=1e-6):
    """Assert volume <= supply_at_rate for every book."""
    for book in orderbooks:
        pair = (book.sell, book.buy)
        vol = volumes.get(pair, 0.0)
        rate = exchange_rate(prices, book.sell, book.buy)
        supply = supply_at_rate(book, rate)
        assert vol <= supply + tol, (
            f"Pair {pair}: volume={vol:.6f} > supply={supply:.6f}"
        )


def _balanced_two_asset_books():
    """Two books where full supply trade is naturally balanced.

    USD (price=1.0), ETH (price=2.0).
    rate(0->1) = 0.5, rate(1->0) = 2.0.

    Book 0->1: 100 USD offered at min_rate=0.5.
    Book 1->0: 50 ETH offered at min_rate=2.0.

    If both trade fully:
        outflow(USD) = 100, inflow(USD) = 50 * 2.0 = 100. Balanced.
        outflow(ETH) = 50,  inflow(ETH) = 100 * 0.5 = 50.  Balanced.
    """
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
            Offer(sell=1, buy=0, amount=50.0, min_rate=2.0, owner_id=2),
        ],
    )
    return (book_01, book_10), (1.0, 2.0)


def _imbalanced_two_asset_books():
    """Two books where naive LP would violate balance.

    USD (price=1.0), ETH (price=2.0).
    rate(0->1) = 0.5, rate(1->0) = 2.0.

    Book 0->1: 1000 USD offered (supply = 1000).
    Book 1->0: 10 ETH offered (supply = 10).

    Naive: outflow(USD) = 1000, inflow(USD) = 10 * 2 = 20. Imbalanced!
    cvxpy must reduce volume on 0->1 to restore balance.
    """
    book_01 = build_orderbook(
        0,
        1,
        [
            Offer(sell=0, buy=1, amount=1000.0, min_rate=0.1, owner_id=1),
        ],
    )
    book_10 = build_orderbook(
        1,
        0,
        [
            Offer(sell=1, buy=0, amount=10.0, min_rate=1.0, owner_id=2),
        ],
    )
    return (book_01, book_10), (1.0, 2.0)


def _three_asset_books():
    """Three-asset scenario (USD, ETH, BTC) with all six pair books."""
    prices = (1.0, 3000.0, 90000.0)
    books = (
        build_orderbook(
            0,
            1,
            [
                Offer(sell=0, buy=1, amount=6000.0, min_rate=0.0003, owner_id=1),
            ],
        ),
        build_orderbook(
            1,
            0,
            [
                Offer(sell=1, buy=0, amount=2.0, min_rate=2900.0, owner_id=2),
            ],
        ),
        build_orderbook(
            0,
            2,
            [
                Offer(sell=0, buy=2, amount=9000.0, min_rate=0.00001, owner_id=3),
            ],
        ),
        build_orderbook(
            2,
            0,
            [
                Offer(sell=2, buy=0, amount=0.1, min_rate=89000.0, owner_id=4),
            ],
        ),
        build_orderbook(
            1,
            2,
            [
                Offer(sell=1, buy=2, amount=0.5, min_rate=0.03, owner_id=5),
            ],
        ),
        build_orderbook(
            2,
            1,
            [
                Offer(sell=2, buy=1, amount=0.02, min_rate=28.0, owner_id=6),
            ],
        ),
    )
    return books, prices


# ── cvxpy solver tests ───────────────────────────────────────────────


class TestSolveLpCvxpy:
    def test_returns_volume_for_each_book(self):
        books, prices = _balanced_two_asset_books()
        volumes = solve_lp_cvxpy(books, prices)
        assert (0, 1) in volumes
        assert (1, 0) in volumes

    def test_volumes_non_negative(self):
        books, prices = _balanced_two_asset_books()
        volumes = solve_lp_cvxpy(books, prices)
        for vol in volumes.values():
            assert vol >= -1e-9

    def test_balanced_scenario_trades_full_supply(self):
        """When full trade is naturally balanced, cvxpy should trade everything."""
        books, prices = _balanced_two_asset_books()
        volumes = solve_lp_cvxpy(books, prices)
        assert abs(volumes[(0, 1)] - 100.0) < 1e-6
        assert abs(volumes[(1, 0)] - 50.0) < 1e-6

    def test_balanced_scenario_passes_balance_check(self):
        books, prices = _balanced_two_asset_books()
        volumes = solve_lp_cvxpy(books, prices)
        _assert_balanced(volumes, prices)

    def test_respects_supply_bounds(self):
        books, prices = _balanced_two_asset_books()
        volumes = solve_lp_cvxpy(books, prices)
        _assert_supply_bounds(volumes, books, prices)

    def test_imbalanced_scenario_reduces_volume(self):
        """cvxpy must reduce volume on the oversupplied side."""
        books, prices = _imbalanced_two_asset_books()
        volumes = solve_lp_cvxpy(books, prices)

        # Naive would trade 1000 on (0,1). cvxpy must trade less.
        assert volumes[(0, 1)] < 1000.0 - 1e-6

        # But it should still trade something (there IS supply on both sides).
        assert volumes[(0, 1)] > 0.0
        assert volumes[(1, 0)] > 0.0

    def test_imbalanced_scenario_passes_balance_check(self):
        books, prices = _imbalanced_two_asset_books()
        volumes = solve_lp_cvxpy(books, prices)
        _assert_balanced(volumes, prices)

    def test_imbalanced_scenario_respects_supply_bounds(self):
        books, prices = _imbalanced_two_asset_books()
        volumes = solve_lp_cvxpy(books, prices)
        _assert_supply_bounds(volumes, books, prices)

    def test_three_asset_balanced(self):
        books, prices = _three_asset_books()
        volumes = solve_lp_cvxpy(books, prices)
        _assert_balanced(volumes, prices)

    def test_three_asset_supply_bounds(self):
        books, prices = _three_asset_books()
        volumes = solve_lp_cvxpy(books, prices)
        _assert_supply_bounds(volumes, books, prices)

    def test_no_books(self):
        volumes = solve_lp_cvxpy((), (1.0,))
        assert volumes == {}

    def test_empty_book(self):
        book = build_orderbook(0, 1, [])
        volumes = solve_lp_cvxpy((book,), (1.0, 2.0))
        assert abs(volumes[(0, 1)]) < 1e-9

    def test_rate_below_all_offers(self):
        """If price ratio is below all min_rates, volume should be ~0."""
        book = build_orderbook(
            0,
            1,
            [
                Offer(sell=0, buy=1, amount=100.0, min_rate=5.0, owner_id=1),
            ],
        )
        volumes = solve_lp_cvxpy((book,), (1.0, 10.0))
        assert volumes[(0, 1)] < 1e-9

    def test_one_sided_book_zero_volume(self):
        """A single book with no counterparty should trade zero."""
        book = build_orderbook(
            0,
            1,
            [
                Offer(sell=0, buy=1, amount=100.0, min_rate=0.5, owner_id=1),
            ],
        )
        volumes = solve_lp_cvxpy((book,), (1.0, 2.0))
        # No book selling asset 1, so inflow(0) = 0.
        # Balance requires inflow(0) >= outflow(0), so outflow(0) must be 0.
        assert volumes[(0, 1)] < 1e-6
