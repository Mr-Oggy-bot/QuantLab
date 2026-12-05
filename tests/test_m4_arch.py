"""Fixed-parameter numerical comparisons against the installed arch library."""

import numpy as np
import pytest

from quantlab.research.volatility import variance_path


@pytest.mark.oracle
@pytest.mark.parametrize("kind", ("garch", "gjr", "egarch"))
def test_arch_one_step_recursions(kind):
    from arch.univariate import EGARCH, GARCH

    residuals = np.array([0.12, -0.5, 0.24, 0.2, -0.15, -0.1])
    if kind == "garch":
        p = np.array([0.008, 0.07, 0.88])
        initial = p[0] / (1 - p[1] - p[2])
        reference, backcast = GARCH(p=1, o=0, q=1), initial
    elif kind == "gjr":
        p = np.array([0.008, 0.07, 0.12, 0.80])
        initial = p[0] / (1 - p[1] - p[2] / 2 - p[3])
        reference, backcast = GARCH(p=1, o=1, q=1), initial
    else:
        p = np.array([-0.32, 0.15, -0.06, 0.82])
        backcast = p[0] / (1 - p[3])
        initial = np.exp(backcast)
        reference = EGARCH(p=1, o=1, q=1)
    padded = np.r_[residuals, 0.0]
    expected = reference.compute_variance(
        p, padded, np.empty(len(padded)), backcast, np.tile([1e-14, 1e6], (len(padded), 1))
    )
    np.testing.assert_allclose(
        variance_path(kind, residuals, p, initial), expected, rtol=1e-13, atol=1e-16
    )
