"""Independent bills, units, timing and controlled liquidity moments."""

import numpy as np
import pytest
from scipy import integrate, stats

from quantlab.evaluation.economic_oracles import (
    conditions_from_market,
    expected_signal_rule_economics,
    normal_absolute_product,
)
from quantlab.evaluation.hypotheses import resolve_truth
from quantlab.evaluation.truth import Category
from quantlab.execution.costs import CostConditions, cost_for_orders
from quantlab.reproducibility.config import CostLiquidityConfig, PlantedSignalConfig
from quantlab.simulation import generate


def cost_cfg(underlying_updates=None, **kw):
    params = dict(
        n_periods=500,
        n_assets=1,
        n_signals=2,
        volatility=0.01,
        signal_ic=0.1,
        signal_persistence=0.5,
    )
    params.update(underlying_updates or {})
    args = dict(
        underlying=PlantedSignalConfig(**params),
        fixed_fee_currency=0.00001,
        proportional_rate=0.0001,
        full_spread_mean=0.0002,
        volatility_cost_coefficient=0.01,
    )
    args.update(kw)
    return CostLiquidityConfig(**args)


def test_exact_currency_bills_sign_scaling_and_zero_orders():
    shape = (6, 2)
    c = CostConditions(
        np.arange(6),
        np.full(shape, 0.25),
        np.full(shape, 0.001),
        np.full(shape, 0.002),
        np.full(shape, 0.0005),
        1,
    )
    times = np.array([0, 2])
    orders = np.array([[100.0, -200.0], [0.0, 50.0]])
    receipt = cost_for_orders(c, times, orders)
    np.testing.assert_allclose(receipt.total_currency, [[0.5, 0.75], [0.0, 0.375]], atol=1e-12)
    np.testing.assert_array_equal(receipt.fill_times, [1, 3])
    np.testing.assert_array_equal(receipt.first_return_available_at, [2, 4])
    np.testing.assert_array_equal(
        cost_for_orders(c, times, -orders).total_currency, receipt.total_currency
    )
    doubled = cost_for_orders(c, times, 2 * orders)
    np.testing.assert_allclose(
        doubled.total_currency - receipt.fixed_currency,
        2 * (receipt.total_currency - receipt.fixed_currency),
    )
    assert np.all(receipt.total_currency >= 0)
    with pytest.raises(ValueError, match="future"):
        c.quote_at(3, as_of=2)
    with pytest.raises(ValueError, match="fill"):
        cost_for_orders(c, np.array([5]), np.ones((1, 2)))
    with pytest.raises(ValueError):
        CostConditions(
            np.arange(6), np.full(shape, -1.0), np.zeros(shape), np.zeros(shape), np.zeros(shape)
        )


def test_liquidity_prefix_underlying_identity_independent_recursion():
    cfg = cost_cfg(
        dict(n_assets=2, n_signals=3),
        spread_innovation_std=0.2,
        liquidity_change_at=400,
        post_change_multiplier=3,
    )
    m = generate(cfg, 813)
    base = generate(cfg.underlying, 813)
    again = generate(cfg, 813)
    assert m.content_hashes() == base.content_hashes() == again.content_hashes()
    shortcfg = cfg.model_copy(
        update={"underlying": cfg.underlying.model_copy(update={"n_periods": 300})}
    )
    short = generate(shortcfg, 813)
    np.testing.assert_array_equal(m.returns[:300], short.returns)
    np.testing.assert_array_equal(
        m.oracle_state["full_spread"][:300], short.oracle_state["full_spread"]
    )
    rng = [np.random.Generator(np.random.PCG64(c)) for c in np.random.SeedSequence(813).spawn(6)]
    v = cfg.spread_innovation_std**2 / (1 - cfg.spread_persistence**2)
    previous = np.sqrt(v) * rng[4].standard_normal(2)
    noise = rng[5].standard_normal((500, 2))
    expected = []
    for t in range(500):
        previous = cfg.spread_persistence * previous + cfg.spread_innovation_std * noise[t]
        expected.append(cfg.full_spread_mean * (3 if t >= 400 else 1) * np.exp(previous - v / 2))
    np.testing.assert_allclose(m.oracle_state["full_spread"], expected, rtol=1e-13, atol=1e-16)
    assert np.all(conditions_from_market(m).volatility_rate >= 0)


def test_liquidity_regime_mean_calibration():
    cfg = cost_cfg(
        dict(n_periods=80_000, n_signals=1),
        spread_innovation_std=0.2,
        liquidity_change_at=40000,
        post_change_multiplier=3,
    )
    m = generate(cfg, 6170)
    spread = m.oracle_state["full_spread"][:, 0]
    v = cfg.spread_innovation_std**2 / (1 - cfg.spread_persistence**2)
    for values, level in ((spread[:40000], 1), (spread[40000:], 3)):
        expected = cfg.full_spread_mean * level
        se = expected * np.sqrt(
            np.expm1(v)
            * (1 + 2 * cfg.spread_persistence / (1 - cfg.spread_persistence))
            / len(values)
        )
        assert abs(values.mean() - expected) < 7 * se


@pytest.mark.parametrize("correlation", [-0.8, 0.0, 0.5])
def test_folded_gaussian_product_independent_integration(correlation):
    sd = np.sqrt(1 - correlation**2)

    def integrand(x):
        mu = correlation * x
        folded = sd * np.sqrt(2 / np.pi) * np.exp(-mu * mu / (2 * sd * sd)) + mu * (
            2 * stats.norm.cdf(mu / sd) - 1
        )
        return 2 * x * folded * stats.norm.pdf(x)

    reference, error = integrate.quad(integrand, 0, np.inf, epsabs=1e-11, epsrel=1e-11)
    assert abs(normal_absolute_product(correlation) - reference) < 1e-10 + 5 * error


def test_statistical_gross_and_net_truth_are_distinct():
    cfg = cost_cfg(
        dict(signal_ic=0.02),
        fixed_fee_currency=0,
        proportional_rate=0.001,
        full_spread_mean=0,
        volatility_cost_coefficient=0,
    )
    rule = dict(rule="unconstrained_asset0_signal", benchmark="zero_excess")
    assert resolve_truth(cfg, "signal_0").holds
    assert resolve_truth(cfg, "linear_signal_rule", Category.GROSS, **rule).holds
    assert resolve_truth(cfg, "linear_signal_rule", Category.NET, **rule).holds is False
    unknown = cost_cfg(dict(innovation="student_t", student_t_df=6))
    assert expected_signal_rule_economics(unknown)["status"] == "unresolved"
    junk = cost_cfg(dict(planted_signal_index=1))
    assert expected_signal_rule_economics(junk)["gross_currency"] == 0


@pytest.mark.parametrize(
    "kw",
    [
        {"fixed_fee_currency": -1},
        {"execution_delay": -1},
        {"proportional_rate": float("nan")},
        {"spread_persistence": 1},
        {"post_change_multiplier": 0},
    ],
)
def test_cost_validation(kw):
    with pytest.raises(ValueError):
        cost_cfg(**kw)
