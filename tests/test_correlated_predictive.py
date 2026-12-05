"""Correlated innovations: true prediction and finite-sample bias are distinct."""

import numpy as np
import pytest
from scipy import stats

from quantlab.evaluation.calibration import estimate_slope
from quantlab.evaluation.oracle import export_observations
from quantlab.reproducibility.config import CorrelatedPredictiveConfig
from quantlab.simulation import generate


def correlated_cfg(**kw):
    p = dict(
        n_periods=500,
        n_assets=1,
        n_signals=2,
        predictor_persistence=0.98,
        innovation_correlation=-0.9,
        return_volatility=0.01,
        signal_coefficient=0.001,
    )
    p.update(kw)
    return CorrelatedPredictiveConfig(**p)


def test_correlated_exact_reference_and_prefix():
    cfg = correlated_cfg()
    m = generate(cfg, 561)
    b = generate(cfg, 561)
    short = generate(cfg.model_copy(update={"n_periods": 300}), 561)
    assert m.content_hashes() == b.content_hashes()
    np.testing.assert_array_equal(m.returns[:300], short.returns)
    np.testing.assert_array_equal(m.signals[:300], short.signals)
    rng = [np.random.Generator(np.random.PCG64(c)) for c in np.random.SeedSequence(561).spawn(4)]
    previous = rng[0].standard_normal((1, 2))[0, 0]
    g = rng[2].standard_normal((500, 1, 2))[:, 0, :]
    expected = []
    predictor = []
    for a, b in g:
        u = 0.01 * (-0.9 * a + np.sqrt(1 - 0.9**2) * b)
        expected.append(0.001 * previous + u)
        previous = 0.98 * previous + np.sqrt(1 - 0.98**2) * a
        predictor.append(previous)
    np.testing.assert_allclose(m.returns[:, 0], expected, rtol=1e-13, atol=1e-16)
    np.testing.assert_allclose(m.signals[:, 0, 0], predictor, rtol=1e-13, atol=1e-15)


def test_innovation_covariance_unit_predictor_and_null_forward_mean():
    cfg = correlated_cfg(n_periods=100_000, signal_coefficient=0.0)
    m = generate(cfg, 5123)
    u = m.oracle_state["return_innovations"][:, 0]
    v = m.oracle_state["predictor_innovations"][:, 0]
    sv = np.sqrt(1 - cfg.predictor_persistence**2)
    cov = cfg.innovation_correlation * cfg.return_volatility * sv
    se = np.sqrt((cfg.return_volatility**2 * sv**2 + cov**2) / len(u))
    assert abs(np.mean(u * v) - cov) < 7 * se
    phi = cfg.predictor_persistence
    x = m.signals[:, 0, 0]
    assert abs(np.var(x) - 1) < 7 * np.sqrt(2 * (1 + phi**2) / (1 - phi**2) / len(x))
    a, b = m.predictive_pairs(0)
    assert abs(stats.pearsonr(a[:, 0], b[:, 0]).statistic) < 7 / np.sqrt(len(a))
    assert m.ground_truth["null_mean_under_F_t"]


def test_exact_bias_decomposition_independent_ols():
    cfg = correlated_cfg()
    data = export_observations(generate(cfg, 341))
    x, y = data.predictive_pairs(0)
    xa, xnext = data.signal_successors(0)
    np.testing.assert_array_equal(x, xa)
    x = x[:, 0]
    y = y[:, 0]
    xnext = xnext[:, 0]
    b = estimate_slope(x, y).slope
    phihat = stats.linregress(x, xnext).slope
    lam = (
        cfg.innovation_correlation
        * cfg.return_volatility
        / np.sqrt(1 - cfg.predictor_persistence**2)
    )
    e = (
        y
        - cfg.mean_return
        - cfg.signal_coefficient * x
        - lam * (xnext - cfg.predictor_persistence * x)
    )
    eslope = np.linalg.lstsq(np.column_stack([np.ones(len(x)), x]), e, rcond=None)[0][1]
    assert (
        abs(b - cfg.signal_coefficient - lam * (phihat - cfg.predictor_persistence) - eslope)
        < 1e-12
    )


@pytest.mark.parametrize(
    "kw",
    [
        {"predictor_persistence": 1},
        {"innovation_correlation": 1.1},
        {"return_volatility": 0},
        {"n_periods": 1_000_000, "n_assets": 5000, "n_signals": 1000},
    ],
)
def test_correlated_validation(kw):
    with pytest.raises(ValueError):
        correlated_cfg(**kw)
