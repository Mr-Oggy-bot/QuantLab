"""Descriptive panel estimands on a candidate-independent comparison cohort."""

from dataclasses import dataclass
from math import fsum

import numpy as np

from quantlab.discovery.evaluator import _execute

ESTIMAND = "equal-instrument mean of time-series Pearson IC; constant scores contribute zero"


@dataclass(frozen=True, slots=True)
class AssetScore:
    instrument: str
    eligible: int
    effective: int
    missing: int
    pearson: float | None
    incremental: float | None
    status: str


@dataclass(frozen=True, slots=True)
class Score:
    count: int
    coverage: float
    pearson: float | None
    incremental: float | None
    invalid_operations: int
    objective: float | None
    status: str
    input_rank: int | None = None
    assets: tuple[AssetScore, ...] = ()
    cross_sectional_pearson: float | None = None
    cross_sectional_dates: int = 0
    pooled_pearson: float | None = None
    cohort_count: int = 0
    missing_on_cohort: int = 0
    direction: int = 0
    oriented_pearson: float | None = None
    directional_status: str | None = None


def _pearson(left, right):
    if len(left) < 2:
        return None
    scale_x, scale_y = np.max(np.abs(left)), np.max(np.abs(right))
    if scale_x == 0 or scale_y == 0:
        return None
    x, y = left / scale_x, right / scale_y
    x, y = x - x.mean(), y - y.mean()
    denom = np.linalg.norm(x) * np.linalg.norm(y)
    return float(np.clip(x @ y / denom, -1, 1)) if denom else None


def _incremental(x, y, control):
    x, y = x / np.max(np.abs(x)), y / np.max(np.abs(y))
    maximum = np.max(np.abs(control))
    intercept = np.ones(len(x))
    controls = np.column_stack((intercept, control / maximum)) if maximum else intercept[:, None]
    targets = np.column_stack((x, y))
    residual = targets - controls @ np.linalg.lstsq(controls, targets, rcond=None)[0]
    if np.min(np.linalg.norm(residual, axis=0)) <= np.finfo(float).eps * len(x):
        return None
    return _pearson(*residual.T)


def comparison_rows(data, horizon, start):
    index, labels = data.predictive_rows(horizon, start=start)
    control = data.field("return").values[index]
    return index, labels, control, np.isfinite(labels) & np.isfinite(control)


def _score(program, data, budget, start=0, *, comparison=None):
    evaluation = _execute(program, data)
    index, labels, control, cohort = (
        comparison if comparison is not None else comparison_rows(data, program.horizon, start)
    )
    scores = evaluation.values[index]
    effective = cohort & np.isfinite(scores)
    assets = []
    for col in sorted(range(len(data.instruments)), key=data.instruments.__getitem__):
        available, eligible = effective[:, col], cohort[:, col]
        n, total = int(available.sum()), int(eligible.sum())
        x, y = scores[available, col], labels[available, col]
        marginal = incremental = None
        if total < 5 or total / len(index) < budget.minimum_coverage:
            status = "insufficient_label_control"
        elif n != total:
            status = "missing_on_cohort"
        elif (marginal := _pearson(x, y)) is None:
            status = "constant_label" if np.ptp(y) == 0 else "constant_score"
        else:
            status = "scored"
            incremental = _incremental(x, y, control[available, col])
        assets.append(
            AssetScore(data.instruments[col], total, n, total - n, marginal, incremental, status)
        )

    count, total = int(effective.sum()), int(cohort.sum())
    coverage = count / cohort.size
    eligible_assets = [a for a in assets if a.status in {"scored", "constant_score"}]
    status = "scored"
    if count != total:
        status = "missing_on_cohort"
    elif not eligible_assets:
        status = (
            "constant"
            if any(a.status == "constant_label" for a in assets)
            else "insufficient_coverage"
        )
    elif not any(a.status == "scored" for a in eligible_assets):
        status = "constant"

    marginal = incremental = objective = pooled = cross_sectional = None
    direction = 0
    cross_sectional_dates = 0
    if status == "scored":
        weight = len(eligible_assets)
        marginal = fsum(a.pearson or 0.0 for a in eligible_assets) / weight
        incremental = fsum(a.incremental or 0.0 for a in eligible_assets) / weight
        direction = int(marginal > 0) - int(marginal < 0)
        complexity = program.complexity
        penalty = budget.complexity_penalty * (
            complexity.operators + 0.25 * complexity.lookback + 0.05 * complexity.work_per_cell
        )
        objective = coverage * (abs(marginal) + 0.5 * abs(incremental)) - penalty
        pooled = _pearson(scores[cohort], labels[cohort])
        section = [
            value
            for row, target, mask in zip(scores, labels, cohort, strict=True)
            if (value := _pearson(row[mask], target[mask])) is not None
        ]
        if section:
            cross_sectional = fsum(section) / len(section)
            cross_sectional_dates = len(section)
    return Score(
        count,
        coverage,
        marginal,
        incremental,
        evaluation.invalid_operations,
        objective,
        status,
        assets=tuple(assets),
        cross_sectional_pearson=cross_sectional,
        cross_sectional_dates=cross_sectional_dates,
        pooled_pearson=pooled,
        cohort_count=total,
        missing_on_cohort=total - count,
        direction=direction,
    )
