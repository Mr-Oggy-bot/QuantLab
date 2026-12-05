"""Deterministic accounting examples with hand-derived expected values (spec §4-§5).

Each expected number is derived in the comment beside it, not taken from the engine.
"""

import math

import numpy as np
import pytest

from quantlab.backtest import (
    BacktestEngine,
    ExecutionConditions,
    ExecutionConfig,
    InfeasibleAllocation,
    MarketPanel,
    reconcile,
)
from quantlab.backtest.accounting import FillContext, Portfolio, execute_orders
from quantlab.backtest.strategies import BuyAndHold, ConstantWeights, ScheduleStrategy

ABS = 1e-12


def panel(close, **kw):
    close = np.asarray(close, dtype=float)
    if close.ndim == 1:
        close = close[:, None]
    for key in ("open", "dividend", "split_factor"):
        if key in kw and kw[key] is not None:
            kw[key] = np.asarray(kw[key], dtype=float).reshape(close.shape)
    return MarketPanel(close, np.zeros((*close.shape, 0)), **kw)


def run(p, strategy, cash, delay=0, cond=None, **cfg):
    cond = cond or ExecutionConditions.constant(*p.close.shape)
    config = ExecutionConfig(initial_cash=cash, delay=delay, **cfg)
    result = BacktestEngine(p, cond, config).run(strategy)
    bad = {k: v for k, v in reconcile(result, p).items() if v > ABS * max(1.0, cash)}
    assert not bad, bad
    return result


def test_buy_and_hold_zero_cost():
    # cash 1000, w=1 at P0=10 -> 100 shares; NAV = 100 * P_t = 1000, 1200, 900.
    r = run(panel([10, 12, 9]), BuyAndHold([1.0]), 1000.0)
    np.testing.assert_allclose(r.nav, [1000, 1200, 900], rtol=0, atol=ABS * 1000)
    np.testing.assert_allclose(r.returns(), [0.0, 0.2, -0.25], atol=1e-15)
    assert r.unrealized_pnl[-1] == pytest.approx(-100, abs=1e-9)  # 100*(9-10)
    assert r.realized_pnl[-1] == 0.0 and r.fees.sum() == 0.0


def test_known_fees_and_insufficient_cash():
    # Want 10 shares at 10. Cost 10*10*(1+0.01) + fixed 1 = 102 > 100 cash, so buys scale by
    # lambda = (100-1)/101: q = 990/101; fee = 1 + q*10*0.01; NAV = 10 q = 9900/101.
    cond = ExecutionConditions.constant(2, 1, fixed_fee=1.0, proportional_rate=0.01)
    r = run(panel([10, 10]), BuyAndHold([1.0]), 100.0, cond=cond)
    q = 990 / 101
    assert r.positions[0, 0] == pytest.approx(q, rel=1e-14)
    assert r.fees[0] == pytest.approx(1 + q * 0.1, rel=1e-14)
    assert 0.0 <= r.cash[0] < 1e-12
    assert r.nav[1] == pytest.approx(9900 / 101, abs=1e-12 * 100)
    assert r.trades[0].reason == "cash_scaled"


def test_delayed_execution_versus_instantaneous():
    # Decide at t=0 (P=10): order 10 shares. Delay 1 fills at P1=11: cost 110 > 100,
    # so q = 100/11, NAV2 = 1200/11. Delay 0 fills at 10: 10 shares, NAV2 = 120.
    late = run(panel([10, 11, 12]), BuyAndHold([1.0]), 100.0, delay=1)
    now = run(panel([10, 11, 12]), BuyAndHold([1.0]), 100.0, delay=0)
    assert late.positions[0, 0] == 0.0 and late.nav[0] == 100.0
    assert late.positions[1, 0] == pytest.approx(100 / 11, rel=1e-14)
    assert late.nav[2] == pytest.approx(1200 / 11, rel=1e-14)
    assert now.nav[2] == pytest.approx(120.0, rel=1e-14)
    assert late.trades[0].decision_period == 0 and late.trades[0].fill_period == 1


