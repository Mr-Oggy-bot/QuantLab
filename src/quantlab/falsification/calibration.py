"""Versioned, truth-free score-level interface to the production test engine."""

from dataclasses import dataclass, field
from math import ceil
from time import perf_counter

import numpy as np

from quantlab.data.storage import canonical, sha256
from quantlab.falsification.family import BENCHMARK, ESTIMAND, FrozenFamily
from quantlab.falsification.testing import (
    MAX_ROWS,
    MAX_TESTS,
    Adjustment,
    BootstrapPlan,
    Decision,
    Dependence,
    PDependence,
    Resampling,
    Studentization,
    TestOutcome,
    TestPlan,
    TestResult,
    _evaluate,
    adjust_pvalues,
    procedure,
    romano_wolf,
)
from quantlab.observations import immutable_array

API_VERSION = "1"

__all__ = [
    "API_VERSION",
    "Adjustment",
    "BootstrapPlan",
    "CalibrationCandidate",
    "CalibrationDiagnostics",
    "CalibrationFamily",
    "CalibrationResult",
    "Decision",
    "Dependence",
    "EvaluationObservations",
    "PDependence",
    "Resampling",
    "Studentization",
    "TestOutcome",
    "TestPlan",
    "TestResult",
    "adjust_pvalues",
    "evaluate_calibration",
    "romano_wolf",
]


@dataclass(frozen=True, slots=True)
class CalibrationCandidate:
    identifier: str
    orientation: int

    def __post_init__(self):
        if (
            not self.identifier.strip()
            or type(self.orientation) is not int
            or abs(self.orientation) != 1
        ):
            raise ValueError("calibration candidates require a stable ID and a frozen direction")


@dataclass(frozen=True, slots=True)
class CalibrationFamily:
    candidates: tuple[CalibrationCandidate, ...]
    cohort_id: str
    benchmark: str
    estimand: str
    _frozen: FrozenFamily | None = field(default=None, repr=False, init=False)

    def __post_init__(self):
        if (
            type(self.candidates) is not tuple
            or not 1 <= len(self.candidates) <= MAX_TESTS
            or any(type(member) is not CalibrationCandidate for member in self.candidates)
            or len({member.identifier for member in self.candidates}) != len(self.candidates)
            or not all(item.strip() for item in (self.cohort_id, self.benchmark, self.estimand))
        ):
            raise ValueError("calibration requires a fixed ordered family, cohort and benchmark")

    @classmethod
    def from_frozen(cls, family: FrozenFamily) -> "CalibrationFamily":
        result = cls(
            tuple(CalibrationCandidate(c.identifier, c.direction) for c in family.candidates),
            family.cohort.identifier,
            BENCHMARK,
            ESTIMAND,
        )
        object.__setattr__(result, "_frozen", family)
        return result

    @property
    def identity(self) -> str:
        if self._frozen is not None:
            return self._frozen.identity
        return sha256(
            canonical(
                (
                    API_VERSION,
                    self.cohort_id,
                    self.benchmark,
                    self.estimand,
                    [(member.identifier, member.orientation) for member in self.candidates],
                )
            )
        )


@dataclass(frozen=True, slots=True, eq=False)
class EvaluationObservations:
    family_id: str
    origins: tuple[int, ...]
    differences: np.ndarray
    step: int = 1

    def __post_init__(self):
        matrix = np.asarray(self.differences)
        if (
            not self.family_id.strip()
            or type(self.origins) is not tuple
            or matrix.ndim != 2
            or matrix.dtype.kind not in "iuf"
            or not 1 <= len(self.origins) <= MAX_ROWS
            or matrix.shape[0] != len(self.origins)
            or not 1 <= matrix.shape[1] <= MAX_TESTS
            or type(self.step) is not int
            or self.step < 1
            or any(type(origin) is not int for origin in self.origins)
            or any(b - a != self.step for a, b in zip(self.origins, self.origins[1:], strict=False))
        ):
            raise ValueError("evaluation needs a bounded numeric matrix on a regular ordered grid")
        object.__setattr__(self, "differences", immutable_array(matrix.astype("<f8", copy=False)))


@dataclass(frozen=True, slots=True)
class CalibrationDiagnostics:
    elapsed_seconds: float
    resampling_source: str
    planned_draws: int
    completed_draws: int
    evaluation_origins_sha256: str


@dataclass(frozen=True, slots=True, eq=False)
class CalibrationResult:
    family: CalibrationFamily
    statistical: TestResult
    diagnostics: CalibrationDiagnostics
    single_step_p: tuple[float, ...] | None = None
    simultaneous_lower_bounds: tuple[float | None, ...] | None = None
    bootstrap_statistics: np.ndarray | None = None

    @property
    def reject_at_alpha(self) -> tuple[bool | None, ...]:
        if not self.statistical.outcomes:
            return (None,) * len(self.family.candidates)
        return tuple(member.meets_alpha for member in self.statistical.outcomes)


def evaluate_calibration(
    family: CalibrationFamily,
    observations: EvaluationObservations,
    plan: TestPlan,
    *,
    seed_roots: tuple[int, ...] = (),
    indices: np.ndarray | None = None,
    retain_bootstrap: bool = False,
) -> CalibrationResult:
    """Run the production numerical kernel on paired differences fixed by the caller."""
    start = perf_counter()
    matrix = observations.differences
    frozen = family._frozen
    invalid = (
        family.identity != observations.family_id
        or len(family.candidates) != matrix.shape[1]
        or family.estimand != plan.estimand
        or (
            frozen is not None
            and (
                frozen.cohort.origins != observations.origins
                or frozen.cohort.step != observations.step
                or frozen.test_plan != plan
                or frozen.seed_roots != seed_roots
            )
        )
        or (indices is not None and type(indices) is not np.ndarray)
        or type(seed_roots) is not tuple
        or any(type(seed) is not int or seed < 0 for seed in seed_roots)
    )
    if invalid:
        result, draws = (
            TestResult(
                Decision.INVALID,
                "assessment data or test plan differs from the declared family or input contract",
                procedure(plan),
                plan,
                len(matrix),
                len(family.candidates),
            ),
            None,
        )
    else:
        result, draws = _evaluate(matrix, plan, seed_roots, indices)
    diagnostics = CalibrationDiagnostics(
        perf_counter() - start,
        "supplied_joint_indices" if indices is not None else "PCG64" if plan.bootstrap else "none",
        plan.bootstrap.draws if plan.bootstrap else 0,
        len(draws) if draws is not None else 0,
        sha256(canonical((observations.step, observations.origins))),
    )
    if draws is None:
        return CalibrationResult(family, result, diagnostics)
    maxima = np.max(draws, axis=1)
    observed = np.array([item.statistic for item in result.outcomes])
    single_step = tuple(
        ((1 + np.count_nonzero(maxima[:, None] >= observed, axis=0)) / (len(maxima) + 1)).tolist()
    )
    rank = ceil((1 - plan.alpha) * (len(maxima) + 1))
    critical = np.partition(maxima, rank - 1)[rank - 1] if rank <= len(maxima) else None
    lower = tuple(
        None if critical is None else float(item.effect - critical * item.standard_error)
        for item in result.outcomes
    )
    return CalibrationResult(
        family,
        result,
        diagnostics,
        single_step,
        lower,
        immutable_array(draws) if retain_bootstrap else None,
    )
