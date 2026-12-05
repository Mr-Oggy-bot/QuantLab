"""Portfolio accounting kernel: cash, quantities, average cost, fills and identities.

Spec: docs/M3_EXECUTION_SPECIFICATION.md §4-§5. Float64 throughout; the independent
exact-arithmetic reference is quantlab.evaluation.accounting_oracle.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from fractions import Fraction

import numpy as np

from quantlab.backtest.contracts import BacktestResult, MarketPanel, TradeRecord

EPS = float(np.finfo(np.float64).eps)
CASH_SAFETY = 1.0 - 4.0 * EPS  # applied only when the cash constraint binds (spec §4.5)
MIN_TRADE_FRACTION = 1e-12  # |dq * P| <= this * NAV is treated as no order (float noise)


class AccountingError(RuntimeError):
    """An accounting invariant was violated. Never caught and repaired silently."""


class Portfolio:
    """Long-only cash-equity portfolio with average-cost P&L attribution."""

    def __init__(self, initial_cash: float, n_assets: int) -> None:
        self.cash = float(initial_cash)
        self.q = np.zeros(n_assets)
        self.avg_cost = np.zeros(n_assets)
        self.realized = 0.0
        self.fees = 0.0
        self.implicit = 0.0
        self.dividends = 0.0

    def value(self, prices: np.ndarray) -> float:
        return float(self.cash + self.q @ prices)

    def unrealized(self, prices: np.ndarray) -> float:
        return float(self.q @ (prices - self.avg_cost))

    def apply_corporate_actions(self, dividend: np.ndarray, split: np.ndarray) -> float:
        """Dividends on shares held at the previous close, then splits (spec §3 phase 0)."""
        income = float(self.q @ dividend)
        self.cash += income
        self.dividends += income
        self.q = self.q * split
        self.avg_cost = self.avg_cost / split
        return income

    def apply_fill(self, i: int, dq: float, price: float, fee: float, mid: float) -> None:
        if dq == 0.0:
            return
        if dq > 0:
            new_q = self.q[i] + dq
            self.avg_cost[i] = (self.q[i] * self.avg_cost[i] + dq * price) / new_q
            self.q[i] = new_q
        else:
            sold = -dq
            if sold > self.q[i]:
                raise AccountingError("sale exceeds held quantity (long-only)")
            self.realized += sold * (price - self.avg_cost[i])
            self.q[i] = self.q[i] - sold
            if self.q[i] == 0.0:
                self.avg_cost[i] = 0.0
        self.cash -= dq * price + fee
        self.fees += fee
        self.implicit += dq * (price - mid)
        if self.cash < 0.0:
            raise AccountingError(f"negative cash {self.cash!r} after fill")


@dataclass(frozen=True)
class FillContext:
    decision_period: int
    fill_period: int
    fill_event: str
    mid: np.ndarray
    tradable: np.ndarray
    fixed_fee: np.ndarray
    proportional_rate: np.ndarray
    half_spread_rate: np.ndarray
    volatility_rate: np.ndarray
    impact_coefficient: np.ndarray
    liquidity_notional: np.ndarray
    participation_cap: float
    lot_size: float


def _round_lot(x: float, lot: float) -> float:
    """Round a nonnegative quantity down to the lot grid (lot 0 = fractional)."""
    if lot == 0.0:
        return x
    size, grid = Fraction(str(x)), Fraction(str(lot))
    return float((size // grid) * grid)


def _target_lot(weight: float, nav: float, price: float, projected: float, lot: float) -> float:
    """Compute the target difference on the decimal input grid before flooring."""
    w, v, p, q, grid = (Fraction(str(value)) for value in (weight, nav, price, projected, lot))
    delta = w * v / p - q
    lots = abs(delta) // grid
    return float(lots * grid if delta > 0 else -lots * grid)


def execute_orders(
    portfolio: Portfolio, requested: np.ndarray, ctx: FillContext
) -> list[TradeRecord]:
    """Fill one order batch (share quantities) at one fill event. Spec §4 steps 1-6."""
    n = len(requested)
    records: list[TradeRecord] = []
    planned = np.zeros(n)
    exec_price = np.zeros(n)
    reasons = [""] * n
    for i in range(n):
        dq = float(requested[i])
        if dq == 0.0:
            continue
        if not ctx.tradable[i]:
            reasons[i] = "not_tradable"
            continue
        m = float(ctx.mid[i])
        size = abs(dq)
        liq = float(ctx.liquidity_notional[i])
        if math.isfinite(liq):
            cap = _round_lot(ctx.participation_cap * liq / m, ctx.lot_size)
            if size > cap:
                size = cap
                reasons[i] = "liquidity_capped"
        if dq < 0:
            held = float(portfolio.q[i])
            if size > held:
                size = held
                reasons[i] = reasons[i] or "position_capped"
        if size == 0.0:
            reasons[i] = reasons[i] or "zero_after_caps"
            continue
        impact = (
            float(ctx.impact_coefficient[i]) * size * m / liq
            if math.isfinite(liq) and liq > 0
            else 0.0
        )
        side = 1.0 if dq > 0 else -1.0
        exec_price[i] = m * (1.0 + side * (float(ctx.half_spread_rate[i]) + impact))
        planned[i] = side * size

    def fee_of(i: int, size: float) -> float:
        rate = float(ctx.proportional_rate[i]) + float(ctx.volatility_rate[i])
        return float(ctx.fixed_fee[i]) + size * float(ctx.mid[i]) * rate

    filled = np.zeros(n)
    fees = np.zeros(n)
    for i in np.flatnonzero(planned < 0):  # sells first, asset order (deterministic)
        size = -planned[i]
        fee = fee_of(i, size)
        if portfolio.cash + size * exec_price[i] - fee < 0.0:
            reasons[i] = "fee_exceeds_cash"
            continue
        portfolio.apply_fill(int(i), -size, float(exec_price[i]), fee, float(ctx.mid[i]))
        filled[i], fees[i] = -size, fee
    buys = np.flatnonzero(planned > 0)
    if len(buys):
        available = portfolio.cash
        fixed = float(sum(ctx.fixed_fee[i] for i in buys))
        variable = float(
            sum(
                planned[i]
                * (exec_price[i] + ctx.mid[i] * (ctx.proportional_rate[i] + ctx.volatility_rate[i]))
                for i in buys
            )
        )
        if fixed + variable <= available:
            scale = 1.0
        elif available > fixed and variable > 0:
            scale = (available - fixed) / variable * CASH_SAFETY
        else:
            scale = 0.0
        nav_at_fill = portfolio.value(ctx.mid)
        for i in buys:
            size = _round_lot(planned[i] * scale, ctx.lot_size)
            if size * ctx.mid[i] <= MIN_TRADE_FRACTION * nav_at_fill:
                size = 0.0  # dust from float cash residue; would otherwise pay fixed fees
            if scale < 1.0:
                reasons[i] = "cash_scaled" if size > 0 else "insufficient_cash"
            if size <= 0.0:
                continue
            fee = fee_of(int(i), size)
            portfolio.apply_fill(int(i), size, float(exec_price[i]), fee, float(ctx.mid[i]))
            filled[i], fees[i] = size, fee
    for i in range(n):
        if requested[i] == 0.0:
            continue
        records.append(
            TradeRecord(
                decision_period=ctx.decision_period,
                fill_period=ctx.fill_period,
                fill_event=ctx.fill_event,
                asset=i,
                requested_qty=float(requested[i]),
                filled_qty=float(filled[i]),
                mid=float(ctx.mid[i]),
                exec_price=float(exec_price[i]) if filled[i] else float("nan"),
                fee=float(fees[i]),
                implicit_cost=float(filled[i] * (exec_price[i] - ctx.mid[i])) if filled[i] else 0.0,
                reason=reasons[i] or "filled",
            )
        )
    return records


def reconcile(result: BacktestResult, panel: MarketPanel) -> dict[str, float]:
    """Maximum violation of identities I1-I6 (spec §5), recomputed from the trade log.

    Independent of engine state: it replays trades and corporate actions from scratch.
    Returns absolute violations in currency (or exposure units for I6).
    """
    t_n, n = panel.close.shape
    q = np.zeros(n)
    cash = result.initial_cash
    by_period: dict[int, list[TradeRecord]] = {}
    for tr in result.trades:
        by_period.setdefault(tr.fill_period, []).append(tr)
    worst = dict.fromkeys(("I1", "I2", "I3", "I4", "I6_cash", "I6_qty", "I6_gross"), 0.0)
    prev_nav = result.initial_cash
    prev_close = panel.reference_close if panel.reference_close is not None else panel.close[0]
    for t in range(t_n):
        q_start = q.copy()
        cash += float(q @ panel.dividend[t])
        q = q * panel.split_factor[t]
        trading = 0.0
        for tr in by_period.get(t, []):
            if tr.filled_qty:
                q[tr.asset] += tr.filled_qty
                cash -= tr.filled_qty * tr.exec_price + tr.fee
                trading += tr.filled_qty * (panel.close[t, tr.asset] - tr.exec_price) - tr.fee
            elif tr.fee:
                raise AccountingError("fee charged on an unfilled order")
        nav = cash + float(q @ panel.close[t])
        holding = float(
            q_start @ (panel.split_factor[t] * panel.close[t] + panel.dividend[t] - prev_close)
        )
        worst["I1"] = max(
            worst["I1"],
            abs(result.nav[t] - (result.cash[t] + result.positions[t] @ panel.close[t])),
        )
        worst["I2"] = max(worst["I2"], abs((result.nav[t] - prev_nav) - (holding + trading)))
        worst["I3"] = max(worst["I3"], float(np.max(np.abs(q - result.positions[t]))))
        worst["I4"] = max(worst["I4"], abs(cash - result.cash[t]), abs(nav - result.nav[t]))
        worst["I6_cash"] = max(worst["I6_cash"], max(0.0, -result.cash[t]))
        worst["I6_qty"] = max(worst["I6_qty"], max(0.0, -float(result.positions[t].min())))
        worst["I6_gross"] = max(worst["I6_gross"], max(0.0, result.gross_exposure[t] - 1.0))
        prev_nav = result.nav[t]
        prev_close = panel.close[t]
    i5 = np.abs(
        result.nav
        - (
            result.initial_cash
            + result.realized_pnl
            + result.unrealized_pnl
            - np.cumsum(result.fees)
            + np.cumsum(result.dividends_received)
        )
    )
    worst["I5"] = float(i5.max())
    return worst
