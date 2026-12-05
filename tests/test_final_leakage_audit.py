"""Producer invariants detect actual hidden values smuggled into legal-shaped features."""

import numpy as np

from quantlab.evaluation.oracle import export_observations
from quantlab.research.features import feature_target
from quantlab.simulation import generate
from tests.test_factor_market import factor_cfg
from tests.test_regime_market import regime_cfg


def test_true_regime_values_cannot_change_independent_predictors():
    a = generate(regime_cfg(n_periods=200), 4911)
    b = generate(regime_cfg(n_periods=200, transition=((0.2, 0.8), (0.9, 0.1))), 4911)
    assert not np.array_equal(a.oracle_state["regimes"], b.oracle_state["regimes"])
    np.testing.assert_array_equal(a.signals, b.signals)
    xa, _ = feature_target(export_observations(a), 1)
    xb, _ = feature_target(export_observations(b), 1)
    np.testing.assert_array_equal(xa, xb)


def test_true_coefficients_cannot_change_independent_predictors():
    a = generate(factor_cfg(n_periods=100), 5113)
    b = generate(factor_cfg(n_periods=100, signal_coefficients=(0.01, 0.02, 0.03)), 5113)
    np.testing.assert_array_equal(a.signals, b.signals)
    xa, _ = feature_target(export_observations(a), 1)
    xb, _ = feature_target(export_observations(b), 1)
    np.testing.assert_array_equal(xa, xb)
