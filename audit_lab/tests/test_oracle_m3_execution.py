"""Oracle lab, M3 execution and accounting (scenarios 4-11, 13, 14 and uncovered failure modes).

Expected values are derived by hand in the comments from the specification's economics,
and/or replayed in the exact rational ledger ``reference.ledger``. Production arithmetic is
never reused. Defects that are confirmed are kept as ``xfail(strict=True)`` with a finding ID,
so the suite stays green while the defect exists and turns red when it is fixed.
"""

import math
from fractions import Fraction

import numpy as np
import pytest

bt = pytest.importorskip("quantlab.backtest", reason="M3 not present in this subject")
from reference.ledger import Ledger  # noqa: E402

from quantlab.backtest import (  # noqa: E402
    BacktestEngine,
    ExecutionConditions,
    ExecutionConfig,
    MarketPanel,
)
from quantlab.backtest.accounting import reconcile  # noqa: E402
from quantlab.backtest.contracts import InfeasibleAllocation  # noqa: E402
from quantlab.backtest.strategies import ScheduleStrategy  # noqa: E402

TOL = 1e-12


def panel(close, **kw):
    close = np.asarray(close, dtype=float)
    if close.ndim == 1:
        close = close[:, None]
    t, n = close.shape
    return MarketPanel(close, np.zeros((t, n, 0)), reference_close=close[0].copy(), **kw)


def run(p, schedule, *, cond=None, **cfg):
    t, n = p.close.shape
    cond = cond or ExecutionConditions.constant(t, n)
    sched = np.asarray(schedule, dtype=float)
    if sched.ndim == 1:
        sched = sched[:, None]
    return BacktestEngine(p, cond, ExecutionConfig(**cfg)).run(ScheduleStrategy(sched))


def replay(result, p, n):
    """Exact ledger from the engine's own executed fills plus the panel's corporate actions."""
    led = Ledger.start(result.initial_cash, n)
    fills = {}
    for tr in result.trades:
        if tr.filled_qty:
            fills.setdefault(tr.fill_period, []).append(tr)
    navs = []
    div = p.dividend if p.dividend is not None else np.zeros_like(p.close)
    spl = p.split_factor if p.split_factor is not None else np.ones_like(p.close)
    for t in range(p.close.shape[0]):
        for i in range(n):
            if div[t, i]:
                led.dividend(i, float(div[t, i]))
            if spl[t, i] != 1:
                led.split(i, float(spl[t, i]))
        for tr in fills.get(t, []):
            led.fill(tr.asset, tr.filled_qty, tr.exec_price, tr.fee)
        navs.append(led.nav([float(x) for x in p.close[t]]))
    return led, navs


NAN = math.nan


# 4. Next-period execution -----------------------------------------------------------------
def test_s04_delay_one_fills_at_next_close_and_earns_following_return():
    # decision at t=1 (NAV 1, P_1=100) -> 0.01 shares, filled at CLOSE(2)=90, cash 0.1
    # NAV_3 = 0.1 + 0.01*120 = 1.3
    p = panel([100.0, 100.0, 90.0, 120.0])
    r = run(p, [NAN, 1.0, NAN, NAN], delay=1)
    assert r.positions[1, 0] == 0.0
    assert r.positions[2, 0] == pytest.approx(0.01, abs=TOL)
    assert r.cash[2] == pytest.approx(0.1, abs=TOL)
    assert r.nav[3] == pytest.approx(1.3, abs=TOL)


def test_s04_next_open_fills_at_open_of_t_plus_1():
    close = np.array([[100.0], [100.0], [80.0]])
    opn = np.array([[100.0], [50.0], [80.0]])
    r = run(panel(close, open=opn), [1.0, NAN, NAN], timing="next_open", delay=0)
    # decision t=0 -> 0.01 shares at OPEN(1)=50 -> cash 0.5; NAV_1 = 0.5 + 0.01*100 = 1.5
    assert r.cash[1] == pytest.approx(0.5, abs=TOL)
    assert r.nav[1] == pytest.approx(1.5, abs=TOL)


# 5. Pending orders across rebalances; 14. repeated decisions -------------------------------
def test_s05_pending_orders_are_netted_not_double_bought():
    # delay 2, target 100% every period at a constant price: one buy of 0.01 shares only.
    p = panel([100.0] * 6)
    r = run(p, [1.0] * 6, delay=2)
    filled = [tr for tr in r.trades if tr.filled_qty]
    assert len(filled) == 1 and filled[0].filled_qty == pytest.approx(0.01, abs=TOL)
    assert r.positions[-1, 0] == pytest.approx(0.01, abs=TOL)


