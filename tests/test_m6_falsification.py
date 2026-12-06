"""Numerical truth cases, abstentions and the observable discovery-to-report path."""

import json
from dataclasses import replace

import numpy as np
import pytest
from hypothesis import given
from hypothesis import strategies as st
from scipy.stats import false_discovery_control, t

from quantlab.backtest import BacktestEngine, ExecutionConditions, ExecutionConfig, MarketPanel
from quantlab.backtest.strategies import CashOnly, EqualWeight
from quantlab.data.storage import canonical
from quantlab.discovery.ledger import Ledger
from quantlab.discovery.market import MarketData
from quantlab.discovery.partitions import PartitionRole
from quantlab.discovery.search import Budget, discover
from quantlab.falsification import economic, family
from quantlab.falsification import testing as stats
from quantlab.observations import Observations


@pytest.fixture(scope="module")
def multipletests_reference():
    from statsmodels.stats.multitest import multipletests

    return multipletests


@given(p=st.lists(st.floats(min_value=0, max_value=1, allow_nan=False), min_size=1, max_size=20))
@pytest.mark.oracle
def test_adjustments_match_established_references(multipletests_reference, p):
    for method in (stats.Adjustment.MARGINAL, stats.Adjustment.BONFERRONI, stats.Adjustment.HOLM):
        ref = (
            p
            if method == stats.Adjustment.MARGINAL
            else multipletests_reference(p, method=method.value)[1]
        )
        np.testing.assert_allclose(stats.adjust_pvalues(p, method), ref, rtol=2e-14, atol=1e-300)
    for method in (stats.Adjustment.BH, stats.Adjustment.BY):
        original = stats.adjust_pvalues(p, method)
        np.testing.assert_allclose(
            original, false_discovery_control(p, method=method.value), rtol=2e-14, atol=1e-300
        )
        np.testing.assert_array_equal(stats.adjust_pvalues(p[::-1], method), original[::-1])


def test_stepdown_uses_joint_maxima_ties_and_running_maximum():
    draws = [[4, 0, 0], [0, 3, 0], [0, 0, 2], [0, 0, 0]]
    result = stats.romano_wolf([3, 2, 2], draws)
    np.testing.assert_array_equal(result.exceedances, [2, 2, 2])
    np.testing.assert_array_equal(result.adjusted, [0.6, 0.6, 0.6])
    second = stats.romano_wolf([3, 2], [[8, 0], [7, 0], [0, 0]])
    np.testing.assert_array_equal(second.exceedances, [2, 0])
    np.testing.assert_array_equal(second.adjusted, [0.75, 0.75])
    np.testing.assert_array_equal(stats.romano_wolf([9], [[0], [0]]).adjusted, [1 / 3])
    with pytest.raises(ValueError, match="finite"):
        stats.romano_wolf([1], [[np.nan]])


@given(st.lists(st.integers(-3, 3), min_size=3, max_size=12), st.integers(0, 2**32 - 1))
def test_stepdown_order_equivariance_and_monotonicity(observed, seed):
    rng = np.random.default_rng(seed)
    draws = rng.integers(-3, 4, size=(13, len(observed)))
    permutation = rng.permutation(len(observed))
    original = stats.romano_wolf(observed, draws)
    permuted = stats.romano_wolf(np.asarray(observed)[permutation], draws[:, permutation])
    np.testing.assert_array_equal(permuted.adjusted, original.adjusted[permutation])
    np.testing.assert_array_equal(permuted.exceedances, original.exceedances[permutation])
    assert np.all(np.diff(original.adjusted[np.argsort(-np.asarray(observed))]) >= 0)


def _test_plan(method, *, dependence=stats.Dependence.STATIONARY_WEAK):
    block, lag = (1, 0) if method == stats.Resampling.IID else (6, 2)
    bootstrap = stats.BootstrapPlan(method, 1778, 79, block, lag) if method else None
    adjust = stats.Adjustment.ROMANO_WOLF if method else stats.Adjustment.HOLM
    return stats.TestPlan(
        adjust,
        dependence,
        0.05,
        "independent paths in fixture",
        family.ESTIMAND,
        bootstrap=bootstrap,
    )


def test_moving_block_center_includes_edges_and_partial_block():
    x = np.column_stack((np.arange(10) ** 2, np.arange(10)[::-1]))
    length = 4
    blocks = [x[start : start + length] for start in range(len(x) - length + 1)]
    exact = np.mean(
        [
            np.concatenate((a, b, c[:2])).mean(axis=0)
            for a in blocks
            for b in blocks
            for c in blocks
        ],
        axis=0,
    )
    np.testing.assert_allclose(stats._moving_center(x, length), exact, rtol=2e-14)
    assert exact[0] != pytest.approx(x[:, 0].mean())


