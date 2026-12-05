"""Independent recursion, lognormal moments and causal leverage checks."""

import math

import numpy as np
import pytest

from quantlab.evaluation.oracle import export_observations
from quantlab.reproducibility.config import StochasticVolatilityConfig
from quantlab.simulation import generate


def sv_cfg(**kw):
    base = dict(
        n_periods=500,
        n_assets=1,
        n_signals=2,
        mean_log_variance=-9.5,
        persistence=0.95,
        volatility_of_volatility=0.2,
    )
    base.update(kw)
    return StochasticVolatilityConfig(**base)


@pytest.mark.parametrize("innovation", ["gaussian", "student_t"])
def test_sv_determinism_prefix_independent_reference(innovation):
    cfg = sv_cfg(
        innovation=innovation, student_t_df=8 if innovation == "student_t" else None, leverage=-0.6
    )
    a = generate(cfg, 713)
    b = generate(cfg, 713)
    short = generate(cfg.model_copy(update={"n_periods": 300}), 713)
    assert a.content_hashes() == b.content_hashes()
    np.testing.assert_array_equal(a.returns[:300], short.returns)
    np.testing.assert_array_equal(a.signals[:300], short.signals)
    children = np.random.SeedSequence(713).spawn(6)
    rng = [np.random.Generator(np.random.PCG64(c)) for c in children]
    v = cfg.volatility_of_volatility**2 / (1 - cfg.persistence**2)
    x = cfg.mean_log_variance + np.sqrt(v) * rng[0].standard_normal(1)[0]
    u = rng[1].standard_normal((500, 1))[:, 0]
    g = rng[2].standard_normal((500, 1))[:, 0]
    z = g.copy()
    if innovation == "student_t":
        z *= np.sqrt(6 / rng[3].chisquare(8, 500))
    expected = []
    states = []
    for t in range(500):
        states.append(x)
        expected.append(np.exp(x / 2) * z[t])
        if t + 1 < 500:
            x = (
                cfg.mean_log_variance
                + cfg.persistence * (x - cfg.mean_log_variance)
                + cfg.volatility_of_volatility
                * (cfg.leverage * g[t] + np.sqrt(1 - cfg.leverage**2) * u[t + 1])
            )
    np.testing.assert_allclose(a.returns[:, 0], expected, rtol=1e-13, atol=1e-16)
    np.testing.assert_allclose(a.oracle_state["log_variance"][:, 0], states, rtol=1e-13, atol=1e-16)
    assert not hasattr(export_observations(a), "log_variance")


@pytest.mark.parametrize("innovation", ["gaussian", "student_t"])
def test_sv_unconditional_variance_independent_lrv_bound(innovation):
    cfg = sv_cfg(
        n_periods=120_000,
        innovation=innovation,
        student_t_df=8 if innovation == "student_t" else None,
    )
    m = generate(cfg, 8761)
    y = m.returns[:, 0]
    v = cfg.volatility_of_volatility**2 / (1 - cfg.persistence**2)
    meanvar = math.exp(cfg.mean_log_variance + v / 2)
    k = 3 if innovation == "gaussian" else 4.5
    lrv = meanvar**2 * (
        k * math.exp(v) - 1 + 2 * (math.exp(v) - 1) * cfg.persistence / (1 - cfg.persistence)
    )
    assert abs(np.mean(y * y) - meanvar) < 7 * np.sqrt(lrv / len(y))
    assert abs(y.mean()) < 7 * np.sqrt(meanvar / len(y))
    if innovation == "gaussian":
        # E[z^8]=105. Geometric log-vol covariance admits the same convex-chord bound.
        fourth = 3 * math.exp(2 * cfg.mean_log_variance + 2 * v)
        lrv4 = math.exp(4 * cfg.mean_log_variance + 4 * v) * (
            105 * math.exp(4 * v)
            - 9
            + 18 * math.expm1(4 * v) * cfg.persistence / (1 - cfg.persistence)
        )
        assert abs(np.mean(y**4) - fourth) < 7 * math.sqrt(lrv4 / len(y))
    np.testing.assert_allclose(
        m.ground_truth["unconditional_residual_fourth_moment"],
        k * math.exp(2 * cfg.mean_log_variance + 2 * v),
    )


def test_independent_conditional_lognormal_oracle():
    # Independent one-step conditional experiment; not production trajectories.
    rng = np.random.default_rng(812)
    n = 100_000
    phi = 0.9
    sig = 0.2
    lev = -0.6
    x = -9.0
    g = 0.5
    mu = -9.5
    logmean = mu + phi * (x - mu) + sig * lev * g
    logvar = sig * sig * (1 - lev * lev)
    values = np.exp(logmean + np.sqrt(logvar) * rng.normal(size=n))
    target = np.exp(logmean + logvar / 2)
    se = target * np.sqrt(np.expm1(logvar) / n)
    assert abs(values.mean() - target) < 7 * se


def test_sv_causal_leverage_and_constant_boundary():
    cfg = sv_cfg(n_periods=50_000, leverage=-0.6)
    m = generate(cfg, 997)
    x = m.oracle_state["log_variance"][:, 0]
    eta = (
        x[1:] - cfg.mean_log_variance - cfg.persistence * (x[:-1] - cfg.mean_log_variance)
    ) / cfg.volatility_of_volatility
    g = m.oracle_state["gaussian_return_driver"][:-1, 0]
    assert abs(np.corrcoef(g, eta)[0, 1] - cfg.leverage) < 7 / np.sqrt(len(g))
    # Current driver is independent of current x, unlike a contemporaneous-leverage bug.
    assert abs(np.corrcoef(m.oracle_state["gaussian_return_driver"][:, 0], x)[0, 1]) < 7 / np.sqrt(
        len(x)
    ) * np.sqrt((1 + cfg.persistence) / (1 - cfg.persistence))
    constant = generate(sv_cfg(volatility_of_volatility=0), 1)
    np.testing.assert_array_equal(constant.oracle_state["log_variance"], np.full((500, 1), -9.5))


@pytest.mark.parametrize(
    "kw",
    [
        {"persistence": 1},
        {"volatility_of_volatility": -1},
        {"leverage": 1.1},
        {"mean_log_variance": float("nan")},
        {"volatility_of_volatility": 100},
        {"innovation": "student_t", "student_t_df": 4},
    ],
)
def test_sv_validation(kw):
    with pytest.raises(ValueError):
        sv_cfg(**kw)
