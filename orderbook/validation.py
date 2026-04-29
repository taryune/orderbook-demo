"""Post-condition validation for BlockResult."""

from __future__ import annotations

from collections import defaultdict

from orderbook.types import BlockResult, Orderbook
from orderbook.orderbook import exchange_rate, supply_at_rate


class ValidationError(Exception):
    """Raised when a post-condition is violated."""


def validate(
    result: BlockResult,
    orderbooks: tuple[Orderbook, ...],
    *,
    tol: float = 1e-9,
) -> None:
    """Check post-conditions on a BlockResult.

    Raises ValidationError with a descriptive message if any check fails.

    Checks:
    1. Supply bounds: for each pair, volume <= supply_at_rate(book, rate).
    2. Asset balance: for each asset, total_inflow >= total_outflow.
    """
    _check_supply_bounds(result, orderbooks, tol=tol)
    _check_asset_balance(result, orderbooks, tol=tol)


def _check_supply_bounds(
    result: BlockResult,
    orderbooks: tuple[Orderbook, ...],
    *,
    tol: float,
) -> None:
    """Volume for each pair must not exceed available supply at the clearing rate."""
    prices = result.prices
    for book in orderbooks:
        pair = (book.sell, book.buy)
        vol = result.volumes.get(pair, 0.0)
        rate = exchange_rate(prices, book.sell, book.buy)
        supply = supply_at_rate(book, rate)

        if vol > supply + tol:
            raise ValidationError(
                f"Supply bound violated for pair {pair}: "
                f"volume={vol:.6f} > supply={supply:.6f} at rate={rate:.6f}"
            )


def _check_asset_balance(
    result: BlockResult,
    orderbooks: tuple[Orderbook, ...],
    *,
    tol: float,
) -> None:
    """For each asset, total inflow >= total outflow.

    Outflow of asset i = sum of volumes[(i, j)] for all j.
    Inflow of asset i = sum of volumes[(j, i)] * rate(j -> i) for all j.

    In a balanced system, you never create assets out of thin air.
    """
    prices = result.prices

    outflow: dict[int, float] = defaultdict(float)
    inflow: dict[int, float] = defaultdict(float)

    for (sell, buy), vol in result.volumes.items():
        outflow[sell] += vol
        # Convert vol (in sell-units) to buy-units via exchange rate
        rate = exchange_rate(prices, sell, buy)
        inflow[buy] += vol * rate

    # Collect all asset indices
    all_assets = set(outflow.keys()) | set(inflow.keys())

    violations: list[str] = []
    for asset in sorted(all_assets):
        inf = inflow.get(asset, 0.0)
        out = outflow.get(asset, 0.0)
        if inf < out - tol:
            violations.append(
                f"  asset {asset}: inflow={inf:.6f} < outflow={out:.6f} "
                f"(deficit={out - inf:.6f})"
            )

    if violations:
        raise ValidationError("Asset balance violated:\n" + "\n".join(violations))
