"""Closed-form facts used by the generators, checked against independent oracles."""

import math

import numpy as np
import pytest
from scipy import integrate, stats

from quantlab.simulation.base import constant_correlation_cholesky
from quantlab.simulation.null_market import excess_kurtosis
from tests.conftest import null_cfg


@pytest.mark.parametrize("n,c", [(2, 0.0), (5, 0.3), (50, 0.9), (200, 0.5)])
def test_constant_correlation_cholesky(n, c):
    lower = constant_correlation_cholesky(n, c)
    r = lower @ lower.T
    expected = np.full((n, n), c)
    np.fill_diagonal(expected, 1.0)
    np.testing.assert_allclose(r, expected, atol=1e-12)
    eig = np.sort(np.linalg.eigvalsh(r))
    # Spectrum of (1-c)I + c11': {1-c (mult n-1), 1+(n-1)c}
    np.testing.assert_allclose(eig[:-1], 1 - c, atol=1e-9)
    np.testing.assert_allclose(eig[-1], 1 + (n - 1) * c, atol=1e-9)


@pytest.mark.parametrize("df", [4.5, 5.0, 8.0, 30.0])
def test_scaled_student_t_moments(df):
    scale = math.sqrt((df - 2) / df)
    dist = stats.t(df, scale=scale)
    assert dist.var() == pytest.approx(1.0, rel=1e-12)
    assert float(dist.stats(moments="k")) == pytest.approx(
        excess_kurtosis(null_cfg(innovation="student_t", student_t_df=df)), rel=1e-12
    )


@pytest.mark.parametrize("rho", [-0.6, 0.05, 0.3, 0.9])
def test_spearman_of_bivariate_normal_by_quadrature(rho):
    """rho_S = 12 E[Phi(X) Phi(Y)] - 3 = (6/pi) arcsin(rho/2), checked by 2-D quadrature."""
    mvn = stats.multivariate_normal(mean=[0, 0], cov=[[1, rho], [rho, 1]])

    def f(y, x):
        return stats.norm.cdf(x) * stats.norm.cdf(y) * mvn.pdf([x, y])

    val, _ = integrate.dblquad(f, -8, 8, -8, 8, epsabs=1e-10)
    assert 12 * val - 3 == pytest.approx((6 / math.pi) * math.asin(rho / 2), abs=1e-6)


@pytest.mark.parametrize("rho,mu", [(0.1, 0.0), (0.4, 0.002), (-0.3, -0.001)])
def test_linear_rule_moments_by_exact_gaussian_quadrature(rho, mu):
    """Single-asset rule pnl = s * r with r = mu + sigma(rho s + sqrt(1-rho^2) e), s,e iid N(0,1).

    E[pnl] = sigma rho and Var[pnl] = mu^2 + sigma^2 (1 + rho^2), evaluated by
    Gauss-Hermite quadrature (exact for polynomials of this degree).
    """
    sigma = 0.01
    x, w = np.polynomial.hermite_e.hermegauss(20)
    w = w / w.sum()
    s, e = np.meshgrid(x, x, indexing="ij")
    ww = np.outer(w, w)
    pnl = s * (mu + sigma * (rho * s + math.sqrt(1 - rho**2) * e))
    m1 = float((ww * pnl).sum())
    m2 = float((ww * pnl**2).sum())
    assert m1 == pytest.approx(sigma * rho, abs=1e-15)
    assert m2 - m1**2 == pytest.approx(mu**2 + sigma**2 * (1 + rho**2), rel=1e-10)