def test_multi_asset_rebalance_realized_and_unrealized():
    # t0: P=(10,20), w=(.5,.5), cash 100 -> q=(5, 2.5). t1: P=(20,20), NAV=150 ->
    # targets 75 each -> q=(3.75, 3.75): sell 1.25 A at 20 (realized 1.25*10=12.5),
    # buy 1.25 B at 20 (avg cost stays 20). Unrealized = 3.75*(20-10) = 37.5.
    r = run(panel([[10, 20], [20, 20]]), ConstantWeights([0.5, 0.5]), 100.0)
    np.testing.assert_allclose(r.positions[1], [3.75, 3.75], rtol=1e-14)
    assert r.nav[1] == pytest.approx(150.0, rel=1e-14)
    assert r.realized_pnl[1] == pytest.approx(12.5, rel=1e-13)
    assert r.unrealized_pnl[1] == pytest.approx(37.5, rel=1e-13)
    np.testing.assert_allclose(r.gross_exposure, [1.0, 1.0], atol=1e-15)


def test_complete_liquidation():
    # Buy 10 at 10, sell everything at 15: realized 50, cash 150, no position.
    sched = np.array([[1.0], [0.0]])
    r = run(panel([10, 15]), ScheduleStrategy(sched), 100.0)
    assert r.positions[1, 0] == 0.0
    assert r.cash[1] == pytest.approx(150.0, rel=1e-15)
    assert r.realized_pnl[1] == pytest.approx(50.0, rel=1e-14)
    assert r.unrealized_pnl[1] == 0.0


@pytest.mark.parametrize("costly", [False, True])
def test_constant_price_paths(costly):
    # With constant prices, holding P&L is zero, so NAV_T = NAV_0 - fees - implicit exactly.
    rng = np.random.default_rng(11)
    t_n, n = 30, 3
    sched = rng.dirichlet(np.ones(n + 1), size=t_n)[:, :n]
    cond = ExecutionConditions.constant(
        t_n, n, proportional_rate=1e-3 * costly, half_spread_rate=2e-3 * costly
    )
    r = run(panel(np.full((t_n, n), 50.0)), ScheduleStrategy(sched), 1.0, cond=cond)
    assert np.all(r.holding_pnl == 0.0)
    expected = 1.0 - r.fees.sum() - r.implicit_costs.sum()
    assert r.nav[-1] == pytest.approx(expected, abs=1e-14)
    if not costly:
        np.testing.assert_allclose(r.nav, 1.0, atol=1e-15)
    else:
        assert r.fees.sum() > 0 and r.implicit_costs.sum() > 0


def test_zero_return_market_zero_cost_any_schedule_is_flat():
    rng = np.random.default_rng(5)
    sched = rng.dirichlet(np.ones(3), size=40)[:, :2]
    r = run(panel(np.full((40, 2), 7.0)), ScheduleStrategy(sched), 3.0, delay=2)
    np.testing.assert_allclose(r.nav, 3.0, rtol=0, atol=1e-14)


def test_dividend_and_split_fixture():
    # t0 buy 10 @10. t1: dividend .5/share (cash +5), close 9.5 -> NAV 5+95 = 100;
    # total return (9.5+.5)/10-1 = 0. t2: split 2:1 -> q=20, avg cost 5, close 5 -> NAV 105.
    p = panel([10, 9.5, 5], dividend=[0, 0.5, 0], split_factor=[1, 1, 2])
    r = run(p, BuyAndHold([1.0]), 100.0)
    np.testing.assert_allclose(r.nav, [100, 100, 105], rtol=1e-15)
    np.testing.assert_allclose(r.dividends_received, [0, 5, 0], rtol=1e-15)
    np.testing.assert_allclose(r.positions[:, 0], [10, 10, 20], rtol=1e-15)
    np.testing.assert_allclose(r.holding_pnl, [0, 0, 5], atol=1e-13)
    np.testing.assert_allclose(p.total_returns()[1:, 0], [0.0, 10 / 9.5 - 1], rtol=1e-15)
    assert r.unrealized_pnl[2] == pytest.approx(0.0, abs=1e-13)  # 20 * (5 - 5)


