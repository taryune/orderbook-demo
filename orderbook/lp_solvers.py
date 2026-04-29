"""LP solver implementations.

Each function satisfies the LPSolver protocol:
    (orderbooks, prices) -> Volumes

Implementations:
    solve_lp_naive  — full supply, no balancing (mock)
    solve_lp_cvxpy  — balanced volumes via cvxpy linear program
"""

from __future__ import annotations

from collections import defaultdict

import cvxpy as cp

from orderbook.types import Orderbook, Pair, Price, Volumes
from orderbook.orderbook import exchange_rate, supply_at_rate


def solve_lp_naive(
    orderbooks: tuple[Orderbook, ...],
    prices: tuple[Price, ...],
) -> Volumes:
    """Naive mock: for each book, trade the full available supply.

    Computes exchange_rate from prices, then returns supply_at_rate
    for each orderbook. This is a useful baseline to see the pipeline
    shape, but it will NOT balance inflows/outflows across assets.

    Balance violations will be caught by validation.validate().
    """
    volumes: Volumes = {}
    for book in orderbooks:
        rate = exchange_rate(prices, book.sell, book.buy)
        vol = supply_at_rate(book, rate)
        volumes[(book.sell, book.buy)] = vol
    return volumes


def solve_lp_cvxpy(
    orderbooks: tuple[Orderbook, ...],
    prices: tuple[Price, ...],
) -> Volumes:
    """Find balanced trade volumes via a cvxpy linear program.

    Given fixed prices, maximize total trade value subject to:
      1. Supply bounds: volume per book <= available supply at the rate.
      2. Asset balance:  for each asset, inflow >= outflow.

    Variables:
        x[(sell, buy)] >= 0   for each orderbook   (in sell-asset units)

    Constraints:
        x[(s,b)] <= supply_at_rate(book, prices[s]/prices[b])
        For each asset i:
            sum(x[(j,i)] * prices[j]/prices[i] for all j)   # inflow
            >= sum(x[(i,j)] for all j)                       # outflow

    Objective:
        Maximize sum(x[(s,b)] * prices[s] for all (s,b))
        (total trade value in numeraire)
    """
    if not orderbooks:
        return {}

    # ── Variables ───────────────────────────────────────────────────
    pairs: list[Pair] = []
    x: dict[Pair, cp.Variable] = {}
    supply_bounds: dict[Pair, float] = {}

    for book in orderbooks:
        pair = (book.sell, book.buy)
        pairs.append(pair)
        x[pair] = cp.Variable(nonneg=True)
        rate = exchange_rate(prices, book.sell, book.buy)
        supply_bounds[pair] = supply_at_rate(book, rate)

    # ── Constraints ─────────────────────────────────────────────────
    constraints: list[cp.Constraint] = []

    # 1. Supply bound per book
    for pair in pairs:
        constraints.append(x[pair] <= supply_bounds[pair])

    # 2. Asset balance: inflow >= outflow for each asset
    #    Discover all asset indices that appear in the orderbooks.
    all_assets: set[int] = set()
    for s, b in pairs:
        all_assets.add(s)
        all_assets.add(b)

    #    Build inflow/outflow expressions per asset.
    outflow_expr: dict[int, list[cp.Expression]] = defaultdict(list)
    inflow_expr: dict[int, list[cp.Expression]] = defaultdict(list)

    for pair in pairs:
        s, b = pair
        rate = exchange_rate(prices, s, b)
        outflow_expr[s].append(x[pair])
        inflow_expr[b].append(x[pair] * rate)

    for asset in all_assets:
        out_terms = outflow_expr.get(asset, [])
        in_terms = inflow_expr.get(asset, [])
        if out_terms:
            outflow = cp.sum(out_terms) if len(out_terms) > 1 else out_terms[0]
        else:
            outflow = 0.0
        if in_terms:
            inflow = cp.sum(in_terms) if len(in_terms) > 1 else in_terms[0]
        else:
            inflow = 0.0
        constraints.append(inflow >= outflow)

    # ── Objective ───────────────────────────────────────────────────
    objective = cp.Maximize(cp.sum([x[pair] * prices[pair[0]] for pair in pairs]))

    # ── Solve ───────────────────────────────────────────────────────
    prob = cp.Problem(objective, constraints)
    prob.solve()

    if prob.status not in ("optimal", "optimal_inaccurate"):
        # x=0 is always feasible, so this shouldn't happen.
        # Return zero volumes as a safe fallback.
        return {pair: 0.0 for pair in pairs}

    # ── Extract results ─────────────────────────────────────────────
    volumes: Volumes = {}
    for pair in pairs:
        val = float(x[pair].value)
        volumes[pair] = max(val, 0.0)  # clamp numerical noise

    return volumes
