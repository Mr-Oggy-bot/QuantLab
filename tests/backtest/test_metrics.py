"""Performance metrics vs independent references: exact rationals, brute force, closed forms."""

import math
import statistics
from fractions import Fraction

import numpy as np
import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from quantlab.backtest import metrics as M
from quantlab.backtest.inference import (
    default_bandwidth,
    naive_mean_test,
    newey_west_long_run_variance,
    newey_west_mean_test,
)

P = 252
finite_returns = st.lists(
    st.floats(-0.5, 0.5, allow_nan=False, allow_infinity=False), min_size=3, max_size=60
)


def exact(xs):
    return [Fraction(x) for x in xs]


@settings(max_examples=150, deadline=None)
@given(finite_returns)
def test_return_aggregates_match_exact_products(r):
    f = exact(r)
    cum = math.prod(1 + x for x in f) - 1
    assert M.cumulative_return(r) == pytest.approx(float(cum), rel=1e-12, abs=1e-14)
    geo = float(1 + cum) ** (1 / len(r)) - 1
    assert M.geometric_mean_return(r) == pytest.approx(geo, rel=1e-10, abs=1e-14)
    ann = float(1 + cum) ** (P / len(r)) - 1
    assert M.annualized_return(r, P) == pytest.approx(ann, rel=1e-9, abs=1e-12)


@settings(max_examples=150, deadline=None)
@given(finite_returns, st.floats(-0.001, 0.001))
def test_sharpe_and_volatility_match_exact_statistics(r, rf):
    if len(set(r)) < 2:  # constant series: Sharpe undefined, volatility exactly zero
        assert math.isnan(M.sharpe_ratio(r, P, rf)) and M.annualized_volatility(r, P) == 0.0
        return
    ex = [x - Fraction(rf) for x in exact(r)]
    sd = math.sqrt(statistics.variance(ex))  # exact rational variance, then one sqrt
    assert M.annualized_volatility(r, P) == pytest.approx(
        math.sqrt(P) * math.sqrt(statistics.variance(exact(r))), rel=1e-9
    )
    if sd > 1e-12:
        assert M.sharpe_ratio(r, P, rf) == pytest.approx(
            math.sqrt(P) * float(statistics.mean(ex)) / sd, rel=1e-8, abs=1e-12
        )


def test_sortino_hand_example():
    # r = (.02, -.01, .03, -.02), target 0: mean .005, DD = sqrt((.01^2+.02^2)/4) = sqrt(.000125).
    r = [0.02, -0.01, 0.03, -0.02]
    assert M.sortino_ratio(r, 1) == pytest.approx(0.005 / math.sqrt(0.000125), rel=1e-12)
    assert math.isnan(M.sortino_ratio([0.01, 0.02], 252))  # no downside: undefined


def brute_mdd(nav, v0):
    v = [v0, *nav]
    return max(max(0.0, 1 - v[j] / v[i]) for i in range(len(v)) for j in range(i, len(v)))


@settings(max_examples=200, deadline=None)
@given(st.lists(st.floats(0.1, 10.0), min_size=1, max_size=40), st.floats(0.1, 10.0))
def test_max_drawdown_matches_brute_force(nav, v0):
    assert M.max_drawdown(nav, v0) == pytest.approx(brute_mdd(nav, v0), abs=1e-14)


def test_max_drawdown_hand_cases():
    assert M.max_drawdown([1.1, 0.9, 1.2, 0.6], 1.0) == pytest.approx(0.5)
    assert M.max_drawdown([0.8, 0.9], 1.0) == pytest.approx(0.2)  # initial value is a peak
    assert M.max_drawdown([1.0, 1.5, 2.0], 1.0) == 0.0


def test_var_and_es_hand_examples():
    r = [x / 100 for x in range(-10, 10)]  # 20 values: -0.10 ... 0.09
    assert M.historical_var(r, 0.05) == pytest.approx(0.10)  # n*a = 1
    assert M.expected_shortfall(r, 0.05) == pytest.approx(0.10)
    assert M.historical_var(r, 0.10) == pytest.approx(0.09)  # n*a = 2
    assert M.expected_shortfall(r, 0.10) == pytest.approx(0.095)
    assert M.historical_var(r, 0.075) == pytest.approx(0.09)  # n*a = 1.5
    assert M.expected_shortfall(r, 0.075) == pytest.approx((0.10 + 0.5 * 0.09) / 1.5)