def test_joint_null_bootstrap_discards_candidate_mean_but_preserves_noise():
    x = np.random.default_rng(52).normal(size=(65, 2))
    plan = _test_plan(stats.Resampling.MOVING).bootstrap
    raw, raw_digest = stats._replicates(x, plan)
    shifted, shifted_digest = stats._replicates(x + np.array([5, -3]), plan)
    assert raw_digest == shifted_digest
    np.testing.assert_allclose(raw, shifted, atol=8e-14, rtol=8e-14)
    assert np.std(raw[:, 0]) > 0


@pytest.mark.parametrize(
    "method", [stats.Resampling.MOVING, stats.Resampling.STATIONARY, stats.Resampling.IID]
)
def test_bootstrap_replays_and_resamples_the_family_jointly(method):
    dependence = (
        stats.Dependence.IID_GAUSSIAN
        if method == stats.Resampling.IID
        else stats.Dependence.STATIONARY_WEAK
    )
    plan = _test_plan(method, dependence=dependence)
    x = np.random.default_rng(17).normal(size=72) + 0.15
    matrix = np.column_stack((x, x))
    reference = stats.evaluate_differences(matrix, plan, seed_roots=(17,))
    assert reference.decision == stats.Decision.INCONCLUSIVE
    assert reference == stats.evaluate_differences(matrix, plan, seed_roots=(17,))
    assert reference.outcomes[0] == reference.outcomes[1]
    item = reference.outcomes[0]
    assert item.marginal_p == (1 + item.marginal_exceedances) / 80
    assert item.adjusted_p == item.marginal_p
    assert (
        reference.bootstrap_indices_sha256
        != stats.evaluate_differences(
            matrix, replace(plan, bootstrap=replace(plan.bootstrap, seed=984)), seed_roots=(17,)
        ).bootstrap_indices_sha256
    )


def test_iid_baseline_and_explicit_non_results():
    plan = _test_plan(None, dependence=stats.Dependence.IID_GAUSSIAN)
    x = np.array([[0.1], [1.2], [0.3], [1.7]])
    result = stats.evaluate_differences(x, plan)
    expected = x.mean() / (x.std(ddof=1) / np.sqrt(len(x)))
    assert result.outcomes[0].statistic == pytest.approx(expected)
    assert result.outcomes[0].marginal_p == pytest.approx(t.sf(expected, len(x) - 1))
    assert stats.evaluate_differences(x.ravel(), plan).decision == stats.Decision.INVALID
    assert stats.evaluate_differences(x[:2], plan).decision == stats.Decision.INSUFFICIENT
    assert (
        stats.evaluate_differences(np.ones_like(x), plan).decision
        == stats.Decision.NUMERICAL_FAILURE
    )
    assert (
        stats.evaluate_differences(x, replace(plan, adjustment=stats.Adjustment.BH)).decision
        == stats.Decision.UNSUPPORTED
    )
    block = _test_plan(stats.Resampling.STATIONARY)
    data = np.column_stack((np.arange(30), np.ones(30)))
    assert (
        stats.evaluate_differences(data, block, seed_roots=(17,)).decision
        == stats.Decision.NUMERICAL_FAILURE
    )
    assert (
        stats.evaluate_differences(data, block, seed_roots=(1778,)).decision
        == stats.Decision.UNSUPPORTED
    )
    assert (
        stats.evaluate_differences(
            data, replace(block, dependence_span=3), seed_roots=(17,)
        ).decision
        == stats.Decision.UNSUPPORTED
    )
    assert (
        stats.evaluate_differences(
            data, replace(block, dependence=stats.Dependence.UNSUPPORTED), seed_roots=(17,)
        ).decision
        == stats.Decision.UNSUPPORTED
    )


def _market(seed, role, *, sign=1, horizon=1):
    rng = np.random.default_rng(seed)
    signal = rng.normal(size=(72, 2, 1))
    r = rng.normal(scale=0.2, size=(72, 2))
    r[horizon:] += sign * signal[:-horizon, :, 0]
    clock = np.arange(len(r))
    return MarketData.from_observations(Observations(r, signal, clock, clock), partition=role)


