"""Typed execution instructions and the M4-to-M3 feasibility boundary."""

from dataclasses import dataclass
from math import fsum, isfinite, nextafter, ulp
from typing import Protocol

from quantlab.backtest.contracts import InfeasibleAllocation

ROUNDING = 8 * ulp(1.0)
SOLVER_BUDGET_TOLERANCE = 1e-9  # Same aggregate residual as M4's target checker.


@dataclass(frozen=True, slots=True)
class NoOrder:
    reason: str = "no new instruction"


@dataclass(frozen=True, slots=True)
class TargetAllocation:
    instruments: tuple[str, ...]
    weights: tuple[float, ...]
    cash: float
    lower: tuple[float, ...]
    upper: tuple[float, ...]


@dataclass(frozen=True, slots=True)
class Liquidate:
    """Cancel unfilled orders and target zero from actual holdings."""


@dataclass(frozen=True, slots=True)
class ZeroExposure:
    """Target zero from projected holdings under ordinary scheduling."""


@dataclass(frozen=True, slots=True)
class CancelPending:
    """Cancel unfilled orders and retain existing holdings."""


type Instruction = NoOrder | TargetAllocation | Liquidate | ZeroExposure | CancelPending


@dataclass(frozen=True, slots=True)
class DecisionView:
    period: int
    instruments: tuple[str, ...]


class IntentStrategy(Protocol):
    name: str

    def decide(self, view: DecisionView) -> Instruction: ...


@dataclass(frozen=True, slots=True)
class AllocationAudit:
    requested: TargetAllocation
    instruments: tuple[str, ...]
    submitted: tuple[float, ...]
    budget_residual: float
    repair_magnitude: float
    reason: str
    constraints_valid: bool


@dataclass(frozen=True, slots=True)
class InstructionRecord:
    period: int
    instruction: str
    reason: str | None = None
    allocation: AllocationAudit | None = None


def validate_allocation(target: TargetAllocation, instruments: tuple[str, ...]) -> AllocationAudit:
    """Validate a declared cash/box target and, if needed, repair one budget coordinate."""
    ids = target.instruments
    if (
        not instruments
        or len(set(ids)) != len(ids)
        or set(ids) != set(instruments)
        or len(ids) != len(instruments)
        or not len(target.weights) == len(target.lower) == len(target.upper) == len(ids)
    ):
        raise InfeasibleAllocation("allocation must declare the complete stable instrument roster")
    if not isfinite(target.cash) or not 0.0 <= target.cash <= 1.0:
        raise InfeasibleAllocation("cash must lie in [0, 1]; leverage is unsupported")
    bounds = tuple(zip(target.lower, target.upper, strict=True))
    weights = list(target.weights)
    if any(
        not isfinite(w) or not 0 <= lo <= w <= hi <= 1
        for w, (lo, hi) in zip(weights, bounds, strict=True)
    ):
        raise InfeasibleAllocation("weights or position bounds are financially infeasible")

    budget = 1.0 - target.cash
    gross = fsum(weights)
    residual = gross - budget
    if not budget - SOLVER_BUDGET_TOLERANCE <= gross <= budget + SOLVER_BUDGET_TOLERANCE:
        raise InfeasibleAllocation("allocation differs materially from the declared cash budget")
    magnitude = 0.0
    reason = "within binary64 roundoff"
    if gross > 1.0 or abs(residual) > ROUNDING:
        # Use instrument identity as the tie breaker, independent of positional order.
        for i in sorted(range(len(ids)), key=ids.__getitem__):
            value = budget - fsum(weights[:i] + weights[i + 1 :])
            if budget == 1 and fsum([*weights[:i], value, *weights[i + 1 :]]) > 1:
                value = nextafter(value, 0.0)
            lo, hi = bounds[i]
            if lo <= value <= hi and abs(value - weights[i]) <= SOLVER_BUDGET_TOLERANCE + ROUNDING:
                magnitude = abs(value - weights[i])
                weights[i] = value
                break
        else:
            raise InfeasibleAllocation("budget repair has no feasible coordinate")
        reason = "single-coordinate budget repair"

    gross = fsum(weights)
    if (
        gross > 1
        or abs(gross - budget) > ROUNDING
        or any(not lo <= w <= hi for w, (lo, hi) in zip(weights, bounds, strict=True))
    ):
        raise InfeasibleAllocation("submitted weights failed post-repair constraints")
    ordered = dict(zip(ids, weights, strict=True))
    return AllocationAudit(
        target,
        instruments,
        tuple(ordered[i] for i in instruments),
        residual,
        magnitude,
        reason,
        True,
    )
