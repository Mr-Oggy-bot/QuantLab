"""Event ordering, delay semantics, causality and the observable-only strategy boundary."""

import dataclasses

import numpy as np
import pytest

from quantlab.backtest import BacktestEngine, ExecutionConditions, ExecutionConfig, MarketPanel
from quantlab.backtest.accounting import FillContext, Portfolio, execute_orders
from quantlab.backtest.adapters import conditions_from_cost_liquidity, panel_from_synthetic
from quantlab.backtest.contracts import StrategyView
from quantlab.backtest.engine import EventQueue
from quantlab.backtest.strategies import EqualWeight, ReturnMomentum, ScheduleStrategy, SignalTilt
from quantlab.execution.costs import CostConditions, cost_for_orders
from quantlab.reproducibility.config import CostLiquidityConfig, PlantedSignalConfig
from quantlab.simulation import generate


def planted(**kw):
    base = dict(
        generator="planted_signal",
        n_periods=120,
        n_assets=4,
        n_signals=2,
        mean_return=0.0,
        volatility=0.01,
        cross_correlation=0.3,
        signal_persistence=0.9,
        innovation="gaussian",
        signal_ic=0.1,
        planted_signal_index=0,
    )
    base.update(kw)
    return PlantedSignalConfig(**base)


class Recorder:
    """Wraps a strategy and records every view it receives and every output."""

    def __init__(self, inner):
        self.inner, self.name, self.views, self.outputs = inner, inner.name, [], []

    def target_weights(self, view):
        self.views.append(view)
        w = self.inner.target_weights(view)
        self.outputs.append(None if w is None else np.array(w))
        return w


def test_event_queue_orders_by_period_phase_then_insertion():
    q = EventQueue()
    for period, phase, kind in [(2, 0, "a"), (1, 6, "b"), (1, 3, "c"), (1, 3, "d"), (0, 5, "e")]:
        q.push(period, phase, kind)
    assert [q.pop().kind for _ in range(5)] == ["e", "c", "d", "b", "a"]


@pytest.mark.parametrize("delay", [0, 1, 2, 3])
def test_delay_d_first_earns_return_t_plus_d_plus_1(delay):
    t_n, decision = 15, 5
    rng = np.random.default_rng(1)
    close = 100 * np.cumprod(1 + rng.normal(0, 0.02, (t_n, 1)), axis=0)
    sched = np.full((t_n, 1), np.nan)
    sched[decision] = 1.0
    p = MarketPanel(close, np.zeros((t_n, 1, 0)), reference_close=np.array([100.0]))
    r = BacktestEngine(p, ExecutionConditions.constant(t_n, 1), ExecutionConfig(delay=delay)).run(
        ScheduleStrategy(sched)
    )
    fill = decision + delay
    assert np.all(r.positions[:fill] == 0) and r.positions[fill, 0] > 0
    assert np.all(r.holding_pnl[: fill + 1] == 0) and r.holding_pnl[fill + 1] != 0
    expected = r.positions[fill, 0] * (close[fill + 1, 0] - close[fill, 0])
    assert r.holding_pnl[fill + 1] == pytest.approx(expected, rel=1e-14)


@pytest.mark.parametrize("strategy_cls", [SignalTilt, ReturnMomentum, EqualWeight])
def test_decisions_invariant_to_future_data(strategy_cls):
    m = generate(planted(), 3)
    p = panel_from_synthetic(m)
    cut = 60
    close = p.close.copy()
    close[cut + 1 :] *= np.linspace(0.5, 2.0, len(close) - cut - 1)[:, None]
    feats = p.features.copy()
    feats[cut + 1 :] = -feats[cut + 1 :] + 3.0
    q = dataclasses.replace(p, close=close, features=feats)
    cond = ExecutionConditions.constant(*p.close.shape, proportional_rate=1e-3)
    out = []
    for panel_ in (p, q):
        rec = Recorder(strategy_cls())
        BacktestEngine(panel_, cond, ExecutionConfig(delay=1)).run(rec)
        assert all(len(v.close) == v.t + 1 and len(v.features) == v.t + 1 for v in rec.views)
        out.append(rec.outputs[: cut + 1])
    for a, b in zip(*out, strict=True):
        np.testing.assert_array_equal(a, b)


