"""Independent change-point timing, parameter paths and degradation experiments."""

import numpy as np
import pytest

from quantlab.evaluation.oracle import export_observations
from quantlab.reproducibility.config import StructuralBreakConfig
from quantlab.simulation import generate


def phase(coefficient=0.0, innovation="gaussian"):
    result = dict(
        loadings=((1.0,),),
        factor_covariance=((0.00005,),),
        idiosyncratic_volatility=(np.sqrt(0.00005),),
        means=(0.0,),
        signal_coefficients=(coefficient,),
    )
    if innovation == "student_t":
        result.update(innovation=innovation, student_t_df=6.0)
    return result


def break_cfg(**kw):
    args = dict(
        n_periods=300,
        n_assets=1,
        n_signals=2,
        initial=phase(0.002),
        breaks=[dict(at=100, transition_periods=20, target=phase(0.0, "student_t"))],
    )
    args.update(kw)
    return StructuralBreakConfig(**args)


@pytest.mark.parametrize("width", [0, 5])
def test_break_independent_scalar_reference_and_prefix(width):
    initial = phase(0.002)
    target = phase(-0.001, "student_t")
    target.update(
        loadings=((0.5,),),
        factor_covariance=((0.0002,),),
        idiosyncratic_volatility=(0.015,),
        means=(0.001,),
    )
    cfg = break_cfg(
        n_periods=30,
        initial=initial,
        breaks=[dict(at=10, transition_periods=width, target=target)],
        signal_persistence=0.5,
    )
    actual = generate(cfg, 531)
    again = generate(cfg, 531)
    assert actual.content_hashes() == again.content_hashes()
    shorter = generate(cfg.model_copy(update={"n_periods": 15}), 531)
    np.testing.assert_array_equal(actual.returns[:15], shorter.returns)
    np.testing.assert_array_equal(actual.signals[:15], shorter.signals)
    rng = [np.random.Generator(np.random.PCG64(c)) for c in np.random.SeedSequence(531).spawn(5)]
    prev = rng[0].standard_normal((1, 2))
    u = rng[1].standard_normal((30, 1, 2))
    raw = rng[2].standard_normal((30, 2))
    law_uniform = rng[4].random(30)
    mixing = rng[3].chisquare(np.full(30, 6.0))
    expected = []
    for t in range(30):
        a = float(t >= 10) if width == 0 else np.clip((t - 10 + 1) / width, 0, 1)
        B = (1 - a) + a * 0.5
        Q = (1 - a) * 0.00005 + a * 0.0002
        d = (1 - a) * np.sqrt(0.00005) + a * 0.015
        mu = a * 0.001
        c = (1 - a) * 0.002 + a * (-0.001)
        scale = np.sqrt(4 / mixing[t]) if law_uniform[t] < a else 1.0
        expected.append(mu + (B * np.sqrt(Q) * raw[t, 0] + d * raw[t, 1]) * scale + c * prev[0, 0])
        prev = 0.5 * prev + np.sqrt(0.75) * u[t]
    np.testing.assert_allclose(actual.returns[:, 0], expected, rtol=1e-13, atol=1e-16)
    assert not hasattr(export_observations(actual), "breakpoints")


def test_future_break_does_not_alter_past():
    cfg = break_cfg(n_periods=300)
    full = generate(cfg, 741)
    short = generate(cfg.model_copy(update={"n_periods": 80}), 741)
    np.testing.assert_array_equal(full.returns[:80], short.returns)
    changed = break_cfg(
        n_periods=300,
        breaks=[dict(at=200, transition_periods=0, target=phase(-0.004, "student_t"))],
    )
    np.testing.assert_array_equal(full.returns[:100], generate(changed, 741).returns[:100])


