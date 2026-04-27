import cvxpy as cp
from itertools import permutations


def main():
    assets = [
        ("USD", 1.0),
        ("ETH", 3001.0),
        ("BTC", 94000.0),
    ]
    supplies = [10000, 10, 0.5]

    n = len(assets)
    # (A,B):A-B trade volume
    x = {(i, j): cp.Variable(nonneg=True) for i, j in permutations(range(n), 2)}

    constraints = []
    for i in range(n):
        # how much of assset_i is being sold
        outflow = sum(x[(i, j)] for j in range(n) if j != i)
        # how much of assset_i is being bought
        inflow = sum(
            x[(j, i)] * (assets[j][1] / assets[i][1]) for j in range(n) if j != i
        )
        # for each asset i, total outflow ≤ supply[i]
        constraints.append(outflow <= supplies[i])
        # for each asset i, inflow >= outflow
        constraints.append(inflow >= outflow)

    objective = cp.Maximize(sum(x[(i, j)] * assets[i][1] for i, j in x))

    # solve
    prob = cp.Problem(objective, constraints)
    prob.solve()

    print(f"status: {prob.status}")
    print(f"total trade value: {prob.value:.2f}")

    for (i, j), var in x.items():
        if var.value > 1e-6:
            print(f"  {assets[i][0]} -> {assets[j][0]}: {var.value:.6f}")


if __name__ == "__main__":
    main()
