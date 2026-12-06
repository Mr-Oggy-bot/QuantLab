"""Aligned M3 net outcomes for a future independently calibrated SPA test."""

from dataclasses import asdict, dataclass
from math import isfinite

import numpy as np

from quantlab.backtest.contracts import BacktestResult
from quantlab.data.storage import canonical, sha256
from quantlab.falsification.family import FrozenFamily
from quantlab.falsification.testing import MAX_ROWS, Decision, Dependence
from quantlab.integration.timing import require_execution_horizon
from quantlab.observations import immutable_array


@dataclass(frozen=True, slots=True)
class EconomicPlan:
    benchmark_id: str
    dataset_id: str
    interval_id: str
    periods: tuple[int, ...]
    cost_model_id: str
    benchmark_selection: str
    dependence: Dependence
    minimum_net_advantage: float

    def __post_init__(self):
        if (
            not all(
                x.strip()
                for x in (
                    self.benchmark_id,
                    self.dataset_id,
                    self.interval_id,
                    self.cost_model_id,
                    self.benchmark_selection,
                )
            )
            or type(self.periods) is not tuple
            or not 1 <= len(self.periods) <= MAX_ROWS
            or any(type(x) is not int for x in self.periods)
            or self.periods[0] < 1
            or any(b != a + 1 for a, b in zip(self.periods, self.periods[1:], strict=False))
            or not isinstance(self.dependence, Dependence)
            or not isfinite(self.minimum_net_advantage)
            or self.minimum_net_advantage < 0
        ):
            raise ValueError(
                "economic assessment requires a declared benchmark and execution interval"
            )


@dataclass(frozen=True, slots=True)
class EconomicTrace:
    dataset_id: str
    interval_id: str
    cost_model_id: str
    result: BacktestResult


@dataclass(frozen=True, slots=True)
class EconomicCandidate:
    identifier: str
    mean_net_return: float
    mean_net_advantage: float
    total_fees: float
    total_implicit_costs: float
    meets_descriptive_hurdle: bool


@dataclass(frozen=True, slots=True)
class EconomicReport:
    family_id: str
    plan: EconomicPlan
    decision: Decision
    reason: str
    benchmark_mean: float | None = None
    benchmark_fees: float | None = None
    benchmark_implicit_costs: float | None = None
    engine_version: str | None = None
    execution_sha256: str | None = None
    differences_sha256: str | None = None
    candidates: tuple[EconomicCandidate, ...] = ()
    null: str = "maximum expected candidate net-return advantage is <= 0"
    alternative: str = "at least one expected net-return advantage is > 0"
    estimate: str = "mean M3 NAV simple return minus same-period benchmark net return"
    method: str = "Hansen SPA candidate; no p-value pending independent calibration"


@dataclass(frozen=True, slots=True)
class EconomicAssessment:
    report: EconomicReport
    differences: np.ndarray | None = None


def prepare_economic_assessment(
    family: FrozenFamily,
    plan: EconomicPlan,
    benchmark: EconomicTrace,
    candidates: dict[str, EconomicTrace],
) -> EconomicAssessment:
    """Return immutable paired net outcomes with no SPA decision or p-value."""

    def abstain(decision, reason):
        return EconomicAssessment(EconomicReport(family.identity, plan, decision, reason))

    identities = tuple(candidate.identifier for candidate in family.candidates)
    if (
        set(candidates) != set(identities)
        or plan.benchmark_id in candidates
        or plan.dataset_id != family.dataset_id
    ):
        return abstain(Decision.INVALID, "M3 outcomes do not match the frozen candidate family")
    if plan.dependence not in (Dependence.IID_GAUSSIAN, Dependence.STATIONARY_WEAK):
        return abstain(Decision.UNSUPPORTED, "SPA candidate requires a stable matched loss process")
    traces = [benchmark, *(candidates[key] for key in identities)]
    base = benchmark.result
    if any(
        (trace.dataset_id, trace.interval_id, trace.cost_model_id)
        != (plan.dataset_id, plan.interval_id, plan.cost_model_id)
        or type(trace.result) is not BacktestResult
        or trace.result.engine_version != base.engine_version
        or trace.result.config != base.config
        or trace.result.initial_cash != base.initial_cash
        or len(trace.result.nav) != len(base.nav)
        for trace in traces
    ):
        return abstain(
            Decision.INVALID, "M3 dataset, costs, interval or execution assumptions disagree"
        )
    if base.strategy != plan.benchmark_id:
        return abstain(Decision.INVALID, "M3 benchmark differs from the registered benchmark")
    try:
        execution = require_execution_horizon(family.horizon, base.config)
    except ValueError as exc:
        return abstain(Decision.UNSUPPORTED, str(exc))
    if execution != "delayed_close_simulation":
        return abstain(
            Decision.UNSUPPORTED, "idealized same-close executions cannot supply economic evidence"
        )
    periods = np.asarray(plan.periods)
    if len(periods) < 3 or periods[-1] >= len(base.nav):
        return abstain(Decision.INSUFFICIENT, "complete M3 NAV interval is unavailable")
    try:
        with np.errstate(divide="raise", over="raise", invalid="raise"):
            returns, fees, implicit = [], [], []
            for trace in traces:
                result = trace.result
                nav = result.nav[periods[0] - 1 : periods[-1] + 1]
                if np.any(nav <= 0) or not np.isfinite(nav).all():
                    return abstain(Decision.NUMERICAL_FAILURE, "M3 NAV is nonpositive or nonfinite")
                returns.append(nav[1:] / nav[:-1] - 1)
                fees.append(float(np.sum(result.fees[periods])))
                implicit.append(float(np.sum(result.implicit_costs[periods])))
            net = np.column_stack(returns)
            difference = net[:, 1:] - net[:, [0]]
            mean, advantage = net.mean(axis=0), difference.mean(axis=0)
            if not all(map(isfinite, fees + implicit)):
                return abstain(Decision.NUMERICAL_FAILURE, "M3 cost totals are nonfinite")
    except (FloatingPointError, IndexError) as exc:
        return abstain(Decision.NUMERICAL_FAILURE, str(exc))
    report = EconomicReport(
        family.identity,
        plan,
        Decision.INCONCLUSIVE,
        "SPA independent calibration pending",
        float(mean[0]),
        fees[0],
        implicit[0],
        base.engine_version,
        sha256(canonical(asdict(base.config))),
        sha256(difference.astype("<f8").tobytes()),
        tuple(
            EconomicCandidate(
                key,
                float(mean[j + 1]),
                float(advantage[j]),
                fees[j + 1],
                implicit[j + 1],
                bool(advantage[j] > plan.minimum_net_advantage),
            )
            for j, key in enumerate(identities)
        ),
    )
    return EconomicAssessment(report, immutable_array(difference))
