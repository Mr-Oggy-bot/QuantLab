"""Classify synthetic economic outcomes using the same instruction path and declared costs."""

from dataclasses import dataclass

from quantlab.backtest.contracts import ExecutionConditions
from quantlab.backtest.engine import BacktestEngine
from quantlab.backtest.intents import NoOrder
from quantlab.integration.timing import require_execution_horizon


@dataclass(frozen=True, slots=True)
class EconomicEdge:
    gross_minus_cash: float
    net_minus_cash: float
    fees: float
    implicit_costs: float
    cost_provenance: dict[str, str]
    timing_class: str


def run_economic_comparison(panel, strategy, config, conditions, horizon):
    timing = require_execution_horizon(horizon, config)
    if timing != "delayed_close_simulation" or not conditions.provenance:
        raise ValueError("economic evidence requires matched delayed fills and declared costs")
    net = BacktestEngine(panel, conditions, config).run_intents(strategy)
    orders = {
        row.period: row.allocation.requested if row.allocation is not None else NoOrder(row.reason)
        for row in net.instructions
    }
    if any(row.instruction not in {"NoOrder", "TargetAllocation"} for row in net.instructions):
        raise ValueError(
            "paired economic comparison requires allocation or abstention instructions"
        )

    class FrozenInstructions:
        name = "cost-free matched instruction path"

        def decide(self, view):
            return orders[view.period]

    # Keep non-cost execution limits fixed across both paths.
    no_cost = ExecutionConditions.constant(panel.n_periods, panel.n_assets)
    no_cost = ExecutionConditions(
        no_cost.fixed_fee,
        no_cost.proportional_rate,
        no_cost.half_spread_rate,
        no_cost.volatility_rate,
        no_cost.impact_coefficient,
        conditions.liquidity_notional,
        {"source": "matched zero-cost counterfactual"},
    )
    gross = BacktestEngine(panel, no_cost, config).run_intents(FrozenInstructions())
    edge = EconomicEdge(
        float(gross.nav[-1] / config.initial_cash - 1),
        float(net.nav[-1] / config.initial_cash - 1),
        float(net.fees.sum()),
        float(net.implicit_costs.sum()),
        dict(conditions.provenance),
        timing,
    )
    return net, edge
