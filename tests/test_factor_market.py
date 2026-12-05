"""Preregistered algebra, distribution and mutation-sensitive factor checks."""

import numpy as np
import pytest
from scipy import stats

from quantlab.reproducibility.config import FactorMarketConfig
from quantlab.simulation import generate


def factor_cfg(**kw):
    p = dict(
        n_periods=30_000,
        n_assets=3,
        n_signals=2,
        loadings=((1.0, 0.2), (0.4, 1.1), (-0.2, 0.8)),
        factor_covariance=((0.0001, 0.00002), (0.00002, 0.0002)),
        idiosyncratic_volatility=(0.005, 0.01, 0.02),
        means=(0.0, 0.0, 0.0),
        signal_coefficients=(0.0, 0.0, 0.0),
        signal_persistence=0.5,
    )
    p.update(kw)
    return FactorMarketConfig(**p)


def covariance_oracle(cfg):
    b = np.array(cfg.loadings)
    q = np.array(cfg.factor_covariance)
    # Scalar sum is independent of generator's matrix multiplication path.
    return np.array(
        [
            [
                sum(
                    b[i, k] * q[k, jfactor] * b[j, jfactor]
                    for k in range(2)
                    for jfactor in range(2)
                )
                + (cfg.idiosyncratic_volatility[i] ** 2 if i == j else 0)
                for j in range(3)
            ]
            for i in range(3)
        ]
    )


@pytest.mark.parametrize("innovation", ["gaussian", "student_t"])
def test_covariance_means_and_oracle_factor_recovery(innovation):
    cfg = factor_cfg(innovation=innovation, student_t_df=8 if innovation == "student_t" else None)
    m = generate(cfg, 731)
    expected = covariance_oracle(cfg)
    kappa = 1 if innovation == "gaussian" else (8 - 2) / (8 - 4)
    se = np.sqrt(
        (kappa * np.outer(np.diag(expected), np.diag(expected)) + (2 * kappa - 1) * expected**2)
        / cfg.n_periods
    )
    assert np.all(np.abs(np.cov(m.returns, rowvar=False) - expected) < 7 * se)
    assert np.all(np.abs(m.returns.mean(axis=0)) < 6 * np.sqrt(np.diag(expected) / cfg.n_periods))
    np.testing.assert_allclose(m.ground_truth["conditional_covariance"], expected, atol=1e-18)
    if innovation == "gaussian":
        estimates = np.linalg.lstsq(m.oracle_state["factors"], m.returns, rcond=None)[0].T
        bound = (
            7
            * np.array(cfg.idiosyncratic_volatility)
            / np.sqrt(cfg.n_periods * np.linalg.eigvalsh(cfg.factor_covariance).min())
        )
        assert np.all(np.abs(estimates - np.array(cfg.loadings)) < bound[:, None])


def test_scipy_independent_student_covariance():
    cfg = factor_cfg()
    cov = covariance_oracle(cfg)
    nu = 8
    n = 50_000
    x = stats.multivariate_t.rvs(
        shape=cov * (nu - 2) / nu, df=nu, size=n, random_state=np.random.default_rng(44)
    )
    k = (nu - 2) / (nu - 4)
    se = np.sqrt((k * np.outer(np.diag(cov), np.diag(cov)) + (2 * k - 1) * cov**2) / n)
    assert np.all(np.abs(np.cov(x, rowvar=False) - cov) < 7 * se)


@pytest.mark.parametrize("innovation", ["gaussian", "student_t"])
def test_factor_determinism_and_prefix(innovation):
    cfg = factor_cfg(
        n_periods=100, innovation=innovation, student_t_df=8 if innovation == "student_t" else None
    )
    a = generate(cfg, 6)
    b = generate(cfg, 6)
    short = generate(cfg.model_copy(update={"n_periods": 60}), 6)
    assert a.content_hashes() == b.content_hashes()
    np.testing.assert_array_equal(a.returns[:60], short.returns)
    np.testing.assert_array_equal(a.signals[:60], short.signals)
    assert generate(cfg, 7).content_hashes() != a.content_hashes()


def test_independent_exact_gaussian_reference():
    cfg = factor_cfg(n_periods=10, signal_coefficients=(0.001, -0.002, 0.003))
    children = np.random.SeedSequence(93).spawn(4)
    gen = [np.random.Generator(np.random.PCG64(c)) for c in children]
    prev = gen[0].standard_normal((3, 2))
    u = gen[1].standard_normal((10, 3, 2))
    raw = gen[2].standard_normal((10, 5))
    signals = []
    returns = []
    # Explicit two-factor Cholesky formula and scalar loops provide a separate reference.
    q = np.array(cfg.factor_covariance)
    l00 = np.sqrt(q[0, 0])
    l10 = q[1, 0] / l00
    l11 = np.sqrt(q[1, 1] - l10 * l10)
    for t in range(10):
        f = [l00 * raw[t, 0], l10 * raw[t, 0] + l11 * raw[t, 1]]
        returns.append(
            [
                cfg.means[i]
                + sum(cfg.loadings[i][j] * f[j] for j in range(2))
                + cfg.idiosyncratic_volatility[i] * raw[t, 2 + i]
                + cfg.signal_coefficients[i] * prev[i, 0]
                for i in range(3)
            ]
        )
        prev = cfg.signal_persistence * prev + np.sqrt(1 - cfg.signal_persistence**2) * u[t]
        signals.append(prev.copy())
    actual = generate(cfg, 93)
    np.testing.assert_allclose(actual.returns, returns, rtol=2e-15, atol=1e-17)
    np.testing.assert_array_equal(actual.signals, np.array(signals))


def test_null_no_hidden_predictive_signal():
    cfg = factor_cfg(n_periods=50_000, signal_persistence=0)
    m = generate(cfg, 802)
    for k in range(cfg.n_signals):
        x, y = m.predictive_pairs(k)
        for i in range(3):
            assert abs(stats.pearsonr(x[:, i], y[:, i]).statistic) < 7 / np.sqrt(len(y))
    # Cross-sectional dependence exists without a lagged-return conditional mean.
    for i in range(3):
        assert abs(stats.pearsonr(m.returns[:-1, i], m.returns[1:, i]).statistic) < 7 / np.sqrt(
            cfg.n_periods
        )


def test_planted_conditional_mean_and_variance():
    cfg = factor_cfg(signal_coefficients=(0.002, -0.003, 0.001), n_periods=30_000)
    m = generate(cfg, 183)
    x, y = m.predictive_pairs(0)
    residual = y - x * np.array(cfg.signal_coefficients)
    expected = covariance_oracle(cfg)
    assert np.all(np.abs(residual.mean(axis=0)) < 6 * np.sqrt(np.diag(expected) / len(y)))
    for i in range(3):
        slope = stats.linregress(x[:, i], y[:, i]).slope
        assert abs(slope - cfg.signal_coefficients[i]) < 7 * np.sqrt(expected[i, i] / len(y))


@pytest.mark.parametrize(
    "update",
    [
        {"idiosyncratic_volatility": (0.0, 0.01, 0.02)},
        {"factor_covariance": ((1.0, 2.0), (2.0, 1.0))},
        {"factor_covariance": ((1.0, 0.1), (0.2, 1.0))},
        {"means": (float("nan"), 0.0, 0.0)},
        {"n_periods": 1_000_000, "n_signals": 1000},
        {"innovation": "student_t", "student_t_df": 4},
    ],
)
def test_factor_validation(update):
    with pytest.raises(ValueError):
        factor_cfg(**update)
