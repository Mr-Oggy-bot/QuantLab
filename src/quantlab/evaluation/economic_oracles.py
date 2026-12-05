"""Analytical abstract signal-rule costs; not a feasibility/profitability claim."""

import math

import numpy as np

from quantlab.execution.costs import CostConditions


def conditions_from_market(market):
    state = market.oracle_state
    return CostConditions(
        np.arange(market.n_periods),
        state["fixed_fee_currency"],
        state["proportional_rate"],
        state["full_spread"],
        state["volatility_rate"],
        market.ground_truth["execution_delay"],
    )


def normal_absolute_product(correlation):
    if not -1 <= correlation <= 1:
        raise ValueError("invalid Gaussian correlation")
    return 2 / math.pi * (math.sqrt(1 - correlation**2) + correlation * math.asin(correlation))


def expected_signal_rule_economics(cfg, notional_scale=1.0, fill_time=None):
    if not math.isfinite(notional_scale) or notional_scale <= 0:
        raise ValueError("positive finite currency scale required")
    base = cfg.underlying
    phi = base.signal_persistence
    rho = base.signal_ic if base.planted_signal_index == 0 else 0.0
    sigma = base.volatility
    delay = cfg.execution_delay
    gross = notional_scale * sigma * rho * phi**delay
    if cfg.liquidity_change_at is not None and fill_time is None:
        return dict(
            status="unresolved",
            gross_currency=gross,
            net_currency=None,
            reason="fill timestamp needed for liquidity regime",
        )
    if cfg.volatility_cost_coefficient and (base.innovation != "gaussian" or base.mean_return != 0):
        return dict(
            status="unresolved",
            gross_currency=gross,
            net_currency=None,
            reason="folded product law not established for this return law/mean",
        )
    level = (
        cfg.post_change_multiplier
        if cfg.liquidity_change_at is not None and fill_time >= cfg.liquidity_change_at
        else 1.0
    )
    sd_delta = math.sqrt(2 * (1 - phi))
    mean_turnover = sd_delta * math.sqrt(2 / math.pi)
    correlation = rho * (phi ** abs(delay - 1) - phi**delay) / sd_delta
    vol_product = (
        sd_delta * sigma * normal_absolute_product(correlation)
        if cfg.volatility_cost_coefficient
        else 0.0
    )
    expected_cost = cfg.fixed_fee_currency + notional_scale * (
        (cfg.proportional_rate + cfg.full_spread_mean * level / 2) * mean_turnover
        + cfg.volatility_cost_coefficient * vol_product
    )
    return dict(
        status="analytically_established",
        gross_currency=gross,
        expected_cost_currency=expected_cost,
        net_currency=gross - expected_cost,
        rule=(
            "unconstrained stationary asset0 notional = scale*signal; "
            "zero-excess benchmark; opening boundary excluded"
        ),
    )
