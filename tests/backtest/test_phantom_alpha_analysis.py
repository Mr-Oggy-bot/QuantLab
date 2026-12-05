"""Campaign analysis helpers vs scipy and hand cases."""

import numpy as np
import pytest
from scipy import stats

from quantlab.evaluation.phantom_alpha import decide, kendall_tau, paired_test


def test_paired_test_matches_scipy_one_sample_t():
    d = np.random.default_rng(1).normal(0.1, 1.0, 50)
    ours = paired_test(d, "greater")
    ref = stats.ttest_1samp(d, 0.0, alternative="greater")
    assert ours["t"] == pytest.approx(ref.statistic, rel=1e-12)
    assert ours["p_greater"] == pytest.approx(ref.pvalue, rel=1e-10)
    lo, hi = stats.t.interval(0.99, 49, loc=d.mean(), scale=stats.sem(d))
    assert ours["ci99"] == pytest.approx((lo, hi), rel=1e-12)


def test_decision_rule_three_outcomes():
    assert decide(paired_test(np.full(30, 1.0) + np.arange(30) * 1e-3, "greater"), 0.01) == (
        "supported"
    )
    assert decide(paired_test(-1 - np.arange(30) * 1e-3, "greater"), 0.01) == "contradicted"
    assert decide(paired_test(np.array([1.0, -1.0, 0.5, -0.5]), "greater"), 0.01) == (
        "inconclusive"
    )


def test_kendall_tau_hand_cases():
    assert kendall_tau([1, 2, 3], [1, 2, 3]) == 1.0
    assert kendall_tau([1, 2, 3], [3, 2, 1]) == -1.0
    assert kendall_tau([1, 2, 3], [2, 1, 3]) == pytest.approx(1 / 3)
