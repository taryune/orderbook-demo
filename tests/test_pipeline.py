"""End-to-end pipeline tests.

Tests the full run_block flow with mock implementations,
and verifies the composability / injection patterns from the design doc.
"""

from __future__ import annotations

import pytest

from orderbook.types import (
    BlockResult,
    Offer,
    TradeResult,
)
from orderbook.orderbook import build_orderbook
from orderbook.pipeline import run_block
from orderbook.price_finders import find_prices_hardcoded
from orderbook.lp_solvers import solve_lp_naive
from orderbook.clearers import clear_simple
from orderbook.validation import validate, ValidationError


# ── Helpers ──────────────────────────────────────────────────────────


def _balanced_two_asset_scenario():
    """A carefully balanced 2-asset scenario where naive LP happens to balance.

    USD (price=1.0) and ETH (price=2.0).
    Exchange rate USD->ETH = 0.5, ETH->USD = 2.0.

    Book USD->ETH: one offer, 100 USD at min_rate=0.5.
    Book ETH->USD: one offer, 50 ETH at min_rate=2.0.

    Naive LP will trade all supply on both books.
    Outflow USD = 100, Inflow USD = 50 * 2.0 = 100.  Balanced.
    Outflow ETH = 50,  Inflow ETH = 100 * 0.5 = 50.  Balanced.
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


# ── Pipeline integration ────────────────────────────────────────────


class TestRunBlock:
    def test_returns_block_result(self):
        books, prices = _balanced_two_asset_scenario()
        result = run_block(
            books,
            prices,
            find_prices=find_prices_hardcoded,
            solve_lp=solve_lp_naive,
            clear=clear_simple,
        )
        assert isinstance(result, BlockResult)

    def test_prices_passed_through(self):
        books, prices = _balanced_two_asset_scenario()
        result = run_block(
            books,
            prices,
            find_prices=find_prices_hardcoded,
            solve_lp=solve_lp_naive,
            clear=clear_simple,
        )
        assert result.prices == prices

    def test_volumes_populated(self):
        books, prices = _balanced_two_asset_scenario()
        result = run_block(
            books,
            prices,
            find_prices=find_prices_hardcoded,
            solve_lp=solve_lp_naive,
            clear=clear_simple,
        )
        assert (0, 1) in result.volumes
        assert (1, 0) in result.volumes
        assert result.volumes[(0, 1)] == 100.0
        assert result.volumes[(1, 0)] == 50.0

    def test_trades_populated(self):
        books, prices = _balanced_two_asset_scenario()
        result = run_block(
            books,
            prices,
            find_prices=find_prices_hardcoded,
            solve_lp=solve_lp_naive,
            clear=clear_simple,
        )
        assert len(result.trades) == 2
        assert all(isinstance(t, TradeResult) for t in result.trades)

    def test_balanced_scenario_passes_validation(self):
        """A balanced scenario should pass all post-condition checks."""
        books, prices = _balanced_two_asset_scenario()
        result = run_block(
            books,
            prices,
            find_prices=find_prices_hardcoded,
            solve_lp=solve_lp_naive,
            clear=clear_simple,
        )
        # Should NOT raise
        validate(result, books)


# ── Composability: stub injection ────────────────────────────────────


class TestComposability:
    def test_stub_clearer(self):
        """Inject a no-op clearer that returns empty trades."""
        books, prices = _balanced_two_asset_scenario()
        result = run_block(
            books,
            prices,
            find_prices=find_prices_hardcoded,
            solve_lp=solve_lp_naive,
            clear=lambda orderbooks, volumes, prices: (),
        )
        assert result.trades == ()
        # Volumes should still be computed
        assert len(result.volumes) == 2

    def test_stub_lp_solver(self):
        """Inject a stub LP that returns zero volumes."""
        books, prices = _balanced_two_asset_scenario()

        def zero_lp(orderbooks, prices):
            return {(b.sell, b.buy): 0.0 for b in orderbooks}

        result = run_block(
            books,
            prices,
            find_prices=find_prices_hardcoded,
            solve_lp=zero_lp,
            clear=clear_simple,
        )
        # Zero volumes -> no trades
        assert result.trades == ()

    def test_custom_price_finder(self):
        """Inject a price finder that doubles all prices."""
        books, prices = _balanced_two_asset_scenario()

        def double_prices(orderbooks, initial_prices):
            return tuple(p * 2 for p in initial_prices)

        result = run_block(
            books,
            prices,
            find_prices=double_prices,
            solve_lp=solve_lp_naive,
            clear=clear_simple,
        )
        # Prices should be doubled
        assert result.prices == (2.0, 4.0)
        # Exchange rates are unchanged (ratios same), so volumes same
        assert result.volumes[(0, 1)] == 100.0

    def test_recording_lp(self):
        """Inject an LP that records what prices it saw (closure pattern)."""
        books, prices = _balanced_two_asset_scenario()
        captured: dict = {}

        def recording_lp(orderbooks, prices):
            captured["prices"] = prices
            captured["n_books"] = len(orderbooks)
            return {(b.sell, b.buy): 0.0 for b in orderbooks}

        run_block(
            books,
            prices,
            find_prices=find_prices_hardcoded,
            solve_lp=recording_lp,
            clear=clear_simple,
        )
        assert captured["prices"] == (1.0, 2.0)
        assert captured["n_books"] == 2


# ── Validation edge cases ───────────────────────────────────────────


class TestValidation:
    def test_unbalanced_scenario_fails_validation(self):
        """A one-sided book should fail the balance check."""
        book = build_orderbook(
            0,
            1,
            [
                Offer(sell=0, buy=1, amount=100.0, min_rate=0.5, owner_id=1),
            ],
        )
        result = run_block(
            (book,),
            (1.0, 2.0),
            find_prices=find_prices_hardcoded,
            solve_lp=solve_lp_naive,
            clear=clear_simple,
        )
        with pytest.raises(ValidationError, match="Asset balance violated"):
            validate(result, (book,))

    def test_empty_pipeline(self):
        """Empty orderbooks and empty prices should validate fine."""
        result = run_block(
            (),
            (),
            find_prices=find_prices_hardcoded,
            solve_lp=solve_lp_naive,
            clear=clear_simple,
        )
        assert result.prices == ()
        assert result.volumes == {}
        assert result.trades == ()
        validate(result, ())
