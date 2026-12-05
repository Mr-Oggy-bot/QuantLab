"""Typed input/output contracts of the M3 execution engine (EXECUTION_CONTRACT_V1).

Everything a strategy may observe lives in :class:`MarketPanel`; everything the
environment uses to execute (fees, spreads, liquidity) lives in
:class:`ExecutionConditions` and is never passed to a strategy.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any, Literal, Protocol

import numpy as np

if TYPE_CHECKING:
    from quantlab.backtest.intents import InstructionRecord

ENGINE_VERSION = "1.0.0"
TYPED_ENGINE_VERSION = "1.1.0"
WEIGHT_TOLERANCE = 1e-12


class InfeasibleAllocation(ValueError):
    """Target weights violate the long-only, no-leverage feasibility set."""


def readonly(a: np.ndarray, dtype: Any = np.float64) -> np.ndarray:
    out = np.array(a, dtype=dtype, copy=True)
    out.setflags(write=False)
    return out


@dataclass(frozen=True)
class MarketPanel:
    """Observable market data; row ``t`` holds facts available by CLOSE(t) (opens by OPEN(t))."""

    close: np.ndarray  # (T,N) raw executable close, > 0
    features: np.ndarray  # (T,N,K) strategy-visible, available at CLOSE(t)
    reference_close: np.ndarray | None = None  # (N,) close at CLOSE(-1), for r_0
    open: np.ndarray | None = None  # (T,N) executable open, > 0
    dividend: np.ndarray | None = None  # (T,N) cash per pre-action share, ex-date t
    split_factor: np.ndarray | None = None  # (T,N) new shares per old share at t
    tradable: np.ndarray | None = None  # (T,N) bool
    instrument_ids: tuple[str, ...] = ()
    feature_names: tuple[str, ...] = ()
    provenance: dict[str, str] = field(default_factory=dict)
    execution_marks_only: bool = False

    def __post_init__(self) -> None:
        close = np.asarray(self.close, dtype=np.float64)
        if close.ndim != 2 or close.shape[0] < 1 or close.shape[1] < 1:
            raise ValueError("close must be (T,N) with T,N >= 1")
        t, n = close.shape
        if not np.isfinite(close).all() or np.any(close <= 0):
            raise ValueError("close prices must be finite and positive")
        feats = np.asarray(self.features, dtype=np.float64)
        if feats.ndim != 3 or feats.shape[:2] != (t, n):
            raise ValueError("features must be (T,N,K)")
        if not np.isfinite(feats).all():
            raise ValueError("features must be finite")
        object.__setattr__(self, "close", readonly(close))
        object.__setattr__(self, "features", readonly(feats))
        if self.reference_close is not None:
            ref = np.asarray(self.reference_close, dtype=np.float64)
            if ref.shape != (n,) or not np.isfinite(ref).all() or np.any(ref <= 0):
                raise ValueError("reference_close must be finite positive (N,)")
            object.__setattr__(self, "reference_close", readonly(ref))
        if self.open is not None:
            op = np.asarray(self.open, dtype=np.float64)
            if op.shape != (t, n) or not np.isfinite(op).all() or np.any(op <= 0):
                raise ValueError("open prices must be finite positive (T,N)")
            object.__setattr__(self, "open", readonly(op))
        div = np.zeros((t, n)) if self.dividend is None else np.asarray(self.dividend, float)
        if div.shape != (t, n) or not np.isfinite(div).all() or np.any(div < 0):
            raise ValueError("dividends must be finite nonnegative (T,N)")
        object.__setattr__(self, "dividend", readonly(div))
        spl = np.ones((t, n)) if self.split_factor is None else np.asarray(self.split_factor, float)
        if spl.shape != (t, n) or not np.isfinite(spl).all() or np.any(spl <= 0):
            raise ValueError("split factors must be finite positive (T,N)")
        object.__setattr__(self, "split_factor", readonly(spl))
        trad = np.ones((t, n), bool) if self.tradable is None else np.asarray(self.tradable)
        if trad.shape != (t, n) or trad.dtype != np.bool_:
            raise ValueError("tradable must be boolean (T,N)")
        object.__setattr__(self, "tradable", readonly(trad, np.bool_))
        ids = tuple(self.instrument_ids) or tuple(f"asset_{i}" for i in range(n))
        if len(ids) != n or len(set(ids)) != n:
            raise ValueError("instrument_ids must be N unique labels")
        object.__setattr__(self, "instrument_ids", ids)
        names = tuple(self.feature_names) or tuple(f"feature_{k}" for k in range(feats.shape[2]))
        if len(names) != feats.shape[2]:
            raise ValueError("feature_names must have K entries")
        object.__setattr__(self, "feature_names", names)
        object.__setattr__(self, "provenance", dict(self.provenance))

    @property
    def n_periods(self) -> int:
        return int(self.close.shape[0])

    @property
    def n_assets(self) -> int:
        return int(self.close.shape[1])

    def total_returns(self) -> np.ndarray:
        """r_t = (k_t P_t + D_t) / P_{t-1} - 1; row 0 needs ``reference_close`` (else NaN)."""
        prev = np.empty_like(self.close)
        prev[1:] = self.close[:-1]
        prev[0] = np.nan if self.reference_close is None else self.reference_close
        return (self.split_factor * self.close + self.dividend) / prev - 1.0


@dataclass(frozen=True)
class ExecutionConditions:
    """Environment-side execution inputs indexed by FILL period. Never strategy-visible."""

    fixed_fee: np.ndarray
    proportional_rate: np.ndarray
    half_spread_rate: np.ndarray
    volatility_rate: np.ndarray
    impact_coefficient: np.ndarray
    liquidity_notional: np.ndarray
    provenance: dict[str, str] = field(default_factory=dict)

    def __post_init__(self) -> None:
        shape = np.asarray(self.fixed_fee).shape
        if len(shape) != 2:
            raise ValueError("execution conditions must be (T,N)")
        for name in (
            "fixed_fee",
            "proportional_rate",
            "half_spread_rate",
            "volatility_rate",
            "impact_coefficient",
        ):
            a = np.asarray(getattr(self, name), dtype=np.float64)
            if a.shape != shape or not np.isfinite(a).all() or np.any(a < 0):
                raise ValueError(f"{name} must be finite nonnegative (T,N)")
            object.__setattr__(self, name, readonly(a))
        liq = np.asarray(self.liquidity_notional, dtype=np.float64)
        if liq.shape != shape or np.isnan(liq).any() or np.any(liq < 0):
            raise ValueError("liquidity_notional must be nonnegative (T,N); +inf allowed")
        object.__setattr__(self, "liquidity_notional", readonly(liq))
        if np.any(self.half_spread_rate >= 1):
            raise ValueError("half spread rate must be < 1")
        object.__setattr__(self, "provenance", dict(self.provenance))

    @classmethod
    def constant(
        cls,
        n_periods: int,
        n_assets: int,
        *,
        fixed_fee: float = 0.0,
        proportional_rate: float = 0.0,
        half_spread_rate: float = 0.0,
        volatility_rate: float = 0.0,
        impact_coefficient: float = 0.0,
        liquidity_notional: float = math.inf,
        provenance: dict[str, str] | None = None,
    ) -> ExecutionConditions:
        shape = (n_periods, n_assets)
        return cls(
            np.full(shape, fixed_fee),
            np.full(shape, proportional_rate),
            np.full(shape, half_spread_rate),
            np.full(shape, volatility_rate),
            np.full(shape, impact_coefficient),
            np.full(shape, liquidity_notional),
            provenance or {"source": "constant synthetic assumption"},
        )


@dataclass(frozen=True)
class ExecutionConfig:
    timing: Literal["close", "next_open"] = "close"
    delay: int = 1
    rebalance_every: int = 1
    first_decision: int = 0
    initial_cash: float = 1.0
    lot_size: float = 0.0
    participation_cap: float = 1.0

    def __post_init__(self) -> None:
        if self.timing not in ("close", "next_open"):
            raise ValueError("timing must be 'close' or 'next_open'")
        if self.delay < 0 or self.rebalance_every < 1 or self.first_decision < 0:
            raise ValueError("delay >= 0, rebalance_every >= 1, first_decision >= 0 required")
        if not (math.isfinite(self.initial_cash) and self.initial_cash > 0):
            raise ValueError("initial_cash must be finite and positive")
        if not (math.isfinite(self.lot_size) and self.lot_size >= 0):
            raise ValueError("lot_size must be finite and >= 0")
        if not 0 < self.participation_cap <= 1:
            raise ValueError("participation_cap must lie in (0, 1]")

    def fill_period(self, decision_period: int) -> int:
        return decision_period + self.delay + (1 if self.timing == "next_open" else 0)


@dataclass(frozen=True)
class PortfolioSnapshot:
    cash: float
    quantities: np.ndarray
    nav: float


@dataclass(frozen=True)
class StrategyView:
    """Read-only information set F_t for a decision at CLOSE(t)."""

    t: int
    close: np.ndarray
    open: np.ndarray | None
    dividend: np.ndarray
    split_factor: np.ndarray
    total_returns: np.ndarray
    features: np.ndarray
    tradable: np.ndarray
    portfolio: PortfolioSnapshot


class Strategy(Protocol):
    name: str

    def target_weights(self, view: StrategyView) -> np.ndarray | None: ...


@dataclass(frozen=True)
class TradeRecord:
    decision_period: int
    fill_period: int
    fill_event: str
    asset: int
    requested_qty: float
    filled_qty: float
    mid: float
    exec_price: float
    fee: float
    implicit_cost: float
    reason: str
    cancellation_period: int | None = None


@dataclass(frozen=True)
class BacktestResult:
    strategy: str
    nav: np.ndarray
    cash: np.ndarray
    positions: np.ndarray
    gross_exposure: np.ndarray
    net_exposure: np.ndarray
    holding_pnl: np.ndarray
    trading_pnl: np.ndarray
    fees: np.ndarray
    implicit_costs: np.ndarray
    dividends_received: np.ndarray
    traded_notional: np.ndarray
    turnover: np.ndarray
    realized_pnl: np.ndarray
    unrealized_pnl: np.ndarray
    trades: tuple[TradeRecord, ...]
    decisions: tuple[int, ...]
    config: ExecutionConfig
    initial_cash: float
    engine_version: str = ENGINE_VERSION
    instructions: tuple[InstructionRecord, ...] = ()

    def returns(self) -> np.ndarray:
        """Per-period simple portfolio returns NAV_t / NAV_{t-1} - 1, NAV_{-1} = initial cash."""
        prev = np.concatenate([[self.initial_cash], self.nav[:-1]])
        return self.nav / prev - 1.0


def validate_target_weights(w: np.ndarray, n_assets: int) -> np.ndarray:
    """Long-only, no-leverage feasibility. Never renormalises silently."""
    w = np.asarray(w, dtype=np.float64)
    if w.shape != (n_assets,):
        raise InfeasibleAllocation(f"target weights must have shape ({n_assets},)")
    if not np.isfinite(w).all():
        raise InfeasibleAllocation("target weights must be finite")
    if np.any(w < 0):
        raise InfeasibleAllocation("negative weights (short positions) are not supported")
    if w.sum() > 1.0 + WEIGHT_TOLERANCE:
        raise InfeasibleAllocation(f"weights sum to {w.sum()!r} > 1: leverage is not permitted")
    return w