def test_s14_repeated_identical_decisions_do_not_churn():
    p = panel(np.full((8, 2), 50.0))
    r = run(p, np.tile([0.3, 0.6], (8, 1)), delay=1)
    assert sum(1 for tr in r.trades if tr.filled_qty) == 2  # one buy per asset


# 6. Transaction-cost reconciliation ---------------------------------------------------------
def test_s06_cost_reconciliation_exact():
    # Buy 0.01 shares at mid 100 with h=5bp, c=10bp, fixed 0.001:
    # exec = 100.05, implicit = 0.01*100*0.0005 = 0.0005, fee = 0.001 + 0.01*100*0.001 = 0.002
    # cash = 1 - 0.01*100.05 - 0.002 = -0.0025 < 0  -> cash-scaled; so use target 0.5:
    # q = 0.005, exec 100.05, implicit 0.00025, fee 0.001 + 0.0005 = 0.0015
    # cash = 1 - 0.50025 - 0.0015 = 0.49825
    p = panel([100.0, 100.0, 100.0])
    cond = ExecutionConditions.constant(
        3, 1, fixed_fee=0.001, proportional_rate=0.001, half_spread_rate=0.0005
    )
    r = run(p, [0.5, NAN, NAN], cond=cond, delay=0)
    (tr,) = [t for t in r.trades if t.filled_qty]
    assert tr.exec_price == pytest.approx(100.05, abs=TOL)
    assert tr.implicit_cost == pytest.approx(0.00025, abs=TOL)
    assert tr.fee == pytest.approx(0.0015, abs=TOL)
    assert r.cash[0] == pytest.approx(0.49825, abs=TOL)
    led, navs = replay(r, p, 1)
    assert float(led.cash) == pytest.approx(r.cash[-1], abs=TOL)
    # Metamorphic: the same fills at mid without fees end exactly sum(costs) richer.
    free = Ledger.start(1, 1)
    free.fill(0, tr.filled_qty, tr.mid, 0)
    costs = Fraction(tr.fee) + Fraction(tr.filled_qty) * (
        Fraction(tr.exec_price) - Fraction(tr.mid)
    )
    assert free.nav([100.0]) - navs[-1] == costs
    assert costs > 0


# 7. Asset permutation invariance -----------------------------------------------------------
def test_s07_permuting_instruments_permutes_results_only():
    rng = np.random.default_rng(7)
    close = 100 * np.cumprod(1 + rng.normal(0, 0.02, (60, 4)), axis=0)
    sched = rng.dirichlet(np.ones(4), 60) * 0.95
    cond_kw = dict(fixed_fee=1e-5, proportional_rate=5e-4, half_spread_rate=5e-4)
    perm = [2, 0, 3, 1]
    a = run(panel(close), sched, cond=ExecutionConditions.constant(60, 4, **cond_kw), delay=1)
    b = run(
        panel(close[:, perm]),
        sched[:, perm],
        cond=ExecutionConditions.constant(60, 4, **cond_kw),
        delay=1,
    )
    np.testing.assert_allclose(b.nav, a.nav, rtol=1e-13, atol=0)
    np.testing.assert_allclose(b.positions, a.positions[:, perm], rtol=1e-12, atol=1e-15)


# 8. Corporate actions during pending execution ---------------------------------------------
def test_s08_split_and_dividend_while_order_pending():
    # t=0: decide 100% at P=100 -> 0.01 shares, delay 2 (fill at t=2).
    # t=1: 2-for-1 split (close 50).  Pending order must become 0.02 shares.
    # t=2: fill 0.02 at 45 -> cash 1 - 0.9 = 0.1.
    # t=3: dividend 1.0 per (current) share -> cash 0.1 + 0.02 = 0.12; NAV = 0.12 + 0.02*47
    close = np.array([[100.0], [50.0], [45.0], [47.0]])
    split = np.ones((4, 1))
    split[1, 0] = 2.0
    div = np.zeros((4, 1))
    div[3, 0] = 1.0
    p = panel(close, split_factor=split, dividend=div)
    r = run(p, [1.0, NAN, NAN, NAN], delay=2)
    assert r.positions[2, 0] == pytest.approx(0.02, abs=TOL)
    assert r.cash[3] == pytest.approx(0.12, abs=TOL)
    assert r.nav[3] == pytest.approx(0.12 + 0.02 * 47, abs=TOL)
    _, navs = replay(r, p, 1)
    assert float(navs[-1]) == pytest.approx(r.nav[-1], abs=TOL)


