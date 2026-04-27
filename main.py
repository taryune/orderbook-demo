import cvxpy as cp
from itertools import permutations
from dataclasses import dataclass


@dataclass(frozen=True)
class Asset:
    name: str
    price: float
    supply: float


def rate(sell: Asset, buy: Asset) -> float:
    """Units of buy-asset received per unit of sell-asset."""
    return sell.price / buy.price


def outflow_of(i: int, x, n: int):
    """Total amount of asset i being sold across all books."""
    return sum(x[(i, other)] for other in range(n) if other != i)


def inflow_of(i: int, x, assets):
    """Total amount of asset i being bought, in units of asset i."""
    return sum(
        x[(other, i)] * rate(assets[other], assets[i])
        for other in range(len(assets))
        if other != i
    )


def solve(assets: list[Asset]):
    n = len(assets)
    # (A,B):A-B trade volume
    x = {(i, j): cp.Variable(nonneg=True) for i, j in permutations(range(n), 2)}

    constraints = []
    for i, asset in enumerate(assets):
        outflow = outflow_of(i, x, n)
        inflow = inflow_of(i, x, assets)
        constraints.append(outflow <= asset.supply)
        constraints.append(inflow >= outflow)

    objective = cp.Maximize(sum(var * assets[i].price for (i, _), var in x.items()))

    # solve
    prob = cp.Problem(objective, constraints)
    prob.solve()

    return prob, x


def main():
    assets = [
        Asset("USD", price=1.0, supply=10000),
        Asset("ETH", price=3001.0, supply=10),
        Asset("BTC", price=94000.0, supply=1.0),
    ]

    prob, x = solve(assets)
    print(f"status: {prob.status}")
    print(f"total trade value: {prob.value:.2f}")

    for (i, j), var in x.items():
        print(f"  {assets[i].name} -> {assets[j].name}: {var.value:.6f}")


if __name__ == "__main__":
    main()
