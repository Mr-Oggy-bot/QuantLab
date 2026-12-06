"""Typed tests for a synchronized panel of fixed, paired performance differences."""

from dataclasses import dataclass
from enum import StrEnum
from hashlib import sha256
from math import isfinite, sqrt

import numpy as np
from scipy.stats import t

from quantlab.simulation.resampling import moving_block_indices, stationary_indices

MAX_TESTS = 20
MAX_ROWS = 8192
MAX_DRAWS = 4999
MAX_EXTERNAL_INDEX_CELLS = 8_000_000


class Adjustment(StrEnum):
    MARGINAL = "marginal"
    BONFERRONI = "bonferroni"
    HOLM = "holm"
    BH = "bh"
    BY = "by"
    ROMANO_WOLF = "romano_wolf"


class Dependence(StrEnum):
    IID_GAUSSIAN = "iid_gaussian_rows"
    STATIONARY_WEAK = "stationary_weak_dependence"
    UNSUPPORTED = "unsupported_or_undeclared"


class PDependence(StrEnum):
    ARBITRARY = "arbitrary"
    INDEPENDENT = "independent"
    PRDS = "prds_on_true_nulls"


class Resampling(StrEnum):
    IID = "iid_reference"
    MOVING = "moving_block"
    STATIONARY = "stationary"


class Studentization(StrEnum):
    PER_DRAW_HAC = "per_draw_bartlett_hac"
    PER_DRAW_IID_EXPERIMENTAL = "per_draw_iid_experimental"
    FIXED_HAC_EXPERIMENTAL = "fixed_observed_bartlett_hac_experimental"


class Decision(StrEnum):
    REJECTED = "rejected_null_under_validated_procedure"
    NOT_REJECTED = "not_rejected"
    INCONCLUSIVE = "inconclusive"
    INVALID = "invalid_input"
    UNSUPPORTED = "unsupported_inference"
    INSUFFICIENT = "insufficient_data"
    NUMERICAL_FAILURE = "numerical_failure"


@dataclass(frozen=True, slots=True)
class BootstrapPlan:
    method: Resampling
    seed: int
    draws: int
    block_length: int
    lag: int
    studentization: Studentization = Studentization.PER_DRAW_HAC

    def __post_init__(self):
        if (
            not isinstance(self.method, Resampling)
            or not isinstance(self.studentization, Studentization)
            or type(self.seed) is not int
            or not 0 <= self.seed < 2**128
            or type(self.draws) is not int
            or not 1 <= self.draws <= MAX_DRAWS
            or type(self.block_length) is not int
            or type(self.lag) is not int
            or not 0 <= self.lag <= 64
        ):
            raise ValueError("invalid bootstrap plan")
        if self.method == Resampling.IID:
            if (self.block_length, self.lag) != (1, 0):
                raise ValueError("iid reference requires unit blocks and zero lag")
        elif not 1 <= self.lag < self.block_length <= MAX_ROWS // 4:
            raise ValueError("block bootstrap requires positive lag below the block length")


@dataclass(frozen=True, slots=True)
class TestPlan:
    adjustment: Adjustment
    dependence: Dependence
    alpha: float
    selection_justification: str
    estimand: str
    p_dependence: PDependence = PDependence.ARBITRARY
    bootstrap: BootstrapPlan | None = None
    dependence_span: int = 0

    def __post_init__(self):
        if (
            not isinstance(self.adjustment, Adjustment)
            or not isinstance(self.dependence, Dependence)
            or not isinstance(self.p_dependence, PDependence)
            or not 0 < self.alpha < 1
            or type(self.dependence_span) is not int
            or self.dependence_span < 0
            or not self.estimand.strip()
            or (self.bootstrap is not None and type(self.bootstrap) is not BootstrapPlan)
        ):
            raise ValueError("invalid test plan")


@dataclass(frozen=True, slots=True)
class Procedure:
    null: str
    alternative: str
    statistic: str
    reference: str
    estimand: str
    direction: str
    dependence: str
    cross_hypothesis_assumption: str
    structure: str
    objective: str
    minimum_rows: int
    abstention: str
    numerical_failure: str