@settings(max_examples=150, deadline=None)
@given(finite_returns, st.sampled_from([0.01, 0.025, 0.05, 0.1, 0.2]))
def test_var_matches_inverted_cdf_and_es_dominates(r, alpha):
    q = np.quantile(r, alpha, method="inverted_cdf")
    assert M.historical_var(r, alpha) == pytest.approx(-q, abs=0)
    assert M.expected_shortfall(r, alpha) >= M.historical_var(r, alpha) - 1e-15
    assert M.expected_shortfall(r, alpha) <= -min(r) + 1e-15


def test_tracking_error_and_information_ratio_hand():
    # active = (.01, -.01, .03): mean .01, sample sd = .02.
    r, b = [0.02, 0.0, 0.04], [0.01, 0.01, 0.01]
    assert M.tracking_error(r, b, 1) == pytest.approx(0.02)
    assert M.information_ratio(r, b, 4) == pytest.approx(4 * 0.01 / (2 * 0.02))
    assert math.isnan(M.information_ratio(b, b, 252))


def test_undefined_cases_are_nan():
    assert math.isnan(M.sharpe_ratio([0.01, 0.01, 0.01], 252))
    assert math.isnan(M.annualized_volatility([0.01], 252))
    assert math.isnan(M.geometric_mean_return([0.1, -1.0]))
    assert math.isnan(M.annualized_return([], 252))
    with pytest.raises(ValueError):
        M.historical_var([0.1, 0.2], 0.0)


def test_simple_returns_and_drawdown_from_nav():
    np.testing.assert_allclose(M.simple_returns([1.1, 0.99], 1.0), [0.1, -0.1], rtol=1e-14)
    np.testing.assert_allclose(M.drawdown_path([1.1, 0.99], 1.0), [0.0, 0.1], atol=1e-15)


def nw_reference(x, lags):
    """Independent O(n^2) double sum: (1/n) sum_t sum_s w(|t-s|) e_t e_s."""
    n, m = len(x), sum(x) / len(x)
    e = [v - m for v in x]
    total = 0.0
    for t in range(n):
        for s in range(n):
            d = abs(t - s)
            if d <= lags:
                total += (1 - d / (lags + 1)) * e[t] * e[s]
    return total / n


def test_newey_west_matches_double_sum_and_reduces_to_naive():
    x = list(np.random.default_rng(4).normal(0.001, 0.01, 150))
    for lags in (0, 1, 4, 9):
        assert newey_west_long_run_variance(x, lags) == pytest.approx(
            nw_reference(x, lags), rel=1e-12
        )
    n = len(x)
    naive = naive_mean_test(x)
    nw0 = newey_west_mean_test(x, lags=0)
    assert nw0.standard_error == pytest.approx(naive.standard_error * math.sqrt((n - 1) / n))
    assert default_bandwidth(1260) == 7 and default_bandwidth(100) == 4


@pytest.mark.statistical
def test_naive_test_oversized_and_newey_west_closer_under_ar1_null():
    """Preregistered bands (fixed before execution): AR(1) phi=.5, n=500, 1000 reps, mean 0.

    Long-run/short-run variance ratio (1+phi)/(1-phi) = 3, so the naive test's asymptotic
    size is P(|Z| > 1.96/sqrt 3) = 0.258. Require naive rate > 0.18 (shows failure is
    detectable) and NW rate within [0.02, 0.11] (engineering band, not a calibration claim).
    """
    rng = np.random.default_rng(20261206)
    naive_rej = nw_rej = 0
    for _ in range(1000):
        e = rng.standard_normal(500)
        x = np.empty(500)
        x[0] = e[0] / math.sqrt(1 - 0.25)
        for t in range(1, 500):
            x[t] = 0.5 * x[t - 1] + e[t]
        naive_rej += naive_mean_test(x).p_value < 0.05
        nw_rej += newey_west_mean_test(x).p_value < 0.05
    assert naive_rej / 1000 > 0.18
    assert 0.02 <= nw_rej / 1000 <= 0.11


@pytest.mark.oracle
def test_newey_west_matches_statsmodels():
    # Mandatory independent oracle: import errors must fail, never skip (as for arch).
    import statsmodels.api as sm

    x = np.random.default_rng(8).normal(0.0005, 0.01, 400)
    for lags in (0, 3, 7):
        fit = sm.OLS(x, np.ones(len(x))).fit(
            cov_type="HAC", cov_kwds={"maxlags": lags, "use_correction": False}
        )
        ours = newey_west_mean_test(x, lags=lags)
        assert ours.standard_error == pytest.approx(float(fit.bse[0]), rel=1e-12)
