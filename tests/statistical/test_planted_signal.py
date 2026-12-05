"""Independent statistical validation of the planted-signal generator.

Expected values are re-derived here from the configuration (closed forms in
MATHEMATICAL_SPECIFICATION.md §3), not read from the generator's ground_truth;
a separate test checks that the recorded ground truth agrees with those forms.
"""

import math

import numpy as np
import pytest
from scipy import stats

from quantlab.simulation import generate_planted_signal_market
from tests.conftest import planted_cfg

pytestmark = pytest.mark.statistical


def _ic(m, k):
    s, r = m.predictive_pairs(k)
    return np.array([stats.pearsonr(s[:, i], r[:, i]).statistic for i in range(r.shape[1])])


@pytest.mark.parametrize("rho", [0.02, 0.1, -0.25])
def test_planted_ic_recovered_and_decoys_null(rho):
    t_len, n = 10_000, 20
    m = generate_planted_signal_market(
        planted_cfg(
            n_periods=t_len,
            n_assets=n,
            n_signals=6,
            signal_ic=rho,
            planted_signal_index=3,
            cross_correlation=0.3,
            signal_persistence=0.5,
        ),
        606,
    )
    se_mean_ic = (1 - rho**2) / math.sqrt(t_len * n) * 1.5  # 1.5x for persistence / correlation
    planted = _ic(m, 3).mean()
    assert abs(planted - rho) < 4.5 * se_mean_ic, planted
    for k in (0, 1, 2, 4, 5):
        assert abs(_ic(m, k).mean()) < 4.5 * 1.5 / math.sqrt(t_len * n)


def test_spearman_ic_gaussian_closed_form_distinguishes_from_pearson():
    rho, t_len, n = 0.3, 20_000, 5
    m = generate_planted_signal_market(
        planted_cfg(n_periods=t_len, n_assets=n, n_signals=1, signal_ic=rho), 707
    )
    s, r = m.predictive_pairs(0)
    sp = np.mean([stats.spearmanr(s[:, i], r[:, i]).statistic for i in range(n)])
    expected = (6 / math.pi) * math.asin(rho / 2)  # 0.2866 < 0.3
    se = 1.2 / math.sqrt(t_len * n)
    assert abs(sp - expected) < 4.5 * se
    assert abs(sp - rho) > 2 * se  # the closed form is actually being tested


@pytest.mark.parametrize("innov", ["gaussian", "student_t"])
def test_total_variance_preserved_and_correlation_attenuated(innov):
    rho, c, sigma, t_len = 0.5, 0.4, 0.015, 30_000
    kw = dict(innovation=innov, student_t_df=8.0) if innov == "student_t" else {}
    m = generate_planted_signal_market(
        planted_cfg(
            n_periods=t_len,
            n_assets=6,
            n_signals=1,
            signal_ic=rho,
            volatility=sigma,
            cross_correlation=c,
            **kw,
        ),
        808,
    )
    assert (
        np.abs(m.returns.std(0, ddof=1) / sigma - 1).max()
        < 4.5 * math.sqrt(2.5 / (4 * t_len)) * 1.5
    )
    corr = np.corrcoef(m.returns, rowvar=False)[np.triu_indices(6, 1)]
    assert np.abs(corr - (1 - rho**2) * c).max() < 4.5 * 2 / math.sqrt(t_len)


def test_return_autocorrelation_equals_rho2_phi():
    rho, phi, t_len, n = 0.4, 0.9, 40_000, 10
    m = generate_planted_signal_market(
        planted_cfg(
            n_periods=t_len, n_assets=n, n_signals=1, signal_ic=rho, signal_persistence=phi
        ),
        909,
    )
    r = m.returns - m.returns.mean(0)
    ac1 = ((r[1:] * r[:-1]).sum(0) / (r * r).sum(0)).mean()
    assert abs(ac1 - rho**2 * phi) < 4.5 * 2 / math.sqrt(t_len * n)


@pytest.mark.parametrize("mu", [0.0, 0.003])
def test_linear_rule_pnl_moments(mu):
    rho, sigma, n, t_len = 0.1, 0.01, 10, 50_000
    m = generate_planted_signal_market(
        planted_cfg(
            n_periods=t_len,
            n_assets=n,
            n_signals=1,
            signal_ic=rho,
            volatility=sigma,
            mean_return=mu,
            cross_correlation=0.5,
        ),
        1010,
    )
    s, r = m.predictive_pairs(0)
    pnl = (s * r).mean(axis=1)  # weights s_{t,i}/N
    exp_mean = sigma * rho
    exp_std = math.sqrt((mu**2 + sigma**2 * (1 + rho**2)) / n)
    assert abs(pnl.mean() - exp_mean) < 4.5 * exp_std / math.sqrt(t_len)
    assert abs(pnl.std(ddof=1) / exp_std - 1) < 0.03
    gt = m.ground_truth
    assert gt["linear_rule_expected_pnl"] == pytest.approx(exp_mean)
    assert gt["linear_rule_pnl_std"] == pytest.approx(exp_std)


def test_recorded_ground_truth_matches_closed_forms():
    rho, phi, c = 0.2, 0.7, 0.35
    m = generate_planted_signal_market(
        planted_cfg(
            signal_ic=rho,
            signal_persistence=phi,
            cross_correlation=c,
            n_signals=4,
            planted_signal_index=2,
        ),
        1,
    )
    gt = m.ground_truth
    assert gt["predictive_ic_pearson"] == [0.0, 0.0, rho, 0.0]
    assert gt["predictive_ic_spearman_planted"] == pytest.approx(6 / math.pi * math.asin(rho / 2))
    assert gt["pairwise_return_correlation"] == pytest.approx((1 - rho**2) * c)
    assert gt["return_autocorrelation_lag1"] == pytest.approx(rho**2 * phi)
    assert gt["contemporaneous_corr_planted"] == pytest.approx(rho * phi)