# 9. Portfolio constraint boundaries ----------------------------------------------------------
@pytest.mark.parametrize(
    ("weights", "ok"),
    [
        ([0.5, 0.5], True),
        ([0.5, 0.5 + 1e-12], True),  # within the documented 1e-12 tolerance
        ([0.5, 0.5 + 3e-12], False),
        ([1.0, -1e-300], False),  # any negative weight is a short position
        ([0.5, NAN], False),
    ],
)
def test_s09_weight_feasibility_boundary(weights, ok):
    p = panel(np.full((3, 2), 10.0))
    sched = np.array([weights, [NAN, NAN], [NAN, NAN]])
    if ok:
        r = run(p, sched, delay=0)
        assert np.all(r.cash >= 0)
    else:
        if np.isnan(weights).any():
            # A NaN in a row is the ScheduleStrategy's 'abstain' sentinel, not an order.
            r = run(p, sched, delay=0)
            assert not any(tr.filled_qty for tr in r.trades)
        else:
            with pytest.raises(InfeasibleAllocation):
                run(p, sched, delay=0)


def test_s09_full_investment_with_costs_never_overdraws_cash():
    p = panel(np.full((4, 3), 7.0))
    cond = ExecutionConditions.constant(
        4, 3, fixed_fee=1e-4, proportional_rate=1e-3, half_spread_rate=1e-3
    )
    r = run(p, np.full((4, 3), 1 / 3), cond=cond, delay=0)
    assert np.all(r.cash >= 0)
    assert any(tr.reason == "cash_scaled" for tr in r.trades)


# 10. Abstention versus liquidation ------------------------------------------------------------
class _Seq:
    name = "seq"

    def __init__(self, outputs):
        self.outputs = outputs

    def target_weights(self, view):
        out = self.outputs[view.t]
        return None if out is None else np.asarray(out, dtype=float)


def test_s10_abstention_generates_no_orders_and_zero_target_liquidates():
    p = panel(np.full((4, 2), 20.0))
    cond = ExecutionConditions.constant(4, 2)
    abstain = BacktestEngine(p, cond, ExecutionConfig(delay=0)).run(
        _Seq([[0.4, 0.4], None, None, None])
    )
    assert sum(1 for tr in abstain.trades if tr.filled_qty) == 2
    np.testing.assert_allclose(abstain.positions[-1], [0.02, 0.02], atol=TOL)
    liquidate = BacktestEngine(p, cond, ExecutionConfig(delay=0)).run(
        _Seq([[0.4, 0.4], [0.0, 0.0], None, None])
    )
    np.testing.assert_allclose(liquidate.positions[-1], [0.0, 0.0], atol=TOL)
    assert liquidate.cash[-1] == pytest.approx(1.0, abs=TOL)


def test_s10_partial_nan_target_is_rejected_not_liquidated():
    p = panel(np.full((3, 2), 20.0))
    with pytest.raises(InfeasibleAllocation):
        BacktestEngine(p, ExecutionConditions.constant(3, 2), ExecutionConfig(delay=0)).run(
            _Seq([[0.4, NAN], None, None])
        )


# 11. Missing execution prices -------------------------------------------------------------------
def test_s11_missing_price_is_rejected_at_panel_construction():
    with pytest.raises(ValueError):
        panel([100.0, NAN, 101.0])


def test_s11_untradable_at_fill_cancels_and_leaves_cash_untouched():
    trad = np.ones((3, 1), bool)
    trad[1, 0] = False  # tradable at decision (t=0) but not at the fill (t=1)
    r = run(panel([100.0, 100.0, 100.0], tradable=trad), [1.0, NAN, NAN], delay=1)
    assert all(tr.filled_qty == 0 for tr in r.trades)
    assert any(tr.reason == "not_tradable" for tr in r.trades)
    assert np.all(r.cash == 1.0)


def test_beyond_horizon_orders_are_recorded_never_filled():
    r = run(panel([100.0, 100.0]), [NAN, 1.0], delay=1)
    assert [tr.reason for tr in r.trades] == ["beyond_horizon"]
    assert r.cash[-1] == 1.0


