"""Scalar estimator against scipy's independently implemented regression."""

import numpy as np
from scipy import stats

from quantlab.evaluation.calibration import estimate_slope, summarize, wilson_interval


def test_scalar_ols_matches_scipy():
    rng = np.random.default_rng(452)
    x = rng.normal(size=1000)
    y = 0.04 * x + rng.normal(size=1000)
    actual = estimate_slope(x, y)
    reference = stats.linregress(x, y)
    np.testing.assert_allclose(actual.slope, reference.slope, rtol=1e-13)
    np.testing.assert_allclose(actual.standard_error, reference.stderr, rtol=1e-13)
    np.testing.assert_allclose(actual.p_value, reference.pvalue, rtol=1e-13)
    summary = summarize([actual], 0.04)
    assert summary["rmse"] == abs(actual.slope - 0.04)
    assert wilson_interval(0, 385)[0] >= -1e-15
    assert wilson_interval(385, 385)[1] <= 1 + 1e-15
