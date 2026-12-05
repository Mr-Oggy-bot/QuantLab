"""Production engine vs the independent 60-digit decimal oracle (ACCEPTANCE M3: 1e-12)."""

import ast
import math
from pathlib import Path

import numpy as np
import pytest

from quantlab.backtest import BacktestEngine, ExecutionConditions, ExecutionConfig, MarketPanel
from quantlab.backtest.accounting import reconcile
from quantlab.backtest.strategies import ScheduleStrategy
from quantlab.evaluation.accounting_oracle import oracle_backtest
from tests.conftest import REPO_ROOT

TOL = 1e-12  # absolute, with NAV_0 = 1 (ACCEPTANCE_CRITERIA §M3)


def scenario(seed):
    rng = np.random.default_rng(seed)
    t_n, n = int(rng.integers(15, 41)), int(rng.integers(1, 5))
    ret = rng.normal(0.0, 0.03, (t_n, n))
    close = 20 * np.cumprod(1 + ret, axis=0)
    opens = close * (1 + rng.normal(0, 0.01, (t_n, n)))
    div = np.where(rng.random((t_n, n)) < 0.05, rng.uniform(0, 0.5, (t_n, n)), 0.0)
    split = np.where(rng.random((t_n, n)) < 0.03, rng.choice([0.5, 2.0, 3.0], (t_n, n)), 1.0)
    tradable = rng.random((t_n, n)) > 0.05
    shape = (t_n, n)
    liq = np.where(rng.random(shape) < 0.5, math.inf, rng.uniform(0.05, 2.0, shape))
    cond = ExecutionConditions(
        fixed_fee=np.full(shape, rng.choice([0.0, 1e-4, 1e-2])),
        proportional_rate=rng.uniform(0, 2e-3, shape),
        half_spread_rate=rng.uniform(0, 3e-3, shape),
        volatility_rate=rng.uniform(0, 1e-3, shape),
        impact_coefficient=rng.uniform(0, 0.2, shape),
        liquidity_notional=liq,
    )
    sched = rng.dirichlet(np.ones(n + 1), size=t_n)[:, :n]
    sched[rng.random(t_n) < 0.3] = np.nan
    timing = str(rng.choice(["close", "next_open"]))
    cfg = ExecutionConfig(
        timing=timing,  # type: ignore[arg-type]
        delay=int(rng.integers(0, 4)),
        initial_cash=1.0,
        participation_cap=float(rng.choice([1.0, 0.5])),
    )
    p = MarketPanel(
        close,
        np.zeros((t_n, n, 0)),
        reference_close=np.full(n, 20.0),
        open=opens,
        dividend=div,
        split_factor=split,
        tradable=tradable,
    )
    return p, cond, cfg, sched


def oracle_for(p, cond, cfg, sched):
    return oracle_backtest(
        p.close.tolist(),
        {t: (None if np.isnan(sched[t]).any() else sched[t].tolist()) for t in range(len(sched))},
        fixed_fee=cond.fixed_fee.tolist(),
        proportional_rate=cond.proportional_rate.tolist(),
        half_spread_rate=cond.half_spread_rate.tolist(),
        volatility_rate=cond.volatility_rate.tolist(),
        impact_coefficient=cond.impact_coefficient.tolist(),
        liquidity_notional=cond.liquidity_notional.tolist(),
        initial_cash=cfg.initial_cash,
        timing=cfg.timing,
        delay=cfg.delay,
        open_=p.open.tolist(),
        dividend=p.dividend.tolist(),
        split_factor=p.split_factor.tolist(),
        tradable=p.tradable.tolist(),
        reference_close=p.reference_close.tolist(),
        lot_size=cfg.lot_size,
        participation_cap=cfg.participation_cap,
    )


@pytest.mark.parametrize("seed", range(40))
def test_engine_matches_oracle_on_randomized_portfolios(seed):
    p, cond, cfg, sched = scenario(seed)
    r = BacktestEngine(p, cond, cfg).run(ScheduleStrategy(sched))
    o = oracle_for(p, cond, cfg, sched)
    as_f = lambda xs: np.array([float(x) for x in xs])  # noqa: E731
    np.testing.assert_allclose(r.nav, as_f(o["nav"]), rtol=0, atol=TOL)
    np.testing.assert_allclose(r.cash, as_f(o["cash"]), rtol=0, atol=TOL)
    np.testing.assert_allclose(
        r.positions, np.array([[float(x) for x in row] for row in o["positions"]]), atol=TOL
    )
    np.testing.assert_allclose(r.realized_pnl, as_f(o["realized"]), atol=TOL)
    np.testing.assert_allclose(r.unrealized_pnl, as_f(o["unrealized"]), atol=TOL)
    np.testing.assert_allclose(np.cumsum(r.fees), as_f(o["fees"]), atol=TOL)
    np.testing.assert_allclose(np.cumsum(r.dividends_received), as_f(o["dividends"]), atol=TOL)
    # Engine logs per asset; the oracle logs in execution order (sells, then buys).
    engine_fills = sorted((t.fill_period, t.asset, t.filled_qty) for t in r.trades if t.filled_qty)
    oracle_fills = sorted((f["period"], f["asset"], float(f["qty"])) for f in o["fills"])
    assert [f[:2] for f in engine_fills] == [f[:2] for f in oracle_fills]
    np.testing.assert_allclose([f[2] for f in engine_fills], [f[2] for f in oracle_fills], atol=TOL)
    violations = reconcile(r, p)
    assert max(violations.values()) <= TOL, violations


def test_randomized_suite_exercises_every_branch():
    reasons, events, delays = set(), set(), set()
    for seed in range(40):
        p, cond, cfg, sched = scenario(seed)
        r = BacktestEngine(p, cond, cfg).run(ScheduleStrategy(sched))
        reasons |= {t.reason for t in r.trades}
        events |= {t.fill_event for t in r.trades}
        delays.add(cfg.delay)
        assert r.dividends_received.sum() >= 0
    assert {"filled", "liquidity_capped", "cash_scaled", "not_tradable"} <= reasons
    assert {"open", "close"} <= events and delays == {0, 1, 2, 3}


def test_lot_rounding_agrees_with_oracle():
    p, cond, _, sched = scenario(7)
    cfg = ExecutionConfig(delay=1, initial_cash=1000.0, lot_size=1.0)
    r = BacktestEngine(p, cond, cfg).run(ScheduleStrategy(sched))
    o = oracle_for(p, cond, cfg, sched)
    np.testing.assert_allclose(r.nav, [float(x) for x in o["nav"]], atol=1e-9)
    assert np.all(np.mod(r.positions[p.split_factor.cumprod(axis=0) == 1], 1.0) == 0.0)


def test_oracle_does_not_import_engine():
    path = REPO_ROOT / "src/quantlab/evaluation/accounting_oracle.py"
    tree = ast.parse(Path(path).read_text(encoding="utf-8"))
    imported = {
        node.module if isinstance(node, ast.ImportFrom) else alias.name
        for node in ast.walk(tree)
        if isinstance(node, ast.Import | ast.ImportFrom)
        for alias in node.names
    }
    assert not any("backtest" in (m or "") or m == "numpy" for m in imported), imported
