"""Deterministic event-driven backtest engine (spec §3).

Events are keyed (period, phase, sequence). The engine never vectorises across time:
every fill, corporate action and valuation happens at an explicit event, so every
reported number can be traced to an event in the trade log or period report.
"""

from __future__ import annotations

import heapq
import itertools
import math
from dataclasses import dataclass
from typing import NamedTuple

import numpy as np

from quantlab.backtest.accounting import (
    MIN_TRADE_FRACTION,
    FillContext,
    Portfolio,
    _target_lot,
    execute_orders,
)
from quantlab.backtest.contracts import (
    ENGINE_VERSION,
    TYPED_ENGINE_VERSION,
    BacktestResult,
    ExecutionConditions,
    ExecutionConfig,
    MarketPanel,
    PortfolioSnapshot,
    Strategy,
    StrategyView,
    TradeRecord,
    readonly,
    validate_target_weights,
)
from quantlab.backtest.intents import (
    CancelPending,
    DecisionView,
    InstructionRecord,
    IntentStrategy,
    Liquidate,
    NoOrder,
    TargetAllocation,
    ZeroExposure,
    validate_allocation,
)

PHASE_OPEN_CORPORATE = 0
PHASE_OPEN_FILL = 1
PHASE_CLOSE_FILL = 2
PHASE_DECISION = 3
PHASE_SUBMIT = 4
PHASE_SAME_CLOSE_FILL = 5
PHASE_MARK = 6


class Event(NamedTuple):
    """Ordered as a tuple: (period, phase, sequence) decide; sequence is unique."""

    period: int
    phase: int
    sequence: int
    kind: str
    payload: object = None


class EventQueue:
    """Min-heap on (period, phase, sequence); ties broken by insertion order."""

    def __init__(self) -> None:
        self._heap: list[Event] = []
        self._counter = itertools.count()

    def push(self, period: int, phase: int, kind: str, payload: object = None) -> None:
        heapq.heappush(self._heap, Event(period, phase, next(self._counter), kind, payload))

    def pop(self) -> Event:
        return heapq.heappop(self._heap)

    def __len__(self) -> int:
        return len(self._heap)


@dataclass(eq=False)
class OrderBatch:
    decision_period: int
    fill_period: int
    quantities: np.ndarray
    cancelled: bool = False


