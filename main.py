"""Example usage of the SPEEDEX-style pipeline.

Three assets (USD, ETH, BTC) with offers on all six pair-books.
Runs both the naive and cvxpy LP solvers for comparison.
"""

from __future__ import annotations

from orderbook.types import Asset, BlockResult, Offer
from orderbook.orderbook import build_orderbook
from orderbook.pipeline import run_block
from orderbook.price_finders import find_prices_hardcoded
from orderbook.lp_solvers import solve_lp_naive, solve_lp_cvxpy
from orderbook.clearers import clear_simple
from orderbook.validation import validate, ValidationError


def print_result(
    label: str,
    result: BlockResult,
    assets: tuple[Asset, ...],
    orderbooks: tuple,
) -> None:
    """Print a BlockResult and run validation."""
    print(f"\n{'=' * 60}")
    print(f"  {label}")
    print(f"{'=' * 60}")

    print("\nPrices:")
    for i, (asset, price) in enumerate(zip(assets, result.prices)):
        print(f"  [{i}] {asset.name}: {price:.2f}")

    print("\nVolumes (sell-asset units):")
    for (sell, buy), vol in sorted(result.volumes.items()):
        if vol > 1e-9:
            print(f"  {assets[sell].name} -> {assets[buy].name}: {vol:.6f}")

    print(f"\nTrades ({len(result.trades)} total):")
    for t in result.trades:
        status = "FULL" if t.fully_filled else "PARTIAL"
        print(
            f"  [{status}] {assets[t.sell].name} -> {assets[t.buy].name}: "
            f"sold={t.amount_sold:.6f}, received={t.amount_received:.6f}"
        )

    print("\nValidation:")
    try:
        validate(result, orderbooks)
        print("  All post-conditions satisfied.")
    except ValidationError as e:
        print(f"  VIOLATION: {e}")


def main():
    # ── Assets ──────────────────────────────────────────────────────
    assets = (
        Asset("USD", price=1.0),  # index 0
        Asset("ETH", price=3001.0),  # index 1
        Asset("BTC", price=94000.0),  # index 2
    )
    initial_prices = tuple(a.price for a in assets)

    # ── Offers ──────────────────────────────────────────────────────
    offers_usd_eth = [
        Offer(sell=0, buy=1, amount=5000.0, min_rate=0.00025, owner_id=1),
        Offer(sell=0, buy=1, amount=3000.0, min_rate=0.00030, owner_id=2),
        Offer(sell=0, buy=1, amount=2000.0, min_rate=0.00035, owner_id=3),
    ]
    offers_eth_usd = [
        Offer(sell=1, buy=0, amount=2.0, min_rate=2800.0, owner_id=4),
        Offer(sell=1, buy=0, amount=1.5, min_rate=3000.0, owner_id=5),
        Offer(sell=1, buy=0, amount=1.0, min_rate=3100.0, owner_id=6),
    ]
    offers_usd_btc = [
        Offer(sell=0, buy=2, amount=10000.0, min_rate=0.000010, owner_id=7),
        Offer(sell=0, buy=2, amount=5000.0, min_rate=0.000011, owner_id=8),
    ]
    offers_btc_usd = [
        Offer(sell=2, buy=0, amount=0.05, min_rate=90000.0, owner_id=9),
        Offer(sell=2, buy=0, amount=0.03, min_rate=93000.0, owner_id=10),
    ]
    offers_eth_btc = [
        Offer(sell=1, buy=2, amount=1.0, min_rate=0.030, owner_id=11),
        Offer(sell=1, buy=2, amount=0.5, min_rate=0.032, owner_id=12),
    ]
    offers_btc_eth = [
        Offer(sell=2, buy=1, amount=0.02, min_rate=28.0, owner_id=13),
        Offer(sell=2, buy=1, amount=0.01, min_rate=30.0, owner_id=14),
    ]

    # ── Build orderbooks ────────────────────────────────────────────
    orderbooks = (
        build_orderbook(0, 1, offers_usd_eth),
        build_orderbook(1, 0, offers_eth_usd),
        build_orderbook(0, 2, offers_usd_btc),
        build_orderbook(2, 0, offers_btc_usd),
        build_orderbook(1, 2, offers_eth_btc),
        build_orderbook(2, 1, offers_btc_eth),
    )

    # ── Run 1: Naive LP (no balancing) ──────────────────────────────
    result_naive = run_block(
        orderbooks=orderbooks,
        initial_prices=initial_prices,
        find_prices=find_prices_hardcoded,
        solve_lp=solve_lp_naive,
        clear=clear_simple,
    )
    print_result(
        "Naive LP (no cross-asset balancing)", result_naive, assets, orderbooks
    )

    # ── Run 2: cvxpy LP (balanced) ──────────────────────────────────
    result_cvxpy = run_block(
        orderbooks=orderbooks,
        initial_prices=initial_prices,
        find_prices=find_prices_hardcoded,
        solve_lp=solve_lp_cvxpy,
        clear=clear_simple,
    )
    print_result("cvxpy LP (balanced volumes)", result_cvxpy, assets, orderbooks)


if __name__ == "__main__":
    main()
