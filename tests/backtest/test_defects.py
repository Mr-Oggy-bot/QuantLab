"""The Phantom Alpha fault injections do exactly (and only) what they claim."""

import ast

import numpy as np
import pytest

from quantlab.backtest import BacktestEngine, ExecutionConditions, ExecutionConfig
from quantlab.backtest.adapters import panel_from_synthetic
from quantlab.backtest.defects import (
    CostOmissionEngine,
    LookAheadEngine,
    retrospective_weight_returns,
)
from quantlab.backtest.strategies import BuyAndHold, ConstantWeights, EqualWeight
from quantlab.simulation import generate
from tests.backtest.test_timing_and_leakage import Recorder, planted
from tests.conftest import REPO_ROOT


def test_production_code_never_imports_fault_injection():
    for path in (REPO_ROOT / "src/quantlab").rglob("*.py"):
        # Only the defect module itself and the Phantom Alpha campaign may touch it.
        if path.name == "defects.py" or path.as_posix().endswith("evaluation/phantom_alpha.py"):
            continue
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom | ast.Import):
                names = [getattr(node, "module", None) or ""] + [a.name for a in node.names]
                assert not any("defects" in n for n in names), path


@pytest.mark.parametrize("delay", [0, 1, 2])
def test_look_ahead_view_reveals_exactly_the_first_earned_return(delay):
    m = generate(planted(n_periods=30), 2)
    p = panel_from_synthetic(m)
    rec = Recorder(EqualWeight())
    LookAheadEngine(p, ExecutionConditions.constant(30, 4), ExecutionConfig(delay=delay)).run(rec)
    for v in rec.views:
        assert len(v.total_returns) == min(v.t + delay + 2, 30)
        if v.t + delay + 1 < 30:  # last visible return is the first one the fill earns
            np.testing.assert_array_equal(v.total_returns[-1], p.total_returns()[v.t + delay + 1])


def test_cost_omission_adds_back_exactly_the_recorded_costs():
    m = generate(planted(n_periods=40), 4)
    p = panel_from_synthetic(m)
    cond = ExecutionConditions.constant(
        40, 4, fixed_fee=1e-4, proportional_rate=1e-3, half_spread_rate=2e-3
    )
    cfg = ExecutionConfig(delay=1)
    good = BacktestEngine(p, cond, cfg).run(BuyAndHold([0.2] * 4))
    bad = CostOmissionEngine(p, cond, cfg).run(BuyAndHold([0.2] * 4))
    np.testing.assert_array_equal(good.positions, bad.positions)
    costs = np.cumsum(good.fees + good.implicit_costs)
    assert costs[-1] > 0
    np.testing.assert_allclose(bad.nav - good.nav, costs, rtol=1e-12, atol=1e-16)


def test_retrospective_weights_bias_identity_and_sign():
    m = generate(planted(n_periods=200), 6)
    p = panel_from_synthetic(m)
    good = BacktestEngine(p, ExecutionConditions.constant(200, 4), ExecutionConfig(delay=1)).run(
        ConstantWeights([0.25] * 4)
    )
    bad = retrospective_weight_returns(good, p)
    r = p.total_returns()
    prev_nav = np.concatenate([[good.initial_cash], good.nav[:-1]])
    prev_val = np.vstack([np.zeros(4), good.positions[:-1] * p.close[:-1]])
    w = prev_val / prev_nav[:, None]
    rp = (w * r).sum(axis=1)
    predicted = ((w * r * r).sum(axis=1) - rp * rp) / (1 + rp)
    np.testing.assert_allclose(bad - good.returns(), predicted, atol=1e-15)
    assert np.all(predicted >= -1e-18) and predicted.mean() > 0


def test_retrospective_weights_harmless_for_single_fully_invested_asset():
    m = generate(planted(n_assets=1, n_periods=50), 8)
    p = panel_from_synthetic(m)
    good = BacktestEngine(p, ExecutionConditions.constant(50, 1), ExecutionConfig(delay=0)).run(
        BuyAndHold([1.0])
    )
    np.testing.assert_allclose(retrospective_weight_returns(good, p), good.returns(), atol=1e-15)
