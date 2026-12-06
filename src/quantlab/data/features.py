"""Constrained feature expressions evaluated against timestamped observations."""

import math
from dataclasses import dataclass
from datetime import datetime, timedelta
from itertools import pairwise
from statistics import fmean, pstdev
from typing import Literal

from quantlab.data.records import FinancialRecord, MacroObservation, Provenance, utc
from quantlab.data.temporal import TemporalIndex, TemporalView, Unavailable, realized_return


@dataclass(frozen=True, slots=True)
class Freshness:
    mode: Literal["exact", "carry"]
    max_age: timedelta | None = None
    expected_reference: datetime | None = None

    def __post_init__(self):
        if self.mode not in {"exact", "carry"} or (
            self.max_age is not None and (self.mode != "carry" or self.max_age < timedelta(0))
        ):
            raise ValueError("invalid reference freshness policy")
        if self.expected_reference is not None:
            if self.mode != "exact":
                raise ValueError("a scheduled reference requires exact freshness")
            object.__setattr__(self, "expected_reference", utc(self.expected_reference))

    def require(self, reference: datetime, decision: datetime):
        age = decision - reference
        expected = self.expected_reference or decision
        if (
            age < timedelta(0)
            or (self.mode == "exact" and reference != expected)
            or (self.max_age is not None and age > self.max_age)
        ):
            raise Unavailable("latest available observation violates the declared freshness policy")


def source_freshness(kind: str) -> Freshness:
    return Freshness("exact" if kind in {"bar", "return"} else "carry")


@dataclass(frozen=True, slots=True)
class Input:
    kind: Literal["bar", "return", "macro", "treasury_yield"]
    series: str | None = None
    dimension: str = ""
    lag: int = 0
    freshness: Freshness | None = None

    def __post_init__(self):
        if self.kind not in {"bar", "return", "macro", "treasury_yield"}:
            raise ValueError("unsupported feature input")
        if type(self.lag) is not int or self.lag < 0:
            raise ValueError("lags must be nonnegative integers")
        if self.freshness is None:
            object.__setattr__(self, "freshness", source_freshness(self.kind))


@dataclass(frozen=True, slots=True)
class Window:
    source: Input
    operation: Literal["rolling_return", "volatility", "ew_mean", "momentum"]
    size: int
    alpha: float | None = None

    def __post_init__(self):
        if type(self.source) is not Input or type(self.size) is not int or self.size < 1:
            raise ValueError("windows require an input and a positive trailing size")
        if self.operation not in {"rolling_return", "volatility", "ew_mean", "momentum"}:
            raise ValueError("unsupported or noncausal window operation")
        if self.operation == "ew_mean":
            if self.alpha is None or not 0 < self.alpha <= 1:
                raise ValueError("EW mean requires 0 < alpha <= 1")
        elif self.alpha is not None:
            raise ValueError("alpha is reserved for EW mean")
        kind = {"rolling_return": "return", "volatility": "return", "momentum": "bar"}
        if self.operation in kind and self.source.kind != kind[self.operation]:
            raise ValueError("window input type is inconsistent with its operation")
        if self.operation == "volatility" and self.size < 2:
            raise ValueError("volatility requires at least two returns")


@dataclass(frozen=True, slots=True)
class Spread:
    long: Input
    short: Input

    def __post_init__(self):
        if any(
            type(node) is not Input or node.kind != "treasury_yield"
            for node in (self.long, self.short)
        ):
            raise ValueError("yield spread requires two Treasury yield inputs")


@dataclass(frozen=True, slots=True)
class CrossSection:
    feature: Input | Window | Spread
    universe: str


@dataclass(frozen=True, slots=True)
class HistoricalZScore:
    feature: Input | Window | Spread
    fit_decisions: tuple[datetime, ...]

    def __post_init__(self):
        dates = tuple(utc(when) for when in self.fit_decisions)
        if len(dates) < 2 or tuple(sorted(set(dates))) != dates:
            raise ValueError(
                "fit decisions must be unique, increasing and contain at least two rows"
            )
        object.__setattr__(self, "fit_decisions", dates)


Expression = Input | Window | Spread | CrossSection | HistoricalZScore


@dataclass(frozen=True, slots=True)
class Witness:
    operation: str
    decision: datetime
    available: datetime
    children: tuple["Witness", ...] = ()
    provenance: Provenance | None = None
    freshness: Freshness | None = None
    latest_reference: datetime | None = None

    def verify(self) -> None:
        if self.available > self.decision:
            raise Unavailable("dependency exceeds its decision cutoff")
        if self.freshness is not None:
            self.freshness.require(self.latest_reference, self.decision)
        if self.children:
            if self.provenance is not None or self.available != max(
                c.available for c in self.children
            ):
                raise ValueError("dependency witness has inconsistent availability")
            for child in self.children:
                if child.decision > self.decision:
                    raise Unavailable("dependency evaluation itself is in the future")
                child.verify()
        elif self.provenance is None:
            raise ValueError("a source dependency requires provenance")


@dataclass(frozen=True, slots=True)
class FeatureValue:
    value: float
    observation: datetime
    witness: Witness
    units: str

    @property
    def available(self) -> datetime:
        return self.witness.available


def _leaf(row: FinancialRecord, view: TemporalView) -> Witness:
    return Witness(row.kind, view.decision, row.clock.availability, provenance=row.provenance)


