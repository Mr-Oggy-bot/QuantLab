"""Benchmark strategy weights: long-only normalisation and causal inputs."""

import numpy as np
from hypothesis import given, settings
from hypothesis import strategies as st

from quantlab.backtest import BacktestEngine, ExecutionConditions, ExecutionConfig, reconcile
from quantlab.backtest.adapters import panel_from_synthetic
from quantlab.backtest.strategies import (
    BuyAndHold,
    CashOnly,
    EqualWeight,
    ReturnMomentum,
    SignalTilt,
    normalize_long_only,
)
from quantlab.simulation import generate
from tests.backtest.test_timing_and_leakage import planted


@settings(max_examples=300, deadline=None)
@given(st.lists(st.floats(-5, 5, allow_nan=False), min_size=1, max_size=12))
def test_normalize_long_only_sums_to_one_and_preserves_proportions(raw):
    w = normalize_long_only(raw)
    pos = np.clip(raw, 0, None)
    assert np.all(w >= 0)
    if pos.sum() > 0:
        assert abs(w.sum() - 1.0) <= 1e-12
        np.testing.assert_allclose(w * pos.sum(), pos, rtol=1e-12, atol=1e-300)
    else:
        assert np.all(w == 0)


def test_benchmarks_run_with_identities_on_m1_market():
    m = generate(planted(n_periods=200), 31)
    p = panel_from_synthetic(m)
    cond = ExecutionConditions.constant(*p.close.shape, proportional_rate=5e-4)
    for strategy in (
        CashOnly(),
        EqualWeight(),
        SignalTilt(),
        ReturnMomentum(),
        BuyAndHold([0.25] * 4),
    ):
        r = BacktestEngine(p, cond, ExecutionConfig(delay=1)).run(strategy)
        assert max(reconcile(r, p).values()) <= 1e-12
        assert np.all(r.cash >= 0) and np.all(r.positions >= 0)
        assert np.all(r.gross_exposure <= 1 + 1e-12)
    cash = BacktestEngine(p, cond, ExecutionConfig()).run(CashOnly())
    np.testing.assert_array_equal(cash.nav, 1.0)
