"""Independent statistical validation of the null-market generator."""

import math

import numpy as np
import pytest
from scipy import stats

from quantlab.simulation import generate_null_market
from tests.conftest import null_cfg

pytestmark = pytest.mark.statistical


def binom_bounds(n: int, p: float, conf: float = 0.999) -> tuple[int, int]:
    a = (1 - conf) / 2
    return int(stats.binom.ppf(a, n, p)), int(stats.binom.isf(a, n, p))


@pytest.mark.parametrize(
    "kw",
    [dict(), dict(innovation="student_t", student_t_df=6.0)],
    ids=["gaussian", "student_t6"],
)
def test_per_asset_mean_and_std(kw):
    mu, sigma, t_len = 0.0005, 0.02, 20_000
    m = generate_null_market(
        null_cfg(
            n_periods=t_len,
            n_assets=10,
            mean_return=mu,
            volatility=sigma,
            cross_correlation=0.3,
            **kw,
        ),
        101,
    )
    z_mean = (m.returns.mean(0) - mu) / (sigma / math.sqrt(t_len))
    assert np.abs(z_mean).max() < 4.5
    # SE of sample std ~ sigma*sqrt((kappa-1)/(4T)), kappa = kurtosis (3 normal, 3+6/(nu-4) for t)
    kappa = 3.0 + (6.0 / (kw["student_t_df"] - 4.0) if kw else 0.0)
    se_std = sigma * math.sqrt((kappa - 1) / (4 * t_len))
    assert np.abs(m.returns.std(0, ddof=1) - sigma).max() < 4.5 * se_std


@pytest.mark.parametrize("c", [0.0, 0.3, 0.8])
@pytest.mark.parametrize("innov", ["gaussian", "student_t"])
def test_pairwise_correlation(c, innov):
    kw = dict(innovation=innov, student_t_df=7.0) if innov == "student_t" else {}
    t_len = 20_000
    m = generate_null_market(null_cfg(n_periods=t_len, n_assets=8, cross_correlation=c, **kw), 202)
    corr = np.corrcoef(m.returns, rowvar=False)[np.triu_indices(8, 1)]
    # SE of a sample correlation ~ (1-c^2)/sqrt(T); heavy tails inflate it, allow 2x.
    se = 2 * (1 - c**2) / math.sqrt(t_len) + 1e-3 * (innov == "student_t")
    assert np.abs(corr - c).max() < 4.5 * se


@pytest.mark.parametrize("innov", ["gaussian", "student_t"])
def test_marginal_distribution_ks_calibration_across_seeds(innov):
    """Across 300 seeds, a 5%-level KS test of the true marginal must reject ~5% of the time."""
    df = 5.0
    kw = dict(innovation=innov, student_t_df=df) if innov == "student_t" else {}
    ref = (
        stats.norm(0, 0.01)
        if innov == "gaussian"
        else stats.t(df, scale=0.01 * math.sqrt((df - 2) / df))
    )
    n_seeds = 300
    rejections = 0
    for seed in range(n_seeds):
        r = generate_null_market(
            null_cfg(n_periods=400, n_assets=1, n_signals=1, **kw), seed
        ).returns[:, 0]
        rejections += stats.kstest(r, ref.cdf).pvalue < 0.05
    lo, hi = binom_bounds(n_seeds, 0.05)
    assert lo <= rejections <= hi, (rejections, lo, hi)


def test_ks_has_power_against_wrong_marginal():
    """Sanity check that the KS oracle is not vacuous: t(5) returns are not normal."""
    r = generate_null_market(
        null_cfg(
            n_periods=20_000, n_assets=1, n_signals=1, innovation="student_t", student_t_df=5.0
        ),
        7,
    ).returns[:, 0]
    assert stats.kstest(r, stats.norm(0, r.std()).cdf).pvalue < 1e-6


