"""Orderbook construction and queries."""

from __future__ import annotations

from bisect import bisect_right
from typing import Iterable

from orderbook.types import (
    Amount,
    AssetIdx,
    Offer,
    Orderbook,
    Price,
    Rate,
)


def build_orderbook(
    sell: AssetIdx,
    buy: AssetIdx,
    offers: Iterable[Offer],
) -> Orderbook:
    """Sort offers by min_rate ascending and compute cumulative prefix-sum.

    Validates that every offer has matching (sell, buy).
    """
    offer_list: list[Offer] = []
    for o in offers:
        if o.sell != sell or o.buy != buy:
            raise ValueError(
                f"Offer (sell={o.sell}, buy={o.buy}) doesn't match "
                f"book (sell={sell}, buy={buy})"
            )
        if o.amount <= 0:
            raise ValueError(f"Offer amount must be > 0, got {o.amount}")
        if o.min_rate <= 0:
            raise ValueError(f"Offer min_rate must be > 0, got {o.min_rate}")
        if o.sell == o.buy:
            raise ValueError(f"sell must != buy, got sell=buy={o.sell}")
        offer_list.append(o)

    # Sort by min_rate ascending
    offer_list.sort(key=lambda o: o.min_rate)
    offers_sorted = tuple(offer_list)

    # Build cumulative prefix-sum: cumulative_amount[k] = sum of first k offers
    cumsum: list[Amount] = [0.0]
    running = 0.0
    for o in offers_sorted:
        running += o.amount
        cumsum.append(running)
    cumulative_amount = tuple(cumsum)

    return Orderbook(
        sell=sell,
        buy=buy,
        offers_sorted=offers_sorted,
        cumulative_amount=cumulative_amount,
    )


def supply_at_rate(book: Orderbook, rate: Rate) -> Amount:
    """Total supply available at or below the given rate.

    Binary search on offers_sorted for the largest index where
    min_rate <= rate, then return cumulative_amount[index].
    """
    rates = [o.min_rate for o in book.offers_sorted]
    idx = bisect_right(rates, rate)
    return book.cumulative_amount[idx]


def exchange_rate(prices: tuple[Price, ...], sell: AssetIdx, buy: AssetIdx) -> Rate:
    """Exchange rate: units of buy-asset received per unit of sell-asset.

    Equals prices[sell] / prices[buy].
    """
    if prices[buy] == 0.0:
        raise ZeroDivisionError(f"Price of buy-asset (index {buy}) is zero")
    return prices[sell] / prices[buy]