def test_strategy_view_is_causal_and_observable_only():
    names = {f.name for f in dataclasses.fields(StrategyView)}
    assert names == {
        "t",
        "close",
        "open",
        "dividend",
        "split_factor",
        "total_returns",
        "features",
        "tradable",
        "portfolio",
    }
    m = generate(planted(n_periods=20), 9)
    rec = Recorder(EqualWeight())
    BacktestEngine(
        panel_from_synthetic(m), ExecutionConditions.constant(20, 4), ExecutionConfig()
    ).run(rec)
    view = rec.views[7]
    for arr in (view.close, view.features, view.total_returns):
        assert not arr.flags.writeable
        with pytest.raises(ValueError):
            arr[0] = 0
        with pytest.raises(ValueError):  # a strategy cannot re-enable writes on the view
            arr.flags.writeable = True
    np.testing.assert_array_equal(view.features, m.signals[:8])


def test_engine_deterministic():
    m = generate(planted(), 21)
    p = panel_from_synthetic(m)
    cond = ExecutionConditions.constant(*p.close.shape, fixed_fee=1e-5, half_spread_rate=1e-3)
    a = BacktestEngine(p, cond, ExecutionConfig()).run(SignalTilt())
    b = BacktestEngine(p, cond, ExecutionConfig()).run(SignalTilt())
    np.testing.assert_array_equal(a.nav, b.nav)
    assert a.trades == b.trades


def cost_cfg(**kw):
    base = dict(
        generator="cost_liquidity",
        underlying=planted(n_periods=80).model_dump(),
        fixed_fee_currency=0.001,
        proportional_rate=0.0005,
        full_spread_mean=0.002,
        spread_innovation_std=0.3,
        volatility_cost_coefficient=0.1,
        execution_delay=0,
    )
    base.update(kw)
    return CostLiquidityConfig(**base)


def test_adapter_panel_ignores_oracle_state_and_truth():
    a = generate(cost_cfg(), 13)
    b = generate(cost_cfg(full_spread_mean=0.02, liquidity_change_at=10), 13)
    assert not np.array_equal(a.oracle_state["full_spread"], b.oracle_state["full_spread"])
    pa, pb = panel_from_synthetic(a), panel_from_synthetic(b)
    np.testing.assert_array_equal(pa.close, pb.close)
    np.testing.assert_array_equal(pa.features, pb.features)
    np.testing.assert_array_equal(pa.features, a.signals)
    ra, rb = Recorder(SignalTilt()), Recorder(SignalTilt())
    BacktestEngine(pa, conditions_from_cost_liquidity(a), ExecutionConfig()).run(ra)
    BacktestEngine(pb, conditions_from_cost_liquidity(b), ExecutionConfig()).run(rb)
    for x, y in zip(ra.outputs, rb.outputs, strict=True):  # decisions identical...
        np.testing.assert_array_equal(x, y)
    np.testing.assert_allclose(
        np.cumprod(1 + a.returns, axis=0) * 100, pa.close, rtol=1e-13
    )  # ...prices are the total-return index of the M1 returns


def test_cost_bills_match_m1_8_cost_model():
    m = generate(cost_cfg(), 17)
    cond = conditions_from_cost_liquidity(m)
    p = panel_from_synthetic(m)
    rng = np.random.default_rng(0)
    s = m.oracle_state
    m18 = CostConditions(
        np.arange(m.n_periods),
        s["fixed_fee_currency"],
        s["proportional_rate"],
        s["full_spread"],
        s["volatility_rate"],
        0,
    )
    for f in (3, 40, 79):
        dq = rng.uniform(0.0, 0.01, 4)
        port = Portfolio(10.0, 4)
        ctx = FillContext(
            f,
            f,
            "close",
            p.close[f],
            np.ones(4, bool),
            cond.fixed_fee[f],
            cond.proportional_rate[f],
            cond.half_spread_rate[f],
            cond.volatility_rate[f],
            cond.impact_coefficient[f],
            cond.liquidity_notional[f],
            1.0,
            0.0,
        )
        recs = execute_orders(port, dq, ctx)
        ours = np.array([r.fee + r.implicit_cost for r in recs])
        bill = cost_for_orders(m18, np.array([f]), (dq * p.close[f])[None, :])
        np.testing.assert_allclose(ours, bill.total_currency[0], rtol=1e-13)


def test_next_open_rejected_for_m1_markets():
    p = panel_from_synthetic(generate(planted(n_periods=10), 1))
    assert p.open is None
    with pytest.raises(ValueError, match="open prices"):
        BacktestEngine(p, ExecutionConditions.constant(10, 4), ExecutionConfig(timing="next_open"))


def test_adapter_rejects_impossible_returns():
    m = generate(planted(n_periods=10), 1)
    bad = dataclasses.replace(m, returns=np.where(np.arange(10)[:, None] == 3, -1.0, m.returns))
    with pytest.raises(ValueError, match="nonpositive"):
        panel_from_synthetic(bad)