class BacktestEngine:
    def __init__(
        self, panel: MarketPanel, conditions: ExecutionConditions, config: ExecutionConfig
    ) -> None:
        if conditions.fixed_fee.shape != panel.close.shape:
            raise ValueError("execution conditions must match the panel's (T,N)")
        if config.timing == "next_open" and panel.open is None:
            raise ValueError("next_open timing requires open prices; none supplied")
        self.panel = panel
        self.conditions = conditions
        self.config = config
        self._returns = readonly(panel.total_returns())

    # -- information boundary -------------------------------------------------------
    def _view(self, t: int, portfolio: Portfolio) -> StrategyView:
        """F_t only: rows 0..t. No execution conditions or truth.

        Slices are zero-copy views of non-writeable panel arrays, so they are themselves
        non-writeable and cannot be made writeable (tested).
        """
        p = self.panel
        end = t + 1
        return StrategyView(
            t=t,
            close=p.close[:end],
            open=None if p.open is None else p.open[:end],
            dividend=p.dividend[:end],
            split_factor=p.split_factor[:end],
            total_returns=self._returns[:end],
            features=p.features[:end],
            tradable=p.tradable[:end],
            portfolio=PortfolioSnapshot(
                portfolio.cash, readonly(portfolio.q), portfolio.value(p.close[t])
            ),
        )

    def _fill_context(self, batch: OrderBatch, event: str) -> FillContext:
        f = batch.fill_period
        c = self.conditions
        mid = self.panel.open[f] if event == "open" else self.panel.close[f]
        return FillContext(
            decision_period=batch.decision_period,
            fill_period=f,
            fill_event=event,
            mid=mid,
            tradable=self.panel.tradable[f],
            fixed_fee=c.fixed_fee[f],
            proportional_rate=c.proportional_rate[f],
            half_spread_rate=c.half_spread_rate[f],
            volatility_rate=c.volatility_rate[f],
            impact_coefficient=c.impact_coefficient[f],
            liquidity_notional=c.liquidity_notional[f],
            participation_cap=self.config.participation_cap,
            lot_size=self.config.lot_size,
        )

    def _execute_orders(self, portfolio, quantities, ctx):
        """Fill hook (spec §4); overridden only by labelled fault-injection subclasses."""
        return execute_orders(portfolio, quantities, ctx)

    def _is_decision_period(self, t: int) -> bool:
        k = t - self.config.first_decision
        return k >= 0 and k % self.config.rebalance_every == 0

    def _orders_from_targets(
        self, t: int, w: np.ndarray, portfolio: Portfolio, pending: list[OrderBatch]
    ) -> np.ndarray:
        price = self.panel.close[t]
        nav = portfolio.value(price)
        projected = portfolio.q.copy()
        for b in pending:
            projected += b.quantities
        dq = w * nav / price - projected
        dq[np.abs(dq) * price <= MIN_TRADE_FRACTION * nav] = 0.0
        lot = self.config.lot_size
        if not lot:
            return dq
        return np.array(
            [
                _target_lot(w[i], nav, price[i], projected[i], lot) if x else 0.0
                for i, x in enumerate(dq)
            ]
        )

    # -- main loop ------------------------------------------------------------------
    def run(self, strategy: Strategy) -> BacktestResult:
        if self.panel.execution_marks_only:
            raise ValueError("execution marks are restricted to the typed decision interface")
        return self._run(strategy, typed=False)

    def run_intents(self, strategy: IntentStrategy) -> BacktestResult:
        return self._run(strategy, typed=True)

    def _run(self, strategy: Strategy | IntentStrategy, *, typed: bool) -> BacktestResult:
        p, cfg = self.panel, self.config
        t_n, n = p.close.shape
        port = Portfolio(cfg.initial_cash, n)
        queue = EventQueue()
        for t in range(t_n):
            queue.push(t, PHASE_OPEN_CORPORATE, "corporate")
            if self._is_decision_period(t):
                queue.push(t, PHASE_DECISION, "decision")
            queue.push(t, PHASE_MARK, "mark")
        pending: list[OrderBatch] = []
        trades: list[TradeRecord] = []
        decisions: list[int] = []
        instructions: list[InstructionRecord] = []
        rec = {
            k: np.zeros(t_n)
            for k in (
                "nav",
                "cash",
                "gross",
                "net",
                "holding",
                "trading",
                "fees",
                "implicit",
                "dividends",
                "notional",
                "turnover",
                "realized",
                "unrealized",
            )
        }
        positions = np.zeros((t_n, n))
        period_trades: list[TradeRecord] = []
        q_start = np.zeros(n)
        prev_close = p.reference_close if p.reference_close is not None else p.close[0]
        prev_nav = cfg.initial_cash
        fees_before = 0.0
        last_period = -1
        while queue:
            ev = queue.pop()
            if ev.period < last_period:
                raise RuntimeError("event queue went backwards in time")
            last_period = ev.period
            t = ev.period
            if ev.kind == "corporate":
                q_start = port.q.copy()
                fees_before = port.fees
                period_trades = []
                rec["dividends"][t] = port.apply_corporate_actions(p.dividend[t], p.split_factor[t])
                for b in pending:
                    b.quantities = b.quantities * p.split_factor[t]
            elif ev.kind in ("fill_open", "fill_close"):
                batch: OrderBatch = ev.payload  # type: ignore[assignment]
                if batch.cancelled:
                    continue
                pending.remove(batch)
                event = "open" if ev.kind == "fill_open" else "close"
                fills = self._execute_orders(
                    port, batch.quantities, self._fill_context(batch, event)
                )
                period_trades.extend(fills)
                trades.extend(fills)
            elif ev.kind == "decision":
                decisions.append(t)
                if typed:
                    decision = strategy.decide(DecisionView(t, p.instrument_ids))
                    if isinstance(decision, (CancelPending, Liquidate)):
                        for batch in pending:
                            batch.cancelled = True
                            trades.extend(
                                TradeRecord(
                                    batch.decision_period,
                                    batch.fill_period,
                                    "none",
                                    int(i),
                                    float(batch.quantities[i]),
                                    0.0,
                                    math.nan,
                                    math.nan,
                                    0.0,
                                    0.0,
                                    "pending_cancelled",
                                    t,
                                )
                                for i in np.flatnonzero(batch.quantities)
                            )
                        pending.clear()
                    audit = None
                    if isinstance(decision, TargetAllocation):
                        audit = validate_allocation(decision, p.instrument_ids)
                        w = np.asarray(audit.submitted)
                    elif isinstance(decision, (Liquidate, ZeroExposure)):
                        w = np.zeros(n)
                    elif isinstance(decision, (NoOrder, CancelPending)):
                        w = None
                    else:
                        raise TypeError("expected a typed execution instruction")
                    reason = decision.reason if isinstance(decision, NoOrder) else None
                    instructions.append(
                        InstructionRecord(t, type(decision).__name__, reason, audit)
                    )
                else:
                    w = strategy.target_weights(self._view(t, port))
                if w is None:
                    continue
                w = validate_target_weights(w, n)
                dq = self._orders_from_targets(t, w, port, pending)
                if not np.any(dq):
                    continue
                fill_t = cfg.fill_period(t)
                if fill_t >= t_n:  # beyond the horizon: recorded, never filled
                    trades.extend(
                        TradeRecord(
                            t,
                            fill_t,
                            "none",
                            int(i),
                            float(dq[i]),
                            0.0,
                            math.nan,
                            math.nan,
                            0.0,
                            0.0,
                            "beyond_horizon",
                        )
                        for i in np.flatnonzero(dq)
                    )
                    continue
                batch = OrderBatch(t, fill_t, dq)
                pending.append(batch)
                if cfg.timing == "next_open":
                    queue.push(fill_t, PHASE_OPEN_FILL, "fill_open", batch)
                elif fill_t == t:
                    queue.push(fill_t, PHASE_SAME_CLOSE_FILL, "fill_close", batch)
                else:
                    queue.push(fill_t, PHASE_CLOSE_FILL, "fill_close", batch)
            elif ev.kind == "mark":
                price = p.close[t]
                nav = port.value(price)
                invested = port.q * price
                rec["nav"][t] = nav
                rec["cash"][t] = port.cash
                rec["gross"][t] = float(np.abs(invested).sum() / nav)
                rec["net"][t] = float(invested.sum() / nav)
                rec["holding"][t] = float(
                    q_start @ (p.split_factor[t] * price + p.dividend[t] - prev_close)
                )
                filled = [tr for tr in period_trades if tr.filled_qty]
                rec["trading"][t] = sum(
                    tr.filled_qty * (price[tr.asset] - tr.exec_price) - tr.fee for tr in filled
                )
                rec["fees"][t] = port.fees - fees_before
                rec["implicit"][t] = sum(tr.implicit_cost for tr in filled)
                rec["notional"][t] = sum(abs(tr.filled_qty) * tr.mid for tr in filled)
                rec["turnover"][t] = rec["notional"][t] / prev_nav
                rec["realized"][t] = port.realized
                rec["unrealized"][t] = port.unrealized(price)
                positions[t] = port.q
                prev_close = price
                prev_nav = nav
            else:  # pragma: no cover - defensive
                raise RuntimeError(f"unknown event {ev.kind}")
        frozen = {k: readonly(v) for k, v in rec.items()}
        return BacktestResult(
            strategy=getattr(strategy, "name", type(strategy).__name__),
            nav=frozen["nav"],
            cash=frozen["cash"],
            positions=readonly(positions),
            gross_exposure=frozen["gross"],
            net_exposure=frozen["net"],
            holding_pnl=frozen["holding"],
            trading_pnl=frozen["trading"],
            fees=frozen["fees"],
            implicit_costs=frozen["implicit"],
            dividends_received=frozen["dividends"],
            traded_notional=frozen["notional"],
            turnover=frozen["turnover"],
            realized_pnl=frozen["realized"],
            unrealized_pnl=frozen["unrealized"],
            trades=tuple(trades),
            decisions=tuple(decisions),
            config=cfg,
            initial_cash=cfg.initial_cash,
            engine_version=TYPED_ENGINE_VERSION if typed else ENGINE_VERSION,
            instructions=tuple(instructions),
        )
