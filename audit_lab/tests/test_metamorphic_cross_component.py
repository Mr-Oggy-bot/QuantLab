"""Metamorphic and cross-component checks (Task 3).

Each invariant states its assumptions. Where a legitimate model feature breaks an invariant
(fixed fees, lots, finite liquidity, impact), the test asserts the *direction* or documents the
exception instead of asserting equality.
"""

import math

import numpy as np
import pytest

bt = pytest.importorskip("quantlab.backtest", reason="M3 not present in this subject")
from quantlab.backtest import BacktestEngine, ExecutionConditions, ExecutionConfig, MarketPanel  # noqa: E402
from quantlab.backtest.contracts import validate_target_weights  # noqa: E402
from quantlab.backtest.strategies import ConstantWeights, ScheduleStrategy  # noqa: E402


def random_panel(seed, t=50, n=3):
    rng = np.random.default_rng(seed)
    close = 40 * np.cumprod(1 + rng.normal(0, 0.02, (t, n)), axis=0)
    return MarketPanel(close, np.zeros((t, n, 0)), reference_close=close[0].copy()), rng


# Capital scaling ---------------------------------------------------------------------------------
@pytest.mark.parametrize("k", [1e-3, 7.0, 1e6])
def test_capital_scaling_with_proportional_costs_only(k):
    """Assumptions: no fixed fee, no lots, infinite liquidity, zero impact. Then every monetary
    series scales by k and every return series is unchanged (to float rounding)."""
    p, rng = random_panel(1)
    sched = rng.dirichlet(np.ones(3), 50) * 0.97
    cond = ExecutionConditions.constant(50, 3, proportional_rate=1e-3, half_spread_rate=5e-4)
    a = BacktestEngine(p, cond, ExecutionConfig(delay=1)).run(ScheduleStrategy(sched))
    b = BacktestEngine(p, cond, ExecutionConfig(delay=1, initial_cash=k)).run(
        ScheduleStrategy(sched)
    )
    np.testing.assert_allclose(b.nav, k * a.nav, rtol=1e-12)
    np.testing.assert_allclose(b.returns(), a.returns(), rtol=0, atol=1e-13)


def test_capital_scaling_exception_fixed_fee_penalises_small_accounts():
    """Documented exception: a fixed fee is not scale-free; smaller accounts must not do better."""
    p, rng = random_panel(2)
    sched = rng.dirichlet(np.ones(3), 50) * 0.97
    cond = ExecutionConditions.constant(50, 3, fixed_fee=1e-3)
    small = BacktestEngine(p, cond, ExecutionConfig(delay=1, initial_cash=1.0)).run(
        ScheduleStrategy(sched)
    )
    large = BacktestEngine(p, cond, ExecutionConfig(delay=1, initial_cash=1e4)).run(
        ScheduleStrategy(sched)
    )
    assert small.nav[-1] / 1.0 < large.nav[-1] / 1e4


# Costs never help when the executed schedule is held fixed ---------------------------------------
def test_positive_costs_do_not_improve_nav_for_a_fixed_execution_schedule():
    """Buy-and-hold executes one trade per asset; costs can only lower terminal NAV here. For
    rebalancing strategies the trade schedule itself changes with costs, so only the
    fixed-schedule identity in test_oracle_m3_execution::test_s06 is asserted there."""
    p, _ = random_panel(3)
    w = np.array([0.3, 0.3, 0.3])
    sched = np.full((50, 3), np.nan)
    sched[0] = w
    free = BacktestEngine(p, ExecutionConditions.constant(50, 3), ExecutionConfig(delay=1)).run(
        ScheduleStrategy(sched)
    )
    costly = BacktestEngine(
        p,
        ExecutionConditions.constant(50, 3, proportional_rate=1e-3, half_spread_rate=1e-3),
        ExecutionConfig(delay=1),
    ).run(ScheduleStrategy(sched))
    assert costly.nav[-1] < free.nav[-1]


# Replay determinism ------------------------------------------------------------------------------
def test_replay_reproduces_records_bit_for_bit():
    p, rng = random_panel(4)
    sched = rng.dirichlet(np.ones(3), 50) * 0.9
    cond = ExecutionConditions.constant(50, 3, fixed_fee=1e-5, proportional_rate=1e-3)
    a = BacktestEngine(p, cond, ExecutionConfig(delay=2)).run(ScheduleStrategy(sched))
    b = BacktestEngine(p, cond, ExecutionConfig(delay=2)).run(ScheduleStrategy(sched))
    assert a.trades == b.trades
    np.testing.assert_array_equal(a.nav, b.nav)