@pytest.mark.parametrize(
    "kw",
    [
        dict(signal_persistence=0.0, innovation="student_t", student_t_df=5.0),
        dict(signal_persistence=0.9),
    ],
    ids=["iid_signals_t_returns", "persistent_signals_gaussian_returns"],
)
def test_predictive_ic_pvalues_calibrated_under_null(kw):
    """Core null property: no signal predicts next-period returns.

    For each (asset, signal) pair, scipy.stats.pearsonr tests Corr(s_t, r_{t+1}) = 0.
    Under H0 that test is exact here (one variable is iid normal and independent of
    the other), so the 5% rejection fraction over N*K = 600 pairs must lie in the
    binomial 99.9% band, and the p-values must be close to Uniform(0,1).
    """
    m = generate_null_market(
        null_cfg(n_periods=750, n_assets=12, n_signals=50, cross_correlation=0.4, **kw), 303
    )
    pvals = []
    for k in range(m.signals.shape[2]):
        s, r = m.predictive_pairs(k)
        for i in range(r.shape[1]):
            pvals.append(stats.pearsonr(s[:, i], r[:, i]).pvalue)
    pvals = np.array(pvals)
    lo, hi = binom_bounds(len(pvals), 0.05)
    assert lo <= int((pvals < 0.05).sum()) <= hi
    assert stats.kstest(pvals, "uniform").pvalue > 1e-3


def test_no_single_signal_predicts_under_null():
    """Per-signal family-wise check (added after mutation testing, see PROGRESS.md).

    The pooled calibration test above dilutes a leak confined to one signal (a mutant
    with IC 0.1 on one of 50 signals passed it). Here each signal's IC is averaged over
    assets; under H0 the N per-asset ICs are uncorrelated with variance ~1/(T-1), so
    z_k = mean_IC_k * sqrt((T-1) N) ~ N(0,1). Bonferroni over K at family-wise 0.1%.
    Detection limit with these sizes: |IC leak| >~ 4.06/sqrt(4999*12) ~ 0.017.
    """
    t_len, n, k = 5_000, 12, 50
    m = generate_null_market(
        null_cfg(
            n_periods=t_len, n_assets=n, n_signals=k, cross_correlation=0.4, signal_persistence=0.5
        ),
        313,
    )
    s, r = m.signals[:-1], m.returns[1:]
    s = (s - s.mean(0)) / s.std(0)
    r = (r - r.mean(0)) / r.std(0)
    mean_ic = np.einsum("tnk,tn->k", s, r) / ((t_len - 1) * n)
    z = mean_ic * math.sqrt((t_len - 1) * n)
    assert np.abs(z).max() < stats.norm.isf(0.001 / (2 * k))


def test_no_return_autocorrelation():
    t_len = 20_000
    m = generate_null_market(null_cfg(n_periods=t_len, n_assets=10, signal_persistence=0.9), 404)
    r = m.returns - m.returns.mean(0)
    for lag in (1, 2, 5):
        ac = (r[lag:] * r[:-lag]).sum(0) / (r * r).sum(0)
        assert np.abs(ac).max() < 4.5 / math.sqrt(t_len)


def test_signal_ar1_structure():
    phi, t_len = 0.8, 20_000
    m = generate_null_market(
        null_cfg(n_periods=t_len, n_assets=4, n_signals=3, signal_persistence=phi), 505
    )
    s = m.signals.reshape(t_len, -1)
    ac1 = (s[1:] * s[:-1]).mean(0) / (s * s).mean(0)
    # Var of AR(1) lag-1 sample autocorrelation ~ (1-phi^2)/T
    assert np.abs(ac1 - phi).max() < 4.5 * math.sqrt((1 - phi**2) / t_len)
    # Unit stationary variance; long-run variance of s^2 inflated by (1+phi^2)/(1-phi^2).
    se_var = math.sqrt(2 * (1 + phi**2) / (1 - phi**2) / t_len)
    assert np.abs(s.var(0) - 1).max() < 4.5 * se_var