def test_next_open_execution():
    # Decide at close 0 (P=10): 10 shares. Fill at OPEN(1)=11: q = 100/11.
    # NAV1 = 12 q = 1200/11; trading P&L at t1 = q (12 - 11) = 100/11.
    p = panel([10, 12, 12], open=[10, 11, 12])
    r = run(p, BuyAndHold([1.0]), 100.0, delay=0, timing="next_open")
    assert r.trades[0].fill_event == "open" and r.trades[0].fill_period == 1
    assert r.nav[1] == pytest.approx(1200 / 11, rel=1e-14)
    assert r.trading_pnl[1] == pytest.approx(100 / 11, rel=1e-14)


def test_next_open_rejected_without_open_prices():
    with pytest.raises(ValueError, match="open prices"):
        BacktestEngine(
            panel([10, 11]),
            ExecutionConditions.constant(2, 1),
            ExecutionConfig(timing="next_open"),
        )


def test_liquidity_cap_and_lot_rounding():
    # Liquidity 50 currency at P=10 caps the 10-share order at 5 shares.
    cond = ExecutionConditions.constant(2, 1, liquidity_notional=50.0)
    r = run(panel([10, 10]), BuyAndHold([1.0]), 100.0, cond=cond)
    assert r.positions[0, 0] == 5.0 and r.trades[0].reason == "liquidity_capped"
    # Lot 1 share: 105 cash / 10 -> floor(10.5) = 10 shares, 5 cash idle.
    lot = run(panel([10, 10]), BuyAndHold([1.0]), 105.0, lot_size=1.0)
    assert lot.positions[0, 0] == 10.0 and lot.cash[0] == pytest.approx(5.0)


def _ctx(n=1, **kw):
    base = dict(
        decision_period=0,
        fill_period=0,
        fill_event="close",
        mid=np.full(n, 10.0),
        tradable=np.ones(n, bool),
        fixed_fee=np.zeros(n),
        proportional_rate=np.zeros(n),
        half_spread_rate=np.zeros(n),
        volatility_rate=np.zeros(n),
        impact_coefficient=np.zeros(n),
        liquidity_notional=np.full(n, math.inf),
        participation_cap=1.0,
        lot_size=0.0,
    )
    base.update(kw)
    return FillContext(**base)


def test_nonnegative_position_constraint_caps_sales():
    port = Portfolio(0.0, 1)
    port.q[0], port.avg_cost[0] = 2.0, 10.0
    (rec,) = execute_orders(port, np.array([-5.0]), _ctx())
    assert rec.filled_qty == -2.0 and rec.reason == "position_capped"
    assert port.q[0] == 0.0 and port.cash == pytest.approx(20.0)


def test_sale_rejected_when_fee_exceeds_cash():
    port = Portfolio(0.0, 1)
    port.q[0], port.avg_cost[0] = 0.01, 10.0
    (rec,) = execute_orders(port, np.array([-0.01]), _ctx(fixed_fee=np.ones(1)))
    assert rec.filled_qty == 0.0 and rec.reason == "fee_exceeds_cash" and rec.fee == 0.0
    assert port.cash == 0.0 and port.q[0] == 0.01


def test_spread_and_impact_execution_prices():
    # Buy 2 at mid 10, half spread 1%, impact 0.5 * (20/100) = 10% -> X = 10*1.11 = 11.1.
    port = Portfolio(100.0, 1)
    (rec,) = execute_orders(
        port,
        np.array([2.0]),
        _ctx(
            half_spread_rate=np.full(1, 0.01),
            impact_coefficient=np.full(1, 0.5),
            liquidity_notional=np.full(1, 100.0),
        ),
    )
    assert rec.exec_price == pytest.approx(11.1, rel=1e-15)
    assert rec.implicit_cost == pytest.approx(2 * 1.1, rel=1e-14)
    assert port.cash == pytest.approx(100 - 22.2, rel=1e-15)


@pytest.mark.parametrize(
    "weights", [[0.7, 0.7], [-0.1, 0.5], [np.nan, 0.1], [0.5], [1.0 + 1e-9, 0.0]]
)
def test_infeasible_targets_rejected(weights):
    with pytest.raises(InfeasibleAllocation):
        run(panel([[10, 10], [10, 10]]), ConstantWeights(weights), 1.0)
