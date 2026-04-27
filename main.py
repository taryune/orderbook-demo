import cvxpy as cp


def main():
    price_usd = 1.0
    price_eth = 3001
    supply_usd = 10000
    supply_eth = 10

    rate_usd_to_eth = price_usd / price_eth
    rate_eth_to_usd = price_eth / price_usd

    x1 = cp.Variable(nonneg=True)
    x2 = cp.Variable(nonneg=True)

    # max(x1*price_usd+x2*price_eth)
    constraints = [
        x1 <= supply_usd,  # supply limit on USD→ETH
        x2 <= supply_eth,  # supply limit on ETH→USD
        x2 * rate_eth_to_usd >= x1,  # USD balance: incoming ≥ outgoing
        x1 * rate_usd_to_eth >= x2,  # ETH balance: incoming ≥ outgoing
    ]
    objective = cp.Maximize(x1 * price_usd + x2 * price_eth)

    # solve
    prob = cp.Problem(objective, constraints)
    prob.solve()

    print(f"status: {prob.status}")
    print(f"x1 = {x1.value:.4f} USD")
    print(f"x2 = {x2.value:.4f} ETH")
    print(f"total trade value: {prob.value:.2f}")


if __name__ == "__main__":
    main()
