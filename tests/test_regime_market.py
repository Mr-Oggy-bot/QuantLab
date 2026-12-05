"""Hidden-state transition/covariance oracles and causal forward filtering."""

import numpy as np
import pytest

from quantlab.evaluation.oracle import export_observations
from quantlab.evaluation.regime_filter import forward_probabilities, predictive_mean_variance
from quantlab.observations import Observations
from quantlab.reproducibility.config import RegimeMarketConfig
from quantlab.simulation import generate


def regime_cfg(**kw):
    params = dict(
        n_periods=500,
        n_assets=1,
        n_signals=2,
        transition=((0.95, 0.05), (0.1, 0.9)),
        initial_probabilities=(2 / 3, 1 / 3),
        regime_means=((0.0,), (0.0,)),
        regime_covariances=(((0.0001,),), ((0.0004,),)),
        signal_coefficients=((0.0,), (0.0,)),
    )
    params.update(kw)
    return RegimeMarketConfig(**params)


def test_regime_exact_reference_determinism_prefix():
    cfg = regime_cfg(signal_coefficients=((0.001,), (-0.002,)), signal_decay=0.9)
    a = generate(cfg, 441)
    b = generate(cfg, 441)
    short = generate(cfg.model_copy(update={"n_periods": 300}), 441)
    assert a.content_hashes() == b.content_hashes()
    np.testing.assert_array_equal(a.returns[:300], short.returns)
    np.testing.assert_array_equal(a.signals[:300], short.signals)
    rng = [np.random.Generator(np.random.PCG64(c)) for c in np.random.SeedSequence(441).spawn(4)]
    pre = rng[0].standard_normal((1, 2))
    u = rng[1].standard_normal((500, 1, 2))
    z = rng[2].standard_normal((500, 1))[:, 0]
    uniform = rng[3].random(500)
    state = 0 if uniform[0] < 2 / 3 else 1
    age = 0
    signals = []
    expected = []
    states = []
    for t in range(500):
        if t:
            newstate = 0 if uniform[t] < cfg.transition[state][0] else 1
            age = age + 1 if newstate == state else 0
            state = newstate
        value = cfg.regime_means[state][0] + np.sqrt(cfg.regime_covariances[state][0][0]) * z[t]
        if t:
            value += cfg.signal_coefficients[state][0] * cfg.signal_decay**age * signals[-1][0, 0]
        expected.append(value)
        states.append(state)
        pre = cfg.signal_persistence * pre + np.sqrt(1 - cfg.signal_persistence**2) * u[t]
        signals.append(pre.copy())
    np.testing.assert_allclose(a.returns[:, 0], expected, rtol=1e-13, atol=1e-16)
    np.testing.assert_array_equal(a.oracle_state["regimes"], states)
    assert not hasattr(export_observations(a), "regimes")


def test_regime_transition_counts_occupancy_and_covariance():
    cfg = regime_cfg(n_periods=100_000)
    m = generate(cfg, 532)
    states = m.oracle_state["regimes"]
    for j in range(2):
        origin = states[:-1] == j
        n = origin.sum()
        for k in range(2):
            count = np.sum(origin & (states[1:] == k))
            p = cfg.transition[j][k]
            assert abs(count - n * p) < 7 * np.sqrt(n * p * (1 - p)) + 49 / 3
        y = m.returns[states == j, 0]
        variance = cfg.regime_covariances[j][0][0]
        assert abs(y.mean()) < 7 * np.sqrt(variance / len(y))
        assert abs(y.var(ddof=1) - variance) < 7 * variance * np.sqrt(2 / (len(y) - 1))
    pi = 2 / 3
    lam = 0.85
    assert abs(np.mean(states == 0) - pi) < 7 * np.sqrt(
        pi * (1 - pi) * (1 + lam) / (1 - lam) / len(states)
    )
    np.testing.assert_allclose(
        m.ground_truth["stationary_distribution"], [2 / 3, 1 / 3], rtol=1e-13
    )


@pytest.mark.parametrize(
    "coefficients",
    [((0.001,), (0.001,)), ((0.001,), (0.0,)), ((0.001,), (-0.001,)), ((0.0,), (0.0,))],
)
def test_regime_predictive_patterns_and_covariance_residuals(coefficients):
    cfg = regime_cfg(n_periods=30_000, signal_coefficients=coefficients)
    m = generate(cfg, 617)
    x, y = m.predictive_pairs(0)
    states = m.oracle_state["regimes"][1:]
    effective = m.oracle_state["effective_coefficients"][1:]
    residual = y - effective * x - np.asarray(cfg.regime_means)[states]
    for j in range(2):
        values = residual[states == j, 0]
        var = cfg.regime_covariances[j][0][0]
        assert abs(values.mean()) < 7 * np.sqrt(var / len(values))
        assert abs(values.var(ddof=1) - var) < 7 * var * np.sqrt(2 / (len(values) - 1))