def test_gradual_loadings_correlation_volatility_distribution_paths():
    initial = dict(
        loadings=((1.0, 0.2), (0.4, 1.1)),
        factor_covariance=((0.0001, 0.00002), (0.00002, 0.0002)),
        idiosyncratic_volatility=(0.005, 0.01),
        means=(0.0, 0.0),
        signal_coefficients=(0.002, 0.001),
    )
    target = dict(
        loadings=((-0.5, 1.2), (1.0, -0.1)),
        factor_covariance=((0.0004, 0.00002), (0.00002, 0.0001)),
        idiosyncratic_volatility=(0.015, 0.008),
        means=(0.001, -0.001),
        signal_coefficients=(0.0, -0.002),
        innovation="student_t",
        student_t_df=6.0,
    )
    cfg = break_cfg(
        n_periods=40_000,
        n_assets=2,
        initial=initial,
        breaks=[dict(at=10000, transition_periods=5000, target=target)],
    )
    m = generate(cfg, 5713)
    times = np.arange(cfg.n_periods)
    a = np.clip((times - 10000 + 1) / 5000, 0, 1)
    B = (1 - a[:, None, None]) * np.array(initial["loadings"]) + a[:, None, None] * np.array(
        target["loadings"]
    )
    Q = (1 - a[:, None, None]) * np.array(initial["factor_covariance"]) + a[
        :, None, None
    ] * np.array(target["factor_covariance"])
    d = (1 - a[:, None]) * np.array(initial["idiosyncratic_volatility"]) + a[:, None] * np.array(
        target["idiosyncratic_volatility"]
    )
    expected = np.zeros((len(a), 2, 2))
    for i in range(2):
        for j in range(2):
            for k in range(2):
                for ell in range(2):
                    expected[:, i, j] += B[:, i, k] * Q[:, k, ell] * B[:, j, ell]
            if i == j:
                expected[:, i, j] += d[:, i] ** 2
    np.testing.assert_allclose(
        m.oracle_state["conditional_covariance"], expected, rtol=1e-13, atol=1e-18
    )
    gamma = 1 + a
    np.testing.assert_allclose(m.oracle_state["fourth_multiplier"], gamma, rtol=1e-13)
    x, y = m.predictive_pairs(0)
    means = (1 - a[:, None]) * np.array(initial["means"]) + a[:, None] * np.array(target["means"])
    coefficients = (1 - a[:, None]) * np.array(initial["signal_coefficients"]) + a[
        :, None
    ] * np.array(target["signal_coefficients"])
    residual = y - means[1:] - coefficients[1:] * x
    expected = expected[1:]
    gamma = gamma[1:]
    products = np.einsum("ti,tj->tij", residual, residual).mean(axis=0)
    product_variance = (
        gamma[:, None, None]
        * np.einsum(
            "ti,tj->tij",
            np.diagonal(expected, axis1=1, axis2=2),
            np.diagonal(expected, axis1=1, axis2=2),
        )
        + (2 * gamma[:, None, None] - 1) * expected**2
    )
    se = np.sqrt(product_variance.sum(axis=0)) / len(residual)
    assert np.all(np.abs(products - expected.mean(axis=0)) < 7 * se)


def test_post_break_signal_rule_degradation():
    cfg = break_cfg(
        n_periods=40_000, breaks=[dict(at=20_000, transition_periods=0, target=phase(0.0))]
    )
    m = generate(cfg, 5193)
    x, y = m.predictive_pairs(0)
    target_times = export_observations(m).return_available[1:]
    pnl = (x * y)[:, 0]
    before = target_times < 20_000
    after = ~before
    se_before = np.sqrt((0.0001 + 2 * 0.002**2) / before.sum())
    se_after = np.sqrt(0.0001 / after.sum())
    assert abs(pnl[before].mean() - 0.002) < 7 * se_before
    assert abs(pnl[after].mean()) < 7 * se_after
    assert pnl[before].mean() - pnl[after].mean() > 7 * np.sqrt(se_before**2 + se_after**2)


@pytest.mark.parametrize(
    "kw",
    [
        {
            "breaks": [
                dict(at=100, transition_periods=30, target=phase()),
                dict(at=120, target=phase()),
            ]
        },
        {"breaks": [dict(at=100, target={**phase(), "factor_covariance": ((-0.1,),)})]},
        {"breaks": [dict(at=0, target=phase())]},
        {"n_periods": 1_000_000, "n_assets": 1, "n_signals": 1000},
    ],
)
def test_break_validation(kw):
    with pytest.raises(ValueError):
        break_cfg(**kw)