def _result(
    operation: str,
    view: TemporalView,
    value: float,
    observation: datetime,
    children: tuple[Witness, ...],
    units: str,
    freshness: Freshness | None = None,
    latest_reference: datetime | None = None,
) -> FeatureValue:
    if not math.isfinite(value):
        raise ValueError("feature evaluation produced a nonfinite value")
    return FeatureValue(
        value,
        observation,
        Witness(
            operation,
            view.decision,
            max(child.available for child in children),
            children,
            freshness=freshness,
            latest_reference=latest_reference,
        ),
        units,
    )


def _rows(node: Input, view: TemporalView, instrument: str, size: int):
    rows = view.history(node.kind, node.series or instrument, node.dimension)
    end = len(rows) - node.lag
    if end < size:
        raise Unavailable("insufficient eligible trailing observations")
    latest = rows[-1].clock.observation
    node.freshness.require(latest, view.decision)
    selected = rows[end - size : end]
    values = [row.close if row.kind == "bar" else row.value for row in selected]
    if any(value is None for value in values):
        raise Unavailable("feature window contains an explicitly missing observation")
    units = {
        row.units
        if isinstance(row, MacroObservation)
        else row.currency
        if row.kind == "bar"
        else "decimal_return"
        if row.kind == "return"
        else "percentage_points"
        for row in selected
    }
    if len(units) != 1:
        raise ValueError("feature window crosses a unit change")
    return selected, values, units.pop(), latest


def _zscore(value: float, reference: list[float]) -> float:
    scale = pstdev(reference)
    if scale == 0:
        raise Unavailable("normalization requires a nonconstant reference sample")
    return (value - fmean(reference)) / scale


class FeatureCompiler:
    def __init__(self, index: TemporalIndex):
        self._index = index

    def evaluate(self, expression: Expression, decision: datetime, instrument: str) -> FeatureValue:
        result = self._evaluate(expression, self._index.at(decision), instrument)
        result.witness.verify()
        return result

    def _evaluate(
        self, expression: Expression, view: TemporalView, instrument: str
    ) -> FeatureValue:
        if type(expression) is Input:
            rows, values, units, latest = _rows(expression, view, instrument, 1)
            return _result(
                "input",
                view,
                values[0],
                rows[0].clock.observation,
                (_leaf(rows[0], view),),
                units,
                expression.freshness,
                latest,
            )
        if type(expression) is Window:
            return self._window(expression, view, instrument)
        if type(expression) is Spread:
            long = self._evaluate(expression.long, view, instrument)
            short = self._evaluate(expression.short, view, instrument)
            if long.observation != short.observation:
                raise Unavailable("yield tenors have different reference timestamps")
            return _result(
                "yield_spread",
                view,
                long.value - short.value,
                long.observation,
                (long.witness, short.witness),
                "percentage_points",
            )
        if type(expression) is CrossSection:
            return self._cross_section(expression, view, instrument)
        if type(expression) is HistoricalZScore:
            if expression.fit_decisions[-1] >= view.decision:
                raise Unavailable("normalization fit reaches or exceeds the decision")
            values = [
                self._evaluate(expression.feature, self._index.at(when), instrument)
                for when in expression.fit_decisions
            ]
            target = self._evaluate(expression.feature, view, instrument)
            if any(row.units != target.units for row in values):
                raise ValueError("normalization sample crosses a unit change")
            return _result(
                "historical_zscore",
                view,
                _zscore(target.value, [row.value for row in values]),
                target.observation,
                (target.witness, *(row.witness for row in values)),
                "zscore",
            )
        raise TypeError("unrecognized feature expression")

    def _cross_section(self, expression: CrossSection, view: TemporalView, instrument: str):
        states = view.universe(expression.universe)
        values = {
            row.instrument: self._evaluate(expression.feature, view, row.instrument)
            for row in states
            if row.member
        }
        if instrument not in values or len(values) < 2:
            raise Unavailable("instrument or comparison group unavailable at decision")
        target = values[instrument]
        if any(value.observation != target.observation for value in values.values()):
            raise Unavailable("cross-sectional inputs have different reference timestamps")
        if any(value.units != target.units for value in values.values()):
            raise ValueError("cross-sectional inputs have different units")
        return _result(
            "cross_section_zscore",
            view,
            _zscore(target.value, [row.value for row in values.values()]),
            target.observation,
            (*(_leaf(row, view) for row in states), *(v.witness for v in values.values())),
            "zscore",
        )

    def _window(self, expression: Window, view: TemporalView, instrument: str):
        size = expression.size + (expression.operation == "momentum")
        rows, values, units, latest = _rows(expression.source, view, instrument, size)
        if expression.source.kind in {"bar", "return"}:
            for left, right in pairwise(rows):
                predecessor = right.preceding_close if right.kind == "bar" else right.start
                if left.clock.observation != predecessor:
                    raise Unavailable("market window has a gap or overlap")
        witnesses = tuple(_leaf(row, view) for row in rows)
        if expression.operation == "rolling_return":
            value = math.prod(1 + value for value in values) - 1
        elif expression.operation == "volatility":
            value = pstdev(values)
        elif expression.operation == "momentum":
            # Momentum is based on eligible total-return intervals, including corporate actions.
            returns = [realized_return(left, right, view) for left, right in pairwise(rows)]
            value = math.prod(1 + change for change, _ in returns) - 1
            witnesses = (*witnesses, *(_leaf(row, view) for _, span in returns for row in span[2:]))
            units = "decimal_return"
        else:
            value = values[0]
            for current in values[1:]:
                value += expression.alpha * (current - value)
        return _result(
            expression.operation,
            view,
            value,
            rows[-1].clock.observation,
            witnesses,
            units,
            expression.source.freshness,
            latest,
        )