def test_regime_decay_and_nonunique_stationarity():
    cfg = regime_cfg(
        n_periods=30,
        transition=((1.0,),),
        initial_probabilities=(1.0,),
        regime_means=((0.0,),),
        regime_covariances=(((1e-16,),),),
        signal_coefficients=((0.01,),),
        signal_decay=0.8,
    )
    m = generate(cfg, 571)
    x, y = m.predictive_pairs(0)
    expected = 0.01 * 0.8 ** np.arange(1, 30)[:, None] * x
    assert np.max(np.abs(y - expected)) < 7e-8
    reducible = generate(
        regime_cfg(transition=((1.0, 0.0), (0.0, 1.0)), initial_probabilities=(0.5, 0.5)), 99
    )
    assert reducible.ground_truth["stationary_distribution"] is None
    assert reducible.ground_truth["stationary_distribution_status"] == "unresolved_nonunique"


def test_forward_oracle_scalar_bayes_and_prefix():
    cfg = regime_cfg(
        n_periods=200, regime_means=((-0.002,), (0.002,)), signal_coefficients=((0.001,), (-0.001,))
    )
    m = generate(cfg, 516)
    data = export_observations(m)
    args = (
        cfg.transition,
        cfg.initial_probabilities,
        cfg.regime_means,
        cfg.regime_covariances,
        cfg.signal_coefficients,
    )
    posterior = forward_probabilities(data, *args)
    manual = []
    p = np.asarray(cfg.initial_probabilities)
    for t in range(200):
        if t:
            p = p @ np.asarray(cfg.transition)
        signal = 0 if t == 0 else data.signals[t - 1, 0, 0]
        likelihood = []
        for j in range(2):
            mu = cfg.regime_means[j][0] + cfg.signal_coefficients[j][0] * signal
            v = cfg.regime_covariances[j][0][0]
            likelihood.append(
                np.exp(-0.5 * (data.returns[t, 0] - mu) ** 2 / v) / np.sqrt(2 * np.pi * v)
            )
        p = p * np.asarray(likelihood)
        p /= p.sum()
        manual.append(p.copy())
    np.testing.assert_allclose(posterior, manual, rtol=1e-13, atol=1e-15)
    short = Observations(data.returns[:100], data.signals[:100], np.arange(100), np.arange(100))
    np.testing.assert_array_equal(posterior[:100], forward_probabilities(short, *args))
    mean, cov = predictive_mean_variance(
        data,
        posterior,
        cfg.transition,
        cfg.regime_means,
        cfg.regime_covariances,
        cfg.signal_coefficients,
    )
    q = posterior @ np.asarray(cfg.transition)
    expected = (q @ np.asarray(cfg.regime_means)) + (
        q @ np.asarray(cfg.signal_coefficients)
    ) * data.signals[:, :, 0]
    np.testing.assert_allclose(mean, expected, rtol=1e-13, atol=1e-16)
    assert np.all(cov[:, 0, 0] > 0)
    with pytest.raises(NotImplementedError, match="unresolved"):
        forward_probabilities(data, *args, signal_decay=0.9)


def test_opposite_signs_cancel_marginal_but_filtered_history_has_information():
    cfg = regime_cfg(
        n_periods=1000,
        transition=((0.95, 0.05), (0.05, 0.95)),
        initial_probabilities=(0.5, 0.5),
        signal_coefficients=((0.01,), (-0.01,)),
    )
    m = generate(cfg, 5121)
    assert abs(m.ground_truth["stationary_limit_marginal_signal_slope"][0]) < 1e-15
    data = export_observations(m)
    post = forward_probabilities(
        data,
        cfg.transition,
        cfg.initial_probabilities,
        cfg.regime_means,
        cfg.regime_covariances,
        cfg.signal_coefficients,
    )
    slope = (post @ np.asarray(cfg.transition)) @ np.asarray(cfg.signal_coefficients)
    assert np.std(slope) > 0.001


@pytest.mark.parametrize(
    "kw",
    [
        {"transition": ((0.9, 0.2), (0.1, 0.9))},
        {"initial_probabilities": (0.8, 0.8)},
        {"regime_covariances": (((-1.0,),), ((0.01,),))},
        {"signal_decay": 1.1},
        {"signal_coefficients": ((float("nan"),), (0.0,))},
    ],
)
def test_regime_validation(kw):
    with pytest.raises(ValueError):
        regime_cfg(**kw)


def test_regime_cross_asset_covariance_and_expected_durations():
    cov = (((0.0001, 0.00004), (0.00004, 0.0004)), ((0.0004, -0.00005), (-0.00005, 0.000225)))
    cfg = regime_cfg(
        n_periods=60_000,
        n_assets=2,
        regime_means=((0.0, 0.0), (0.0, 0.0)),
        signal_coefficients=((0.0, 0.0), (0.0, 0.0)),
        regime_covariances=cov,
    )
    m = generate(cfg, 6174)
    states = m.oracle_state["regimes"]
    for j in range(2):
        y = m.returns[states == j]
        expected = np.array(cov[j])
        se = np.sqrt((np.outer(np.diag(expected), np.diag(expected)) + expected**2) / (len(y) - 1))
        assert np.all(np.abs(np.cov(y, rowvar=False) - expected) < 7 * se)
    boundaries = np.r_[0, np.flatnonzero(states[1:] != states[:-1]) + 1, len(states)]
    lengths = np.diff(boundaries)[1:-1]
    labels = states[boundaries[:-1]][1:-1]
    for j in range(2):
        values = lengths[labels == j]
        p = cfg.transition[j][j]
        expected = 1 / (1 - p)
        assert abs(values.mean() - expected) < 7 * np.sqrt(
            p / (1 - p) ** 2 / len(values)
        ) + expected / len(values)
