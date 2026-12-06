"""Partition counterexamples built independently of the overlap implementation."""

import json

import numpy as np
import pytest

from quantlab.discovery.ledger import Ledger
from quantlab.discovery.market import MarketData
from quantlab.discovery.partitions import ObservationLineage, PartitionRole
from quantlab.discovery.search import Budget, assess, discover
from quantlab.observations import Observations

BUDGET = Budget(8, 150_000, 4, 0.75, 0.01)


def _market(returns, predictors, role=PartitionRole.DISCOVERY, lineage=None, signal_names=None):
    local = np.arange(len(returns))
    return MarketData.from_observations(
        Observations(returns, predictors, local, local),
        partition=role,
        lineage=lineage,
        signal_names=signal_names,
    )


def _panel(pre=1, post=1):
    rng = np.random.default_rng(412)
    x = rng.normal(size=(180, 2, 3))
    rate = np.full((len(x) - 1, 1), post)
    rate[:69] = pre
    y = rng.normal(0, 0.1, size=x.shape[:2])
    y[1:] += rate * x[:-1, :, 0]
    return y, x


def _discover(market, ledger, warmup=0):
    result = discover(
        market,
        ledger,
        algorithm="exhaustive",
        seed=91,
        budget=BUDGET,
        horizon=1,
        start=warmup,
        code_version="partition-engineering-fixture",
        terminals_only=True,
    )
    return next(
        candidate for candidate in result.ranked if candidate.program.inputs == ("signal0",)
    )


@pytest.mark.parametrize(
    "transform", ["append", "rescale", "drop", "reorder", "rename", "roster_order"]
)
def test_reused_labels_are_refused_after_unrelated_predictor_changes(tmp_path, transform):
    y, x = _panel()
    discovery = _market(y[:70], x[:70])
    names = None
    if transform == "append":
        changed = np.concatenate((x, x[:, :, 2:] + 5.0), axis=2)
    elif transform == "rescale":
        changed = x.copy()
        changed[:, :, 1] *= 10
    elif transform == "drop":
        changed = x[:, :, :2]
    elif transform == "reorder":
        changed = x[:, :, [0, 2, 1]]
    elif transform == "rename":
        changed = x
        names = ("signal0", "renamed_unused_predictor", "signal2")
    else:
        y, changed = y[:, ::-1], x[:, ::-1]
    assessment = _market(y, changed, PartitionRole.ASSESSMENT, signal_names=names)
    with Ledger(tmp_path / "attempts.jsonl") as ledger:
        selected = _discover(discovery, ledger)
        anchor = ledger.anchor
        with pytest.raises(ValueError, match="overlapping observable rows in labels"):
            assess(selected, assessment, BUDGET, ledger, start=0)
        assert anchor == ledger.anchor


def test_declared_source_interval_overlap_survives_label_and_roster_transforms(tmp_path):
    y, x = _panel()
    a = ObservationLineage("fixture generator", "same-tape", ("X", "Y"), tuple(range(70)))
    b = ObservationLineage("fixture export", "same-tape", ("Y", "X"), tuple(range(40, 180)))
    discovery = _market(y[:70], x[:70], lineage=a)
    assessment = _market(y[40:, ::-1] * 10, x[40:, ::-1], PartitionRole.ASSESSMENT, b)
    with Ledger(tmp_path / "attempts.jsonl") as ledger:
        selected = _discover(discovery, ledger)
        with pytest.raises(ValueError, match="overlapping source label intervals"):
            assess(selected, assessment, BUDGET, ledger, start=0)


@pytest.mark.parametrize(
    ("pre", "post", "direction", "status"),
    [
        (1, 1, 1, "positive_predictability"),
        (1, -1, 1, "sign_instability"),
        (-1, -1, -1, "negative_predictability"),
        (-1, 1, -1, "sign_instability"),
    ],
)
def test_m5_direction_and_receipts_with_shared_historical_context(
    tmp_path, pre, post, direction, status
):
    y, x = _panel(pre, post)
    discovery, validation, assessment = _market(y, x).chronological_partitions(
        discovery_stop=70,
        validation_stop=120,
        horizon=1,
        embargo=3,
        feature_context=60,
    )
    assert int(assessment.origins[0]) < int(discovery.origins[-1])
    index, observed_labels = assessment.predictive_rows(1)
    assert tuple(assessment.origins[index]) == tuple(range(123, 179))
    np.testing.assert_array_equal(observed_labels, y[124:])
    assert validation.partition_boundary().last < int(assessment.origins[index[0]])
    path = tmp_path / "attempts.jsonl"
    with Ledger(path) as ledger:
        selected = _discover(discovery, ledger)
        measured = assess(selected, assessment, BUDGET, ledger, start=0, minimum_ic=0.08)
        high_floor = assess(selected, assessment, BUDGET, ledger, start=0, minimum_ic=1.0)
    expected = np.mean([np.corrcoef(x[123:-1, i, 0], y[124:, i])[0, 1] for i in range(2)])
    assert selected.score.direction == measured.direction == direction
    assert measured.pearson == pytest.approx(expected, abs=1e-15)
    assert measured.oriented_pearson == pytest.approx(direction * expected, abs=1e-15)
    assert measured.directional_status == status and high_floor.directional_status == "inconclusive"
    events = [json.loads(row) for row in path.read_text(encoding="utf-8").splitlines()]
    assert all(
        event["payload"]["evidence"]["objective"] is None
        for event in events
        if event["event"] == "assessment_finished"
    )
    assert selected.score.objective is not None