@dataclass(frozen=True, slots=True)
class TestOutcome:
    effect: float
    standard_error: float
    statistic: float
    marginal_p: float
    adjusted_p: float
    meets_alpha: bool
    marginal_exceedances: int | None = None
    step_exceedances: int | None = None


@dataclass(frozen=True, slots=True)
class TestResult:
    decision: Decision
    reason: str
    procedure: Procedure
    plan: TestPlan
    rows: int
    hypotheses: int
    differences_sha256: str | None = None
    outcomes: tuple[TestOutcome, ...] = ()
    bootstrap_indices_sha256: str | None = None
    monte_carlo_resolution: float | None = None
    numerical_environment: str = f"numpy-{np.__version__}/PCG64"


_OBJECTIVE = {
    Adjustment.MARGINAL: "marginal type-I error",
    Adjustment.BONFERRONI: "FWER",
    Adjustment.HOLM: "FWER",
    Adjustment.BH: "FDR",
    Adjustment.BY: "FDR",
    Adjustment.ROMANO_WOLF: "asymptotic FWER candidate",
}


def procedure(plan: TestPlan) -> Procedure:
    bootstrap = plan.bootstrap
    minimum = (
        3
        if bootstrap is None or bootstrap.method == Resampling.IID
        else max(20, 4 * bootstrap.block_length, 2 * (bootstrap.lag + 1))
    )
    return Procedure(
        null="E[d] <= 0",
        alternative="E[d] > 0",
        statistic=(
            f"mean divided by standard error ({bootstrap.studentization.value})"
            if bootstrap
            else "one-sample Student t"
        ),
        reference="joint null-centered bootstrap" if bootstrap else "Student t with n-1 df",
        estimand=plan.estimand,
        direction="upper tail, orientation fixed before assessment",
        dependence=plan.dependence.value,
        cross_hypothesis_assumption=(
            "independent or PRDS on true nulls"
            if plan.adjustment == Adjustment.BH
            else "valid joint resampling"
            if plan.adjustment == Adjustment.ROMANO_WOLF
            else "arbitrary given valid marginals"
        ),
        structure="regular, synchronized rows, finite complete columns, fixed family and cohort",
        objective=_OBJECTIVE[plan.adjustment],
        minimum_rows=minimum,
        abstention="unsupported dependence or selection, insufficient or missing observations",
        numerical_failure="abstain for the family on any degenerate or nonfinite statistic",
    )


def adjust_pvalues(pvalues, adjustment: Adjustment) -> np.ndarray:
    p = np.asarray(pvalues, dtype=float)
    if p.ndim != 1 or not p.size or not np.isfinite(p).all() or np.any((p < 0) | (p > 1)):
        raise ValueError("adjustment needs a nonempty finite vector of probabilities")
    if adjustment == Adjustment.MARGINAL:
        return p.copy()
    if adjustment == Adjustment.BONFERRONI:
        return np.minimum(1.0, len(p) * p)
    order = np.argsort(p, kind="stable")
    rank = np.arange(1, len(p) + 1)
    if adjustment == Adjustment.HOLM:
        ordered = np.maximum.accumulate(p[order] * (len(p) - rank + 1))
    elif adjustment in (Adjustment.BH, Adjustment.BY):
        factor = np.sum(1.0 / rank) if adjustment == Adjustment.BY else 1.0
        ordered = np.minimum.accumulate((factor * len(p) / rank * p[order])[::-1])[::-1]
    else:
        raise ValueError("this adjustment requires probability inputs and a marginal procedure")
    out = np.empty_like(p)
    out[order] = np.minimum(1.0, ordered)
    return out


@dataclass(frozen=True, slots=True)
class Stepdown:
    adjusted: np.ndarray
    exceedances: np.ndarray


