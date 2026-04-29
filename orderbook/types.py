from __future__ import annotations

from typing import NamedTuple, Protocol

# Primitive aliases

AssetIdx = int  # 0-based index into the assets list
Price = float  # numeraire price per unit of an asset
Rate = float  # exchange rate (sell-asset per buy-asset)
Amount = float  # quantity, in units of some asset
Pair = tuple[AssetIdx, AssetIdx]  # (sell_idx, buy_idx)

# Data types (NamedTuples)


class Asset(NamedTuple):
    """Label + numeraire price. Immutable for the duration of a block."""

    name: str
    price: Price


class Offer(NamedTuple):
    """A single limit order in one direction."""

    sell: AssetIdx  # asset being sold
    buy: AssetIdx  # asset being acquired
    amount: Amount  # in units of sell-asset
    min_rate: Rate  # minimum acceptable price[sell] / price[buy]
    owner_id: int  # opaque identifier


class Orderbook(NamedTuple):
    """Central queryable structure for one (sell, buy) pair.

    offers_sorted : sorted by min_rate ascending
    cumulative_amount : prefix-sum of amounts; len == len(offers_sorted) + 1
    """

    sell: AssetIdx
    buy: AssetIdx
    offers_sorted: tuple[Offer, ...]
    cumulative_amount: tuple[Amount, ...]


class TradeResult(NamedTuple):
    """Output of clearing, one per touched offer."""

    offer_index: int  # index into the orderbook's offers_sorted
    sell: AssetIdx
    buy: AssetIdx
    amount_sold: Amount  # in units of sell-asset; <= offer.amount
    amount_received: Amount  # in units of buy-asset
    fully_filled: bool


# Per-book trade volumes: (sell_idx, buy_idx) -> amount in sell-asset units.
Volumes = dict[Pair, Amount]


class BlockResult(NamedTuple):
    """Final output of the pipeline."""

    prices: tuple[Price, ...]
    volumes: Volumes
    trades: tuple[TradeResult, ...]


# Protocols (function signatures for swappable algorithm phases)


class PriceFinder(Protocol):
    def __call__(
        self,
        orderbooks: tuple[Orderbook, ...],
        initial_prices: tuple[Price, ...],
    ) -> tuple[Price, ...]: ...


class LPSolver(Protocol):
    def __call__(
        self,
        orderbooks: tuple[Orderbook, ...],
        prices: tuple[Price, ...],
    ) -> Volumes: ...


class Clearer(Protocol):
    def __call__(
        self,
        orderbooks: tuple[Orderbook, ...],
        volumes: Volumes,
        prices: tuple[Price, ...],
    ) -> tuple[TradeResult, ...]: ...