# 13. Cash and position conservation ---------------------------------------------------------
@pytest.mark.parametrize("seed", range(6))
def test_s13_conservation_against_exact_ledger(seed):
    rng = np.random.default_rng(1000 + seed)
    t, n = 40, 3
    close = 50 * np.cumprod(1 + rng.normal(0, 0.03, (t, n)), axis=0)
    div = np.where(rng.random((t, n)) < 0.05, rng.uniform(0.1, 1.0, (t, n)), 0.0)
    split = np.where(rng.random((t, n)) < 0.03, 2.0, 1.0)
    p = panel(close, dividend=div, split_factor=split)
    cond = ExecutionConditions.constant(
        t, n, fixed_fee=1e-4, proportional_rate=1e-3, half_spread_rate=5e-4
    )
    sched = np.where(rng.random((t, 1)) < 0.3, NAN, rng.dirichlet(np.ones(n), t) * 0.9)
    r = run(p, sched, cond=cond, delay=int(seed % 3))
    led, navs = replay(r, p, n)
    np.testing.assert_allclose([float(x) for x in navs], r.nav, rtol=0, atol=1e-12)
    np.testing.assert_allclose([float(x) for x in led.shares], r.positions[-1], rtol=0, atol=1e-12)
    worst = reconcile(r, p)
    assert max(worst.values()) <= 1e-12


# Uncovered failure modes from the M3 review (§B) -------------------------------------------
@pytest.mark.xfail(
    strict=True,
    raises=AssertionError,
    reason="DEFECT CHARACTERIZATION (observed at 013b0e7); must fail once remediated: AUD-M3-01",
)
def test_f08_lot_rounding_drops_a_whole_lot_on_float_grid_error():
    """AUD-M3-01. Target 0.29*NAV/P = 29 lots of 1 share exactly; float gives 28.999999999999996."""
    p = panel([1.0, 1.0, 1.0])
    r = BacktestEngine(
        p,
        ExecutionConditions.constant(3, 1),
        ExecutionConfig(delay=0, initial_cash=100.0, lot_size=1.0),
    ).run(ScheduleStrategy(np.array([[0.29], [NAN], [NAN]])))
    assert r.positions[0, 0] == 28.0  # observed today; the economic target is 29


def test_f08_lot_rounding_reaches_exact_grid_target():
    """AUD-M3-01 regression (strict xfail until 5e5b763)."""
    p = panel([1.0, 1.0, 1.0])
    r = BacktestEngine(
        p,
        ExecutionConditions.constant(3, 1),
        ExecutionConfig(delay=0, initial_cash=100.0, lot_size=1.0),
    ).run(ScheduleStrategy(np.array([[0.29], [NAN], [NAN]])))
    assert r.positions[0, 0] == 29.0


def test_f10_rebalance_while_previous_batch_pending_nets_correctly():
    # delay 2; t=0 target 100% (0.01 sh @100), t=1 price 50 so target 1/50=0.02, projected 0.01
    # -> second batch 0.01; both fill (t=2 @50: 0.01, t=3 @50: 0.01). Final 0.02 shares.
    p = panel([100.0, 50.0, 50.0, 50.0, 50.0])
    r = run(p, [1.0, 1.0, NAN, NAN, NAN], delay=2)
    assert r.positions[-1, 0] == pytest.approx(0.02, abs=TOL)
    assert r.cash[-1] == pytest.approx(0.0, abs=1e-9)


def test_f05_tiny_nav_with_fixed_fee_never_goes_negative():
    p = panel([100.0] * 4)
    cond = ExecutionConditions.constant(4, 1, fixed_fee=0.5)
    r = BacktestEngine(p, cond, ExecutionConfig(delay=0, initial_cash=0.4)).run(
        ScheduleStrategy(np.full((4, 1), 1.0))
    )
    assert np.all(r.cash >= 0) and np.all(r.nav > 0)
    assert all(tr.filled_qty == 0 for tr in r.trades)


def test_f11_dividend_on_untradable_day_is_still_paid():
    trad = np.ones((4, 1), bool)
    trad[2, 0] = False
    div = np.zeros((4, 1))
    div[2, 0] = 2.0
    p = panel([100.0] * 4, tradable=trad, dividend=div)
    r = run(p, [0.5, NAN, NAN, NAN], delay=0)
    assert r.dividends_received[2] == pytest.approx(0.005 * 2.0, abs=TOL)


def test_f16_strategy_cannot_mutate_portfolio_snapshot():
    p = panel(np.full((3, 2), 10.0))

    class Vandal:
        name = "vandal"

        def target_weights(self, view):
            q = view.portfolio.quantities
            with pytest.raises((ValueError, AttributeError, TypeError)):
                q[0] = 1e9
            with pytest.raises(AttributeError):
                view.portfolio.cash = 1e9
            return None

    BacktestEngine(p, ExecutionConditions.constant(3, 2), ExecutionConfig()).run(Vandal())