def romano_wolf(observed, bootstrap) -> Stepdown:
    observed = np.asarray(observed, dtype=float)
    bootstrap = np.asarray(bootstrap, dtype=float)
    if (
        observed.ndim != 1
        or not observed.size
        or bootstrap.ndim != 2
        or bootstrap.shape[1] != len(observed)
        or not len(bootstrap)
        or not np.isfinite(observed).all()
        or not np.isfinite(bootstrap).all()
    ):
        raise ValueError("stepdown needs finite observed and joint replicate statistics")
    order = np.argsort(-observed, kind="stable")
    maxima = np.maximum.accumulate(bootstrap[:, order][:, ::-1], axis=1)[:, ::-1]
    thresholds = observed[order]
    first = np.r_[True, thresholds[1:] != thresholds[:-1]]
    group = np.cumsum(first) - 1
    counts = np.count_nonzero(maxima[:, first] >= thresholds[first], axis=0)[group]
    exceedances = np.empty_like(counts)
    exceedances[order] = counts
    adjusted = np.empty_like(observed)
    adjusted[order] = np.maximum.accumulate((1 + counts) / (1 + len(bootstrap)))
    return Stepdown(adjusted, exceedances)


def _standard_error(x, lag):
    z = x - x.mean(axis=0)
    n = len(x)
    lrv = np.einsum("ij,ij->j", z, z) / n
    for k in range(1, lag + 1):
        lrv += 2 * (1 - k / (lag + 1)) * np.einsum("ij,ij->j", z[k:], z[:-k]) / n
    if np.any(lrv <= 0) or not np.isfinite(lrv).all():
        raise FloatingPointError("nonpositive or nonfinite long-run variance")
    return np.sqrt(lrv / n)


def _moving_center(x, length):
    n = len(x)
    blocks, remainder = divmod(n, length)
    starts = np.arange(n - length + 1)
    weights = np.zeros(n + 1, dtype=np.int64)
    weights[starts] += blocks
    weights[starts + length] -= blocks
    if remainder:
        weights[starts] += 1
        weights[starts + remainder] -= 1
    return (np.cumsum(weights[:-1]) / (n * len(starts))) @ x


def _replicates(x, plan, *, indices=None, observed_error=None):
    rng = np.random.Generator(np.random.PCG64(plan.seed))
    n = len(x)
    moving = plan.method == Resampling.MOVING
    centered = x - (_moving_center(x, plan.block_length) if moving else x.mean(axis=0))
    stats = np.empty((plan.draws, x.shape[1]))
    digest = sha256()
    for draw in range(plan.draws):
        if indices is not None:
            index = indices[draw]
        elif moving:
            index = moving_block_indices(n, n, plan.block_length, rng)
        elif plan.method == Resampling.STATIONARY:
            index, _ = stationary_indices(n, n, plan.block_length, rng)
        else:
            index = rng.integers(n, size=n, dtype=np.int64)
        digest.update(index.astype("<i8", copy=False).tobytes())
        sample = centered[index]
        if plan.studentization == Studentization.PER_DRAW_HAC:
            error = _standard_error(sample, plan.lag)
        elif plan.studentization == Studentization.PER_DRAW_IID_EXPERIMENTAL:
            error = sample.std(axis=0, ddof=1) / sqrt(n)
        else:
            error = observed_error
        stats[draw] = sample.mean(axis=0) / error
    return stats, digest.hexdigest()


def _unsupported(plan, seed_roots):
    bootstrap = plan.bootstrap
    if not plan.selection_justification.strip():
        return "assessment validity conditional on selection is undeclared"
    if plan.adjustment == Adjustment.BH and plan.p_dependence == PDependence.ARBITRARY:
        return "BH requires independence or PRDS on true nulls"
    if bootstrap is None:
        if (
            plan.dependence != Dependence.IID_GAUSSIAN
            or plan.dependence_span
            or plan.adjustment == Adjustment.ROMANO_WOLF
        ):
            return "Student t requires iid Gaussian rows and Romano–Wolf requires joint draws"
        return None
    if bootstrap.seed in seed_roots or not seed_roots:
        return "a separate registered bootstrap seed is required"
    if bootstrap.method == Resampling.IID:
        if plan.dependence != Dependence.IID_GAUSSIAN or plan.dependence_span:
            return "iid reference requires nonoverlapping iid Gaussian rows"
    elif (
        plan.dependence != Dependence.STATIONARY_WEAK
        or bootstrap.block_length <= plan.dependence_span
        or bootstrap.lag < plan.dependence_span
    ):
        return "block bootstrap requires stationarity and blocks and lag covering dependence"
    return None


