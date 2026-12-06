"""Analytic counterexamples for the independent audit's corrected contracts."""

from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

import numpy as np
import pytest

from quantlab.backtest.contracts import ExecutionConditions, ExecutionConfig, MarketPanel
from quantlab.backtest.intents import NoOrder
from quantlab.discovery.language import Expr, Hypothesis, compile_hypothesis
from quantlab.discovery.ledger import Ledger, verify_ledger
from quantlab.discovery.market import MarketData
from quantlab.discovery.partitions import PartitionRole
from quantlab.discovery.scoring import _score
from quantlab.discovery.search import Budget, Candidate, assess
from quantlab.evaluation.discovery_challenge import CASES, generate_challenge
from quantlab.integration.economics import run_economic_comparison
from quantlab.integration.timing import prediction_window, require_execution_horizon
from quantlab.observations import Observations

BUDGET = Budget(16, 10000, 4, 0.75, 0.01)


def shaped(signal, label, *, role=PartitionRole.DISCOVERY):
    times = np.arange(len(signal))
    returns = np.vstack((np.zeros(signal.shape[1]), label[:-1]))
    return MarketData.from_observations(
        Observations(returns, signal[:, :, None], times, times),
        partition=role,
    )


def signal_program(market):
    return compile_hypothesis(
        Hypothesis(Expr("input", (), "signal0")), market.schema, width=len(market.instruments)
    )


def test_conflicting_assets_and_constant_signal_keep_fixed_denominator():
    x = np.array([3.0, -2, 4, -1, 0, 5, 1, -3, 2, 6])
    signal = np.column_stack((x, x, np.ones_like(x)))
    label = np.column_stack((x, -x, x))
    market = shaped(signal, label)
    result = _score(signal_program(market), market, BUDGET)
    assert result.pearson == pytest.approx(0.0, abs=1e-15)
    assert [(asset.instrument, asset.effective) for asset in result.assets] == [
        ("asset0", 9),
        ("asset1", 9),
        ("asset2", 9),
    ]
    first, second, constant = result.assets
    assert first.pearson == pytest.approx(1.0) and second.pearson == pytest.approx(-1.0)
    assert constant.status == "constant_score" and constant.pearson is None
    order = [1, 2, 0]
    permuted = shaped(signal[:, order], label[:, order])
    other = _score(signal_program(permuted), permuted, BUDGET)
    assert other.pearson == result.pearson
    assert other.cross_sectional_pearson == pytest.approx(result.cross_sectional_pearson)


@pytest.mark.parametrize(
    "discovery_sign, eval_sign, status",
    [
        (1, 1, "positive_predictability"),
        (1, -1, "sign_instability"),
        (-1, -1, "negative_predictability"),
        (-1, 0, "inconclusive"),
    ],
)
def test_assessment_uses_frozen_discovery_direction(tmp_path, discovery_sign, eval_sign, status):
    x = np.array([[2.0], [-1.0], [3.0], [0.0], [4.0], [1.0], [-2.0], [5.0], [6.0]])
    discovery = shaped(x, discovery_sign * x)
    held_out_signal = 20 - 2 * x
    # Use disjoint labels even when the assessment case is constant. The 0.5 shift
    # preserves every correlation and the constant-label abstention.
    held_out_label = 0.5 + eval_sign * held_out_signal
    assessment = shaped(held_out_signal, held_out_label, role=PartitionRole.ASSESSMENT)
    program = signal_program(discovery)
    candidate = Candidate(
        program,
        _score(program, discovery, BUDGET),
        discovery.identity,
        discovery_boundary=discovery.partition_boundary(),
    )
    path = tmp_path / "direction.jsonl"
    with Ledger(path) as ledger:
        measured = assess(candidate, assessment, BUDGET, ledger, start=0, minimum_ic=0.2)
        anchor = ledger.anchor
    verify_ledger(path, anchor)
    assert measured.direction == discovery_sign
    assert measured.directional_status == status
    assert measured.objective is None


def test_delayed_fill_changes_earned_label_and_idealized_has_no_economic_class():
    start = datetime(2025, 1, 1, tzinfo=UTC)
    sessions = [SimpleNamespace(closes=start + timedelta(days=i)) for i in (0, 1, 4)]
    config = ExecutionConfig(timing="close", delay=1)
    with pytest.raises(ValueError, match="execution horizon"):
        require_execution_horizon(1, config)
    with pytest.raises(ValueError, match="execution horizon"):
        require_execution_horizon(2, ExecutionConfig(timing="next_open", delay=0))
    window = prediction_window(sessions, 0, 2, config)
    assert window.decision == start
    assert window.execution == window.label_start == sessions[1].closes
    assert window.label_end == sessions[2].closes

    # A one-session trading gain disappears when the fill occurs after that move.
    panel = MarketPanel(np.array([[100.0], [120.0], [120.0]]), np.empty((3, 1, 0)))
    conditions = ExecutionConditions.constant(3, 1)

    class HoldCash:
        name = "hold cash"

        def decide(self, view):
            return NoOrder()

    assert panel.total_returns()[1, 0] == pytest.approx(0.20)
    assert panel.total_returns()[2, 0] == 0.0
    with pytest.raises(ValueError, match="economic evidence"):
        run_economic_comparison(
            panel, HoldCash(), ExecutionConfig(timing="close", delay=0), conditions, 1
        )


@pytest.mark.parametrize("case", CASES)
def test_challenge_dgp_is_deterministic_and_matches_independent_assignment_oracle(case):
    a, b = (generate_challenge(case, 99011, role, 32, 2) for role in (0, 1))
    replay = generate_challenge(case, 99011, 0, 32, 2)
    np.testing.assert_array_equal(a.observations.signals, replay.observations.signals)
    np.testing.assert_array_equal(a.observations.returns, replay.observations.returns)
    assert not np.array_equal(a.innovation, b.innovation)
    for path in (a, b):
        _, label = path.observations.predictive_pairs(0)
        expected = np.array(
            [
                [e + path.coefficient * s for e, s in zip(noise, driver, strict=True)]
                for noise, driver in zip(path.innovation[1:], path.oracle_driver[:-1], strict=True)
            ]
        )
        np.testing.assert_array_equal(label, expected)
    if case == "interaction":

        def matches(path):
            x = path.observations.signals
            return [
                (i, j)
                for i in range(x.shape[2])
                for j in range(i)
                if np.array_equal(x[:, :, i] * x[:, :, j], path.oracle_driver)
            ]

        assert matches(a) == matches(b) and len(matches(a)) == 1
    if case == "unstable":
        assert a.coefficient > 0 > b.coefficient
