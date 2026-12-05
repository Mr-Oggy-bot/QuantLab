"""Independent scalar recursions, moment checks, and mean-prediction separation."""

import numpy as np
import pytest
from scipy import stats

from quantlab.evaluation.calibration import estimate_slope
from quantlab.evaluation.oracle import export_observations
from quantlab.reproducibility.config import GarchMarketConfig
from quantlab.research.features import feature_target
from quantlab.simulation import generate


def garch_cfg(**kw):
    params = dict(n_periods=500, n_assets=1, n_signals=2, omega=5e-6, alpha=0.08, beta=0.87)
    params.update(kw)
    return GarchMarketConfig(**params)


@pytest.mark.parametrize("innovation", ["gaussian", "student_t"])
def test_garch_determinism_prefix_and_independent_scalar_recursion(innovation):
    cfg = garch_cfg(innovation=innovation, student_t_df=8 if innovation == "student_t" else None)
    a = generate(cfg, 829)
    b = generate(cfg, 829)
    assert a.content_hashes() == b.content_hashes()
    short = generate(
        garch_cfg(
            n_periods=300,
            innovation=innovation,
            student_t_df=8 if innovation == "student_t" else None,
        ),
        829,
    )
    np.testing.assert_array_equal(a.returns[:300], short.returns)
    np.testing.assert_array_equal(a.signals[:300], short.signals)
    assert generate(cfg, 830).content_hashes() != a.content_hashes()
    children = np.random.SeedSequence(829).spawn(4)
    z = np.random.Generator(np.random.PCG64(children[2])).standard_normal((500, 1))[:, 0]
    if innovation == "student_t":
        w = np.random.Generator(np.random.PCG64(children[3])).chisquare(8, 500)
        z *= np.sqrt(6 / w)
    variance = cfg.omega / (1 - cfg.alpha - cfg.beta)
    expected = []
    expected_h = []
    for shock in z:
        expected_h.append(variance)
        error = np.sqrt(variance) * shock
        expected.append(error)
        variance = cfg.omega + (cfg.alpha * shock**2 + cfg.beta) * variance
    np.testing.assert_allclose(a.returns[:, 0], expected, rtol=1e-13, atol=1e-16)
    np.testing.assert_allclose(
        a.oracle_state["conditional_variance"][:, 0], expected_h, rtol=1e-13, atol=1e-16
    )
    assert np.all(np.array(expected_h) > 0)


@pytest.mark.parametrize("innovation", ["gaussian", "student_t"])
def test_garch_variance_against_long_run_variance_oracle(innovation):
    cfg = garch_cfg(
        n_periods=120_000,
        innovation=innovation,
        student_t_df=8 if innovation == "student_t" else None,
    )
    m = generate(cfg, 7128)
    y = m.returns[2000:, 0]
    hbar = cfg.omega / (1 - cfg.alpha - cfg.beta)
    k = 3 if innovation == "gaussian" else 4.5
    s = cfg.alpha + cfg.beta
    q = k * cfg.alpha**2 + 2 * cfg.alpha * cfg.beta + cfg.beta**2
    eh2 = hbar * hbar * (1 - s * s) / (1 - q)
    gamma0 = k * eh2 - hbar * hbar
    gamma1 = (cfg.alpha * k + cfg.beta) * eh2 - s * hbar * hbar
    # Summing geometric covariances gives the asymptotic variance of mean(epsilon^2).
    se = np.sqrt((gamma0 + 2 * gamma1 / (1 - s)) / len(y))
    assert abs(np.mean(y * y) - hbar) < 7 * se
    assert abs(np.mean(y)) < 7 * np.sqrt(hbar / len(y))
    np.testing.assert_allclose(m.ground_truth["fourth_moment_stationary_limit"], k * eh2)


def test_garch_iid_boundary_and_infinite_fourth_labels():
    cfg = garch_cfg(alpha=0, beta=0)
    m = generate(cfg, 413)
    np.testing.assert_allclose(m.oracle_state["conditional_variance"], cfg.omega)
    heavy = generate(garch_cfg(alpha=0.3, beta=0.6, innovation="student_t", student_t_df=5), 431)
    assert not heavy.ground_truth["finite_fourth_moment"]
    assert heavy.ground_truth["fourth_moment_stationary_limit"] is None
    assert heavy.ground_truth["squared_return_acf1_stationary_limit"] is None


def test_volatility_predictability_does_not_imply_mean_prediction():
    cfg = garch_cfg(n_periods=40_000)
    m = generate(cfg, 7461)
    h = m.oracle_state["conditional_variance"]
    assert np.corrcoef(m.returns[:-1, 0] ** 2, h[1:, 0])[0, 1] > 0.1
    assert abs(stats.pearsonr(m.returns[:-1, 0], m.returns[1:, 0]).statistic) < 7 / np.sqrt(
        cfg.n_periods
    )
    data = export_observations(m)
    assert not hasattr(data, "conditional_variance") and not hasattr(data, "oracle_state")
    x, y = feature_target(data, 0)
    estimate = estimate_slope(x[:, 0], y[:, 0])
    assert abs(estimate.slope) < 7 * estimate.standard_error
    planted = generate(garch_cfg(n_periods=40_000, signal_coefficient=0.001), 7461)
    px, py = feature_target(export_observations(planted), 0)
    effect = estimate_slope(px[:, 0], py[:, 0])
    assert effect.p_value < 0.001 and abs(effect.slope - 0.001) < 7 * effect.standard_error


@pytest.mark.parametrize(
    "kw",
    [
        {"omega": 0},
        {"alpha": -0.01},
        {"alpha": 0.2, "beta": 0.8},
        {"omega": float("inf")},
        {"innovation": "student_t", "student_t_df": 4},
        {"n_periods": 1_000_000, "n_assets": 5000, "n_signals": 1000},
    ],
)
def test_garch_invalid_parameters(kw):
    with pytest.raises(ValueError):
        garch_cfg(**kw)


@pytest.mark.oracle
def test_arch_independent_same_innovations_recursion():
    # Mandatory acceptance oracle: import errors must fail, never skip silently.
    from arch.univariate import GARCH

    cfg = garch_cfg()
    children = np.random.SeedSequence(829).spawn(4)
    z = np.random.Generator(np.random.PCG64(children[2])).standard_normal((500, 1))[:, 0]

    def supplied_innovations(size):
        assert size == len(z)
        return z.copy()

    data, variance = GARCH(p=1, q=1).simulate(
        np.array([cfg.omega, cfg.alpha, cfg.beta]),
        len(z),
        supplied_innovations,
        burn=0,
        initial_value=cfg.omega / (1 - cfg.alpha - cfg.beta),
    )
    actual = generate(cfg, 829)
    np.testing.assert_allclose(actual.returns[:, 0], data, rtol=1e-13, atol=1e-16)
    np.testing.assert_allclose(
        actual.oracle_state["conditional_variance"][:, 0], variance, rtol=1e-13, atol=1e-16
    )
