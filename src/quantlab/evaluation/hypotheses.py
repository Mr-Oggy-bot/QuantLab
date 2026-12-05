"""Conservative hypothesis-specific labels; unsupported claims stay unresolved."""

import math

from quantlab.evaluation.truth import Category, Status, Truth

HYPOTHESIS_REGISTRY_VERSION = "1.1.0"


def resolve_truth(
    cfg,
    predictor,
    category=Category.MARGINAL,
    baseline=(),
    *,
    rule=None,
    benchmark=None,
    zero_costs_explicit=False,
    signal_index=1,
    notional_scale=1.0,
    fill_time=None,
):
    """Asset-0, horizon-one stationary/constant-coefficient hypotheses only.

    Dynamic structural/regime hypotheses require a time/filter contract and return
    unresolved here. Oracle mathematical specifications remain separately available.
    This deliberate abstention is not a false/null label.
    """
    category = Category(category)
    if cfg.generator == "cost_liquidity":
        if category in (Category.MARGINAL, Category.INCREMENTAL):
            return resolve_truth(
                cfg.underlying, predictor, category, baseline, signal_index=signal_index
            )
        if (
            predictor == "linear_signal_rule"
            and rule == "unconstrained_asset0_signal"
            and benchmark == "zero_excess"
        ):
            from quantlab.evaluation.economic_oracles import expected_signal_rule_economics

            result = expected_signal_rule_economics(cfg, notional_scale, fill_time)
            value = (
                result["gross_currency"] if category == Category.GROSS else result["net_currency"]
            )
            return Truth(
                predictor,
                category,
                (predictor,),
                tuple(baseline),
                Status.ANALYTICAL if value is not None else Status.UNRESOLVED,
                value > 0 if value is not None else None,
                "Specified abstract delayed signal rule and cost functional; no real-market claim",
            )
        return Truth(
            predictor,
            category,
            (predictor,),
            tuple(baseline),
            Status.UNRESOLVED,
            None,
            "Specify rule, benchmark and execution/cost assumptions",
        )
    baseline = tuple(baseline)
    g = cfg.generator
    info = (predictor,)
    direct = None
    lag = None
    fresh = False
    if g == "null_market":
        direct = 0.0
        lag = False
        fresh = True
    elif g == "planted_signal":
        direct = cfg.volatility * cfg.signal_ic if cfg.planted_signal_index == 0 else 0.0
        lag = cfg.signal_ic != 0 and cfg.signal_persistence != 0
        fresh = cfg.planted_signal_index == 0
    elif g == "factor_market":
        direct = cfg.signal_coefficients[0]
        lag = direct != 0 and cfg.signal_persistence != 0
        fresh = True
    elif g in ("garch_market", "stochastic_volatility"):
        direct = cfg.signal_coefficient
        lag = direct != 0 and cfg.signal_persistence != 0
        fresh = True
    elif g == "correlated_predictive":
        direct = cfg.signal_coefficient
        fresh = abs(cfg.innovation_correlation) < 1
        if direct == 0:
            lag = False
        elif cfg.predictor_persistence == 0 and cfg.innovation_correlation == 0:
            lag = False
        else:
            term = (
                direct * cfg.predictor_persistence
                + cfg.return_volatility
                * cfg.innovation_correlation
                * math.sqrt(1 - cfg.predictor_persistence**2)
            )
            bound = 32 * 2.220446049250313e-16 * (abs(direct) + cfg.return_volatility)
            if abs(term) > bound:
                lag = True
    elif g == "regime_market":
        coefficients = [row[0] for row in cfg.signal_coefficients]
        if cfg.signal_decay == 1 and all(c == coefficients[0] for c in coefficients):
            direct = coefficients[0]
            if all(row[0] == cfg.regime_means[0][0] for row in cfg.regime_means):
                lag = direct != 0 and cfg.signal_persistence != 0
                fresh = True
        elif all(c == 0 for c in coefficients):
            direct = 0.0
        if all(all(x == 0 for x in row) for row in cfg.regime_means) and all(
            c == 0 for c in coefficients
        ):
            lag = False
    elif g == "structural_break" and not cfg.breaks:
        direct = cfg.initial.signal_coefficients[0]
        lag = direct != 0 and cfg.signal_persistence != 0
        fresh = True
    elif g == "bootstrap_market":
        direct = cfg.signal_coefficient
        fresh = cfg.block_length == 1
        if fresh:
            lag = direct != 0 and cfg.signal_persistence != 0
        # Return history may retain predictive information even with direct=0.
    explanation = "Established only for the named observable information set and asset 0"
    status = Status.ANALYTICAL
    holds = None
    if category in (Category.GROSS, Category.NET):
        if (
            predictor == "linear_signal_rule"
            and rule == "unconstrained_asset0_signal"
            and benchmark == "zero_excess"
            and direct is not None
        ):
            if category == Category.GROSS or zero_costs_explicit:
                holds = direct > 0
        explanation = (
            "E[s_t r_(t+1)]=direct coefficient for specified unconstrained rule; "
            "net needs explicit costs"
        )
    elif predictor == "signal_junk":
        known = g in {
            "null_market",
            "planted_signal",
            "factor_market",
            "garch_market",
            "stochastic_volatility",
            "regime_market",
            "structural_break",
            "correlated_predictive",
            "bootstrap_market",
        }
        is_junk = known and 1 <= signal_index < cfg.n_signals
        if g == "planted_signal" and signal_index == cfg.planted_signal_index:
            is_junk = False
        holds = False if is_junk else None
        explanation = (
            "Independent regenerated Gaussian junk process; marginal conditional mean only"
        )
        if category == Category.INCREMENTAL:
            holds = None
    elif category == Category.MARGINAL:
        if predictor == "signal_0" and direct is not None:
            holds = direct != 0
        elif predictor == "return_lag":
            holds = lag
    elif (
        category == Category.INCREMENTAL
        and baseline == ("signal_0",)
        and predictor == "return_lag"
        and fresh
    ):
        holds = False
        explanation = "Current primary signal already determines the observable conditional mean"
    elif (
        category == Category.INCREMENTAL
        and baseline == ("return_lag",)
        and predictor == "signal_0"
        and fresh
        and direct is not None
    ):
        holds = direct != 0
        explanation = "Fresh nondegenerate signal innovation supplies incremental mean information"
    if holds is None:
        status = Status.UNRESOLVED
        explanation = "Unsupported dynamic/filter/economic hypothesis; no binary label assigned"
    return Truth(predictor, category, info, baseline, status, holds, explanation)