def evaluate_differences(differences, plan: TestPlan, *, seed_roots=()) -> TestResult:
    """Numerical reference API. Assessment provenance is bound by the family adapter."""
    return _evaluate(differences, plan, seed_roots)[0]


def _evaluate(differences, plan, seed_roots, indices=None):
    spec = procedure(plan)
    try:
        x = np.asarray(differences, dtype="<f8")
    except (TypeError, ValueError, OverflowError):
        return TestResult(
            Decision.INVALID, "invalid performance differences", spec, plan, 0, 0
        ), None
    rows, columns = x.shape if x.ndim == 2 else (0, 0)
    receipt = dict(procedure=spec, plan=plan, rows=rows, hypotheses=columns)

    def abstain(status, reason):
        return TestResult(status, reason, **receipt), None

    if not 1 <= columns <= MAX_TESTS or rows > MAX_ROWS:
        return abstain(Decision.INVALID, "invalid synchronized sample dimensions")
    receipt["differences_sha256"] = sha256(x.tobytes(order="C")).hexdigest()
    reason = _unsupported(plan, seed_roots)
    if reason:
        return abstain(Decision.UNSUPPORTED, reason)
    if rows < spec.minimum_rows or np.isnan(x).any():
        return abstain(Decision.INSUFFICIENT, "complete fixed cohort unavailable")
    if not np.isfinite(x).all():
        return abstain(Decision.INVALID, "nonfinite input differences")
    bootstrap = plan.bootstrap
    if indices is not None:
        if (
            bootstrap is None
            or indices.shape != (bootstrap.draws, rows)
            or indices.size > MAX_EXTERNAL_INDEX_CELLS
            or indices.dtype.kind not in "iu"
            or indices.min() < 0
            or indices.max() >= rows
        ):
            return abstain(Decision.INVALID, "invalid external joint bootstrap index matrix")
    draws = None
    try:
        with np.errstate(over="raise", invalid="raise", divide="raise", under="ignore"):
            effect = x.mean(axis=0)
            error = (
                _standard_error(x, bootstrap.lag)
                if bootstrap
                and bootstrap.studentization != Studentization.PER_DRAW_IID_EXPERIMENTAL
                else x.std(axis=0, ddof=1) / sqrt(rows)
            )
            statistic = effect / error
            if bootstrap:
                draws, digest = _replicates(x, bootstrap, indices=indices, observed_error=error)
                if not np.isfinite(draws).all():
                    raise FloatingPointError("nonfinite bootstrap statistic")
                counts = np.count_nonzero(draws >= statistic, axis=0)
                marginal = (counts + 1) / (bootstrap.draws + 1)
                receipt.update(
                    bootstrap_indices_sha256=digest,
                    monte_carlo_resolution=1 / (bootstrap.draws + 1),
                )
            else:
                marginal = t.sf(statistic, rows - 1)
            if not np.isfinite(statistic).all() or not all(map(isfinite, marginal)):
                raise FloatingPointError("nonfinite statistic or p-value")
    except FloatingPointError as exc:
        return abstain(Decision.NUMERICAL_FAILURE, str(exc))
    step = romano_wolf(statistic, draws) if plan.adjustment == Adjustment.ROMANO_WOLF else None
    adjusted = step.adjusted if step else adjust_pvalues(marginal, plan.adjustment)
    outcomes = tuple(
        TestOutcome(
            float(effect[j]),
            float(error[j]),
            float(statistic[j]),
            float(marginal[j]),
            float(adjusted[j]),
            bool(adjusted[j] <= plan.alpha),
            int(counts[j]) if bootstrap else None,
            int(step.exceedances[j]) if step else None,
        )
        for j in range(columns)
    )
    return TestResult(
        Decision.INCONCLUSIVE,
        "independent empirical calibration pending",
        outcomes=outcomes,
        **receipt,
    ), draws
