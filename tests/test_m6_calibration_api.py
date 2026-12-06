"""Deterministic public calibration fixtures. No generator truth crosses the API."""

from dataclasses import replace
from hashlib import sha256

import numpy as np
import pytest

from quantlab.falsification.calibration import (
    API_VERSION,
    Adjustment,
    BootstrapPlan,
    CalibrationCandidate,
    CalibrationFamily,
    Decision,
    Dependence,
    EvaluationObservations,
    Resampling,
    Studentization,
    evaluate_calibration,
)
from quantlab.falsification.calibration import (
    TestPlan as StatisticalPlan,
)


def _fixture():
    family = CalibrationFamily(
        (CalibrationCandidate("a", 1), CalibrationCandidate("b", -1)),
        "fixture-24",
        "declared paired baseline",
        "mean effect",
    )
    time = np.arange(24)
    differences = np.column_stack((np.sin(time / 2) + 0.2, np.cos(time / 3) - 0.2))
    index = np.stack([np.roll(time, -offset) for offset in range(8)])
    analysis = StatisticalPlan(
        Adjustment.ROMANO_WOLF,
        Dependence.STATIONARY_WEAK,
        0.2,
        "separate engineering fixture",
        family.estimand,
        bootstrap=BootstrapPlan(Resampling.STATIONARY, 19, 8, 5, 3),
    )
    return (
        family,
        EvaluationObservations(family.identity, tuple(range(24)), differences),
        analysis,
        index,
    )


def _bartlett_mean_se(x, lag):
    # Independent quadratic-form expression for the HAC denominator.
    center = x - x.mean(axis=0)
    positions = np.arange(len(x))
    distance = np.abs(positions[:, None] - positions[None, :])
    kernel = np.maximum(0, 1 - distance / (lag + 1))
    return np.sqrt(np.diag(center.T @ kernel @ center)) / len(x)


def test_public_api_supplied_indices_use_production_statistic_and_digest():
    family, evaluation, design, index = _fixture()
    output = evaluate_calibration(
        family, evaluation, design, seed_roots=(18,), indices=index, retain_bootstrap=True
    )
    assert API_VERSION == "1"
    assert output.family == family and output.statistical.decision == Decision.INCONCLUSIVE
    assert output.diagnostics.resampling_source == "supplied_joint_indices"
    assert output.diagnostics.completed_draws == 8
    assert (
        not output.bootstrap_statistics.flags.writeable
        and not evaluation.differences.flags.writeable
    )
    assert (
        output.statistical.bootstrap_indices_sha256
        == sha256(index.astype("<i8").tobytes()).hexdigest()
    )
    x = evaluation.differences
    expected_t = x.mean(axis=0) / _bartlett_mean_se(x, 3)
    np.testing.assert_allclose(
        [item.statistic for item in output.statistical.outcomes], expected_t, atol=1e-12
    )
    expected_draws = np.stack(
        [(x[draw].mean(axis=0) - x.mean(axis=0)) / _bartlett_mean_se(x[draw], 3) for draw in index]
    )
    np.testing.assert_allclose(output.bootstrap_statistics, expected_draws, atol=1e-12)
    assert output.reject_at_alpha == tuple(
        item.adjusted_p <= design.alpha for item in output.statistical.outcomes
    )
    assert (
        len(output.single_step_p) == len(output.simultaneous_lower_bounds) == len(family.candidates)
    )


def test_public_api_seed_replays_and_rejects_unmatched_inputs():
    family, evaluation, design, index = _fixture()
    first = evaluate_calibration(
        family, evaluation, design, seed_roots=(18,), retain_bootstrap=True
    )
    second = evaluate_calibration(
        family, evaluation, design, seed_roots=(18,), retain_bootstrap=True
    )
    assert first.statistical == second.statistical
    np.testing.assert_array_equal(first.bootstrap_statistics, second.bootstrap_statistics)
    bad = index.copy()
    bad[0, 0] = len(evaluation.origins)
    outcome = evaluate_calibration(family, evaluation, design, seed_roots=(18,), indices=bad)
    assert outcome.statistical.decision == Decision.INVALID and outcome.reject_at_alpha == (
        None,
        None,
    )
    assert (
        evaluate_calibration(family, evaluation, design, seed_roots=(19,)).statistical.decision
        == Decision.UNSUPPORTED
    )
    with pytest.raises(ValueError, match="regular ordered grid"):
        replace(evaluation, origins=(*evaluation.origins[:-1], 300))


@pytest.mark.parametrize(
    "method", [Studentization.PER_DRAW_IID_EXPERIMENTAL, Studentization.FIXED_HAC_EXPERIMENTAL]
)
def test_experimental_studentizers_are_named_and_separate(method):
    family, evaluation, design, index = _fixture()
    design = replace(design, bootstrap=replace(design.bootstrap, studentization=method))
    output = evaluate_calibration(
        family, evaluation, design, seed_roots=(18,), indices=index, retain_bootstrap=True
    )
    assert output.statistical.decision == Decision.INCONCLUSIVE
    assert method.value in output.statistical.procedure.statistic
    x = evaluation.differences
    error = (
        x.std(axis=0, ddof=1) / np.sqrt(len(x))
        if method == Studentization.PER_DRAW_IID_EXPERIMENTAL
        else _bartlett_mean_se(x, 3)
    )
    np.testing.assert_allclose(
        [item.standard_error for item in output.statistical.outcomes], error, atol=1e-12
    )