# Future information ------------------------------------------------------------------------------
def test_changing_future_prices_does_not_change_past_decisions_or_nav():
    p, _ = random_panel(5)
    close2 = p.close.copy()
    close2[30:] *= 3.0
    q = MarketPanel(close2, np.zeros((50, 3, 0)), reference_close=p.close[0].copy())
    cond = ExecutionConditions.constant(50, 3, proportional_rate=1e-3)
    a = BacktestEngine(p, cond, ExecutionConfig(delay=1)).run(ConstantWeights([0.3, 0.3, 0.3]))
    b = BacktestEngine(q, cond, ExecutionConfig(delay=1)).run(ConstantWeights([0.3, 0.3, 0.3]))
    np.testing.assert_array_equal(a.nav[:30], b.nav[:30])
    assert [t for t in a.trades if t.decision_period < 29] == [
        t for t in b.trades if t.decision_period < 29
    ]


# Cross-component: M4 optimiser targets -> M3 feasibility -----------------------------------------
def test_m4_optimiser_outputs_are_accepted_by_m3_validation():
    pf = pytest.importorskip("quantlab.research.portfolio", reason="M4 not present in this subject")
    rng = np.random.default_rng(12)
    accepted = 0
    for _ in range(200):
        n = int(rng.integers(2, 10))
        a = rng.normal(size=(n, n))
        cov = a @ a.T / n + np.diag(rng.uniform(0.01, 0.1, n))
        for tw in (pf.minimum_variance(cov), pf.equal_weight(cov)):
            validate_target_weights(np.asarray(tw.weights), n)
            accepted += 1
    assert accepted == 400


def test_m4_volatility_target_with_leverage_is_rejected_by_m3():
    pf = pytest.importorskip("quantlab.research.portfolio", reason="M4 not present in this subject")
    cov = np.diag([1e-4, 1e-4])
    tw = pf.volatility_target(cov, np.array([0.5, 0.5]), 0.02, max_gross=3.0)
    assert float(np.sum(tw.weights)) > 1
    with pytest.raises(bt.contracts.InfeasibleAllocation):
        validate_target_weights(np.asarray(tw.weights), 2)


def test_feasibility_tolerance_mismatch_is_latent():
    """AUD-X-02. M4 _checked accepts |sum-1| <= 1e-9; M3 rejects sum > 1 + 1e-12. Not observed in
    200 random optimisations (previous test) but nothing in either contract prevents it."""
    with pytest.raises(bt.contracts.InfeasibleAllocation):
        validate_target_weights(np.array([0.5, 0.5 + 5e-10]), 2)


# Cross-component: M2 total return == M3 total return for the same raw data -----------------------
def test_m2_realized_return_equals_m3_total_return_formula():
    pytest.importorskip("quantlab.data.temporal", reason="M2 not present in this subject")
    from datetime import UTC, datetime

    from quantlab.data.records import ActionCoverage, Clock, CorporateAction, PriceBar, Provenance
    from quantlab.data.temporal import TemporalIndex, realized_return

    prov = Provenance(source="audit", raw_sha256="0" * 64, locator="x", terms="synthetic")

    def at(d, h=21):
        return datetime(2026, 2, d, h, tzinfo=UTC)

    def clk(o, a, **kw):
        return Clock(observation=o, availability=a, ingestion=a, **kw)

    closes = [100.0, 51.0, 52.5, 50.0]
    divs = [0.0, 0.0, 0.4, 0.0]
    splits = [1.0, 2.0, 1.0, 1.0]
    bars, recs = [], []
    for i, c in enumerate(closes):
        b = PriceBar(
            series="X",
            clock=clk(at(i + 2), at(i + 2)),
            provenance=prov,
            start=at(i + 2, 14),
            previous_close=at(i + 1) if i else None,
            venue="XNYS",
            currency="USD",
            open=c,
            high=c,
            low=c,
            close=c,
        )
        bars.append(b)
        recs.append(b)
        if divs[i]:
            recs.append(
                CorporateAction(
                    series="X",
                    clock=clk(at(1), at(1), effective=at(i + 2, 14)),
                    provenance=prov,
                    action_id=f"d{i}",
                    action="cash_dividend",
                    amount=divs[i],
                    currency="USD",
                )
            )
        if splits[i] != 1:
            recs.append(
                CorporateAction(
                    series="X",
                    clock=clk(at(1), at(1), effective=at(i + 2, 14)),
                    provenance=prov,
                    action_id=f"s{i}",
                    action="split",
                    amount=splits[i],
                )
            )
    recs.append(ActionCoverage(series="X", clock=clk(at(5), at(5)), provenance=prov, start=at(1)))
    view = TemporalIndex(recs).at(at(6))
    m2 = [realized_return(bars[i - 1], bars[i], view)[0] for i in range(1, 4)]
    panel = MarketPanel(
        np.array(closes)[:, None],
        np.zeros((4, 1, 0)),
        reference_close=np.array([100.0]),
        dividend=np.array(divs)[:, None],
        split_factor=np.array(splits)[:, None],
    )
    m3 = panel.total_returns()[1:, 0]
    np.testing.assert_allclose(m2, m3, rtol=1e-15, atol=1e-15)
    assert math.isclose(m2[0], 2 * 51 / 100 - 1)