def _frozen(tmp_path, *, horizon=1, assessment_sign=1):
    discovery = _market(13, PartitionRole.DISCOVERY, horizon=horizon)
    validation = _market(21, PartitionRole.VALIDATION, horizon=horizon)
    assessment = _market(34, PartitionRole.ASSESSMENT, sign=assessment_sign, horizon=horizon)
    path = tmp_path / "history.jsonl"
    with Ledger(path) as ledger:
        search = discover(
            discovery,
            ledger,
            algorithm="exhaustive",
            seed=55,
            budget=Budget(16, 100_000, 3, 0.8, 0.1),
            code_version="pinned-fixture",
            horizon=horizon,
            terminals_only=True,
        )
        anchor = ledger.anchor
    cohort = family.EvaluationCohort(
        "holdout-fixture", tuple(range(72 - horizon)), discovery.instruments
    )
    plan = replace(_test_plan(stats.Resampling.STATIONARY), dependence_span=horizon - 1)
    options = dict(
        selected=1,
        dataset_id="fixture",
        protocol_sha256="a" * 64,
        test_plan=plan,
        data_seed_roots=(13, 21, 34),
    )
    args = (search, path, anchor, discovery, validation, cohort)
    return family.freeze_family(*args, **options), assessment, args, options


def test_freeze_reads_complete_history_and_uses_frozen_predictions(tmp_path):
    frozen, assessment, args, options = _frozen(tmp_path)
    assert frozen == family.freeze_family(*args, **options)
    receipt = frozen.receipt()
    assert receipt["search"]["attempts"] == args[0].proposals
    assert len(receipt["selected"]) == 1 and frozen.explored_unique > 1
    assert frozen.identity != replace(frozen, protocol_sha256="b" * 64).identity
    report = family.assess_family(frozen, assessment)
    assert report.statistical.decision == stats.Decision.INCONCLUSIVE
    assert report.statistical.outcomes[0].effect > 0
    serialized = json.loads(canonical(report.receipt()))
    assert serialized["family_id"] == frozen.identity
    assert serialized["economic"]["status"] == "not_evaluated"
    with pytest.raises(ValueError, match="head differs"):
        family.freeze_family(
            args[0], args[1], replace(args[2], head="b" * 64), *args[3:], **options
        )
    with pytest.raises(ValueError, match="registered partitions"):
        family.freeze_family(*args[:4], assessment, args[-1], **options)


def test_frozen_orientation_detects_reversal_and_overlap_abstains(tmp_path):
    frozen, assessment, args, _ = _frozen(tmp_path, assessment_sign=-1)
    report = family.assess_family(frozen, assessment)
    assert report.diagnostics[0].sign_reversed
    assert report.statistical.outcomes[0].effect < 0
    assert family.assess_family(frozen, args[4]).statistical.decision == stats.Decision.INVALID
    discover_data = _market(13, PartitionRole.ASSESSMENT)
    assert (
        family.assess_family(frozen, discover_data).statistical.decision == stats.Decision.INVALID
    )
    validation_data = _market(21, PartitionRole.ASSESSMENT)
    assert (
        family.assess_family(frozen, validation_data).statistical.decision == stats.Decision.INVALID
    )
    smaller = assessment.prefix(64)
    assert family.assess_family(frozen, smaller).statistical.decision == stats.Decision.INSUFFICIENT


def test_economic_inputs_use_same_period_after_cost_nav(tmp_path):
    frozen, assessment, _, _ = _frozen(tmp_path, horizon=2)
    close = np.array([[100], [100], [105], [110], [102], [104]], dtype=float)
    engine = BacktestEngine(
        MarketPanel(close, np.empty((len(close), 1, 0))),
        ExecutionConditions.constant(len(close), 1, proportional_rate=0.005),
        ExecutionConfig(delay=1),
    )
    benchmark, submitted = engine.run(CashOnly()), engine.run(EqualWeight())
    args = ("fixture", "econ-interval", "5bp")
    plan = economic.EconomicPlan(
        "cash_only",
        "fixture",
        "econ-interval",
        (1, 2, 3, 4, 5),
        "5bp",
        "fixed cash",
        stats.Dependence.STATIONARY_WEAK,
        0.001,
    )
    key = frozen.candidates[0].identifier
    control = economic.EconomicTrace(*args, benchmark)
    trace = economic.EconomicTrace(*args, submitted)
    measured = economic.prepare_economic_assessment(frozen, plan, control, {key: trace})
    assert measured.report.decision == stats.Decision.INCONCLUSIVE
    assert measured.report.candidates[0].total_fees > 0
    assert not measured.differences.flags.writeable
    np.testing.assert_array_equal(
        measured.differences[:, 0], submitted.returns()[1:] - benchmark.returns()[1:]
    )
    report = family.assess_family(frozen, assessment).receipt(economic=measured.report)
    assert report["economic"]["null"] == measured.report.null
    mismatch = economic.prepare_economic_assessment(
        frozen, plan, control, {key: replace(trace, cost_model_id="other")}
    )
    assert mismatch.report.decision == stats.Decision.INVALID
