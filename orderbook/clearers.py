"""Clearer implementations.

Each function satisfies the Clearer protocol:
    (orderbooks, volumes, prices) -> tuple[TradeResult, ...]
"""

from __future__ import annotations

from orderbook.types import (
    Orderbook,
    Price,
    TradeResult,
    Volumes,
)
from orderbook.orderbook import exchange_rate


def clear_simple(
    orderbooks: tuple[Orderbook, ...],
    volumes: Volumes,
    prices: tuple[Price, ...],
) -> tuple[TradeResult, ...]:
    """Priority-fill clearing

    For each orderbook:
    1. Look up the allocated volume for this (sell, buy) pair.
    2. Walk offers in min_rate ascending order (most aggressive first).
    3. Fully fill each offer until volume is exhausted.
    4. Partial fill the boundary offer if volume runs out mid-offer.
    5. Compute amount_received using the clearing exchange rate.

    Emits one TradeResult per touched offer. Zero-fill offers are skipped.
    """
    results: list[TradeResult] = []

    for book in orderbooks:
        pair = (book.sell, book.buy)
        remaining = volumes.get(pair, 0.0)

        if remaining <= 0.0:
            continue

        rate = exchange_rate(prices, book.sell, book.buy)

        for idx, offer in enumerate(book.offers_sorted):
            if remaining <= 0.0:
                break

            # This offer's min_rate exceeds the clearing rate — stop.
            if offer.min_rate > rate:
                break

            fill = min(offer.amount, remaining)
            received = fill * rate  # convert sell-units to buy-units

            results.append(
                TradeResult(
                    offer_index=idx,
                    sell=book.sell,
                    buy=book.buy,
                    amount_sold=fill,
                    amount_received=received,
                    fully_filled=(fill >= offer.amount),
                )
            )

            remaining -= fill

    return tuple(results)
