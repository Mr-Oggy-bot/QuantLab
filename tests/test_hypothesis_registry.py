"""Truth labels depend on information and hypotheses, not a planted flag."""

from quantlab.evaluation.hypotheses import resolve_truth
from quantlab.evaluation.truth import Category, Status
from tests.conftest import planted_cfg
from tests.test_correlated_predictive import correlated_cfg
from tests.test_regime_market import regime_cfg


def test_indirect_and_incremental_truth():
    cfg = planted_cfg(signal_ic=0.1, signal_persistence=0.9)
    assert resolve_truth(cfg, "return_lag").holds
    assert resolve_truth(cfg, "return_lag", Category.INCREMENTAL, ("signal_0",)).holds is False
    assert resolve_truth(cfg, "signal_0", Category.NET).holds is None
    assert resolve_truth(
        cfg,
        "linear_signal_rule",
        Category.GROSS,
        rule="unconstrained_asset0_signal",
        benchmark="zero_excess",
    ).holds


def test_bias_is_not_true_predictability_and_unknown_does_not_become_false():
    cfg = correlated_cfg(signal_coefficient=0)
    assert resolve_truth(cfg, "signal_0").holds is False
    assert resolve_truth(cfg, "return_lag").holds is False
    dynamic = regime_cfg(signal_coefficients=((0.01,), (-0.01,)))
    result = resolve_truth(dynamic, "signal_0")
    assert result.holds is None and result.status == Status.UNRESOLVED
    assert resolve_truth(cfg, "arbitrary_expression").holds is None


def test_no_junk_label_for_nonexistent_or_planted_index():
    cfg = planted_cfg(n_signals=2, planted_signal_index=1)
    assert resolve_truth(cfg, "signal_junk", signal_index=1).holds is None
    assert resolve_truth(cfg, "signal_junk", signal_index=2).holds is None
