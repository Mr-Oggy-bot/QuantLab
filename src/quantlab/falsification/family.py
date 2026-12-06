"""Freeze M5 search selection and validation fits before observing assessment."""

import json
from dataclasses import asdict, dataclass
from pathlib import Path

import numpy as np

from quantlab.data.storage import canonical, sha256
from quantlab.discovery.evaluator import evaluate
from quantlab.discovery.language import Hypothesis, expression_object, parse_expression
from quantlab.discovery.ledger import Anchor, verified_ledger_bytes
from quantlab.discovery.market import MarketData
from quantlab.discovery.partitions import PartitionBoundary, PartitionRole
from quantlab.discovery.scoring import _pearson
from quantlab.discovery.search import SearchResult, _anonymous_expression, _fingerprint, _order
from quantlab.falsification.testing import (
    MAX_ROWS,
    MAX_TESTS,
    Decision,
    Resampling,
    Studentization,
    TestPlan,
    TestResult,
    evaluate_differences,
    procedure,
)

BENCHMARK = "per-instrument validation mean label"
ESTIMAND = "time-mean of equal-instrument paired squared prediction-loss improvement"
MISSING = "abstain on any missing cohort cell; preserve all selected hypotheses"
FAILURES = (
    "docs/M1_FINAL_AUDIT.md#retained-negative-findings-and-unresolved-scope",
    "docs/M4_PROVISIONAL_AUDIT.md",
    "docs/M5_PROVISIONAL_AUDIT.md",
    "docs/M3_PROVISIONAL_AUDIT.md",
)


@dataclass(frozen=True, slots=True)
class EvaluationCohort:
    identifier: str
    origins: tuple[int, ...]
    instruments: tuple[str, ...]
    step: int = 1
    start: int = 0

    def __post_init__(self):
        if (
            not self.identifier.strip()
            or type(self.origins) is not tuple
            or not 1 <= len(self.origins) <= MAX_ROWS
            or any(type(origin) is not int for origin in self.origins)
            or type(self.step) is not int
            or self.step <= 0
            or any(b - a != self.step for a, b in zip(self.origins, self.origins[1:], strict=False))
            or type(self.instruments) is not tuple
            or not self.instruments
            or any(not isinstance(a, str) or not a.strip() for a in self.instruments)
            or len(set(self.instruments)) != len(self.instruments)
            or type(self.start) is not int
            or self.start < 0
        ):
            raise ValueError("assessment cohort needs a registered regular grid and fixed roster")


@dataclass(frozen=True, slots=True)
class FrozenCandidate:
    identifier: str
    expression: str
    inputs: tuple[str, ...]
    direction: int
    discovery_ic: float
    validation_signal_mean: tuple[float, ...]
    validation_slope: tuple[float, ...]


def _boundary_receipt(boundary):
    return {
        "role": boundary.role.value,
        "clock": boundary.clock,
        "first": boundary.first,
        "last": boundary.last,
        "plan": asdict(boundary.plan) if boundary.plan else None,
        "row_fingerprint_sha256": sha256(canonical(sorted(boundary.observable_rows))),
        "source": boundary.source,
        "tape": boundary.tape,
        "instruments": boundary.instruments,
        "label_intervals_sha256": boundary.label_intervals_sha256,
        "label_span": boundary.label_span,
        "feature_context_rows": boundary.feature_context,
    }


@dataclass(frozen=True, slots=True)
class FrozenFamily:
    dataset_id: str
    protocol_sha256: str
    code_version: str
    discovery_identity: str
    discovery: PartitionBoundary
    discovery_information: str
    validation_identity: str
    validation: PartitionBoundary
    validation_information: str
    horizon: int
    cohort: EvaluationCohort
    search_anchor: Anchor
    search_sha256: str
    search_receipt: str
    attempts: int
    explored_unique: int
    candidates: tuple[FrozenCandidate, ...]
    validation_label_mean: tuple[float, ...]
    test_plan: TestPlan
    seed_roots: tuple[int, ...]

    def receipt(self) -> dict:
        return {
            "version": "m6-v1",
            "dataset_id": self.dataset_id,
            "protocol_sha256": self.protocol_sha256,
            "code_version": self.code_version,
            "discovery": {
                "identity": self.discovery_identity,
                "boundary": _boundary_receipt(self.discovery),
                "information_set": json.loads(self.discovery_information),
            },
            "validation": {
                "identity": self.validation_identity,
                "boundary": _boundary_receipt(self.validation),
                "information_set": json.loads(self.validation_information),
            },
            "search": {
                "anchor": asdict(self.search_anchor),
                "sha256": self.search_sha256,
                "registration": json.loads(self.search_receipt),
                "attempts": self.attempts,
                "explored_unique": self.explored_unique,
            },
            "selection": "first k ranked M5 candidates, no substitution",
            "selected": [asdict(c) for c in self.candidates],
            "horizon": self.horizon,
            "cohort": asdict(self.cohort),
            "missing_policy": MISSING,
            "benchmark": BENCHMARK,
            "validation_label_mean": self.validation_label_mean,
            "estimand": ESTIMAND,
            "test_plan": asdict(self.test_plan),
            "data_and_selection_seed_roots": self.seed_roots,
        }

    @property
    def identity(self) -> str:
        return sha256(canonical(self.receipt()))


def _checked_search(search, snapshot, data, boundary):
    events = [json.loads(line) for line in snapshot.splitlines()]
    names = [row["event"] for row in events]
    if names != ["search_started", *["proposal", "outcome"] * search.proposals, "search_finished"]:
        raise ValueError("the history must be one complete anchored search")
    start, end = events[0]["payload"], events[-1]["payload"]
    if (
        start["dataset"] != data.identity
        or canonical(start["information_set"]) != canonical(data.information_set)
        or start["horizon"] != search.horizon
        or start["first_origin_index"] != search.first_origin
        or not start["code_version"]
        or search.eligible_identity != data.eligible_identity
        or any(end[name] != getattr(search, name) for name in ("proposals", "unique", "scored"))
    ):
        raise ValueError("search result and ledger disagree on source or family")
    ledger_candidates = {}
    for number, (proposal, outcome) in enumerate(
        zip(events[1:-1:2], events[2:-1:2], strict=True), 1
    ):
        for event in (proposal, outcome):
            payload = event["payload"]
            if payload["generation"] != number or any(
                payload[key] != start[key]
                for key in ("dataset", "algorithm", "code_version", "horizon")
            ):
                raise ValueError("search history contains a different discovery design")
        payload = outcome["payload"]
        evidence = payload.get("evidence", {})
        if evidence.get("objective") is not None:
            ledger_candidates[payload["identity"]] = payload
    fields = sorted(
        (n for n, t in data.schema.items() if t.unit != "bool"), key=lambda n: _fingerprint(data, n)
    )
    bindings = {name: str(i) for i, name in enumerate(fields)}
    if len(search.ranked) != len(ledger_candidates) or {
        c.program.key for c in search.ranked
    } != set(ledger_candidates):
        raise ValueError("ranked archive differs from the complete anchored search")
    for candidate in search.ranked:
        identity = candidate.program.key
        row = ledger_candidates[identity]
        expression = candidate.program.root
        tie = _anonymous_expression(expression, bindings)
        if (
            candidate.discovery_identity != data.identity
            or candidate.discovery_boundary != boundary
            or candidate.program.horizon != search.horizon
            or candidate.tie_break != canonical(expression_object(tie))
            or canonical(row["canonical"]) != canonical(expression_object(expression))
            or canonical(row["evidence"]) != canonical(asdict(candidate.score))
            or canonical(row["complexity"]) != canonical(asdict(candidate.program.complexity))
            or tuple(row["inputs"]) != candidate.program.inputs
        ):
            raise ValueError("candidate differs from the anchored discovery record")
    if search.ranked != tuple(sorted(search.ranked, key=_order)):
        raise ValueError("ranked archive is out of frozen M5 order")
    return start


def _validation_fit(candidate, data, index, labels, label_mean):
    if candidate.score.direction not in {-1, 1} or candidate.score.pearson is None:
        raise ValueError("selected candidate has no frozen direction")
    expression = candidate.program.root
    x = (
        candidate.score.direction
        * evaluate(Hypothesis(expression, candidate.program.horizon), data).values[index]
    )
    if not np.isfinite(x).all():
        raise ValueError("selected candidate has missing validation inputs")
    mean = x.mean(axis=0)
    centered = x - mean
    variance = np.sum(centered**2, axis=0)
    if np.any(variance <= 0):
        raise ValueError("selected candidate has a degenerate validation fit")
    slope = np.maximum(0.0, np.sum(centered * (labels - label_mean), axis=0) / variance)
    if not (np.isfinite(mean).all() and np.isfinite(slope).all()):
        raise ValueError("selected candidate has a nonfinite validation fit")
    return FrozenCandidate(
        candidate.program.key,
        canonical(expression_object(expression)).decode(),
        candidate.program.inputs,
        candidate.score.direction,
        candidate.score.pearson,
        tuple(mean.tolist()),
        tuple(slope.tolist()),
    )


def freeze_family(
    search: SearchResult,
    history: Path,
    anchor: Anchor,
    discovery: MarketData,
    validation: MarketData,
    cohort: EvaluationCohort,
    *,
    selected: int,
    dataset_id: str,
    protocol_sha256: str,
    test_plan: TestPlan,
    data_seed_roots: tuple[int, ...] = (),
    validation_start: int = 0,
) -> FrozenFamily:
    if type(discovery) is not MarketData or type(validation) is not MarketData:
        raise TypeError("freeze requires observable MarketData partitions")
    if (
        discovery.partition != PartitionRole.DISCOVERY
        or validation.partition != PartitionRole.VALIDATION
        or discovery.instruments != validation.instruments
        or validation.instruments != cohort.instruments
        or discovery.schema != validation.schema
        or type(selected) is not int
        or not 1 <= selected <= min(MAX_TESTS, len(search.ranked))
        or not dataset_id.strip()
        or len(protocol_sha256) != 64
        or any(c not in "0123456789abcdef" for c in protocol_sha256)
        or type(test_plan) is not TestPlan
        or test_plan.estimand != ESTIMAND
        or type(data_seed_roots) is not tuple
        or any(type(seed) is not int or seed < 0 for seed in data_seed_roots)
        or (test_plan.bootstrap is not None and not data_seed_roots)
    ):
        raise ValueError(
            "freeze needs distinct registered partitions, matched schema and bounded selection"
        )
    before = discovery.partition_boundary(search.horizon, start=search.first_origin)
    fitted = validation.partition_boundary(search.horizon, start=validation_start)
    before.require_disjoint(fitted)
    if (before.plan or before.clock == "utc_microseconds") and fitted.last >= cohort.origins[0]:
        raise ValueError("registered assessment cohort must follow validation")
    snapshot = verified_ledger_bytes(history, anchor, max_bytes=32 * 1024 * 1024)
    start = _checked_search(search, snapshot, discovery, before)
    index, labels = validation.predictive_rows(search.horizon, start=validation_start)
    if len(index) < 3 or not np.isfinite(labels).all():
        raise ValueError("validation needs complete matched labels")
    mean = labels.mean(axis=0)
    if not np.isfinite(mean).all():
        raise ValueError("validation label mean is nonfinite")
    candidates = tuple(
        _validation_fit(c, validation, index, labels, mean) for c in search.ranked[:selected]
    )
    return FrozenFamily(
        dataset_id,
        protocol_sha256,
        start["code_version"],
        discovery.identity,
        before,
        canonical(discovery.information_set).decode(),
        validation.identity,
        fitted,
        canonical({**validation.information_set, "label_origin_start": validation_start}).decode(),
        search.horizon,
        cohort,
        anchor,
        sha256(snapshot),
        canonical(start).decode(),
        search.proposals,
        search.unique,
        candidates,
        tuple(mean.tolist()),
        test_plan,
        (*data_seed_roots, start["seed"]),
    )


@dataclass(frozen=True, slots=True)
class DirectionDiagnostic:
    identifier: str
    discovery_oriented_ic: float
    assessment_oriented_ic: float
    discovery_minus_assessment: float
    sign_reversed: bool


@dataclass(frozen=True, slots=True)
class FamilyReport:
    family: FrozenFamily
    assessment_identity: str
    assessment_information: str
    statistical: TestResult
    diagnostics: tuple[DirectionDiagnostic, ...] = ()

    def receipt(self, *, economic=None):
        if economic is not None and economic.family_id != self.family.identity:
            raise ValueError("economic assessment belongs to a different family")
        return {
            "family_id": self.family.identity,
            "frozen_family": self.family.receipt(),
            "assessment_id": self.assessment_identity,
            "assessment_information_set": json.loads(self.assessment_information),
            "statistical": asdict(self.statistical),
            "diagnostics": [asdict(item) for item in self.diagnostics],
            "economic": asdict(economic) if economic is not None else {"status": "not_evaluated"},
            "historical_calibration_limitations": FAILURES,
        }


def assess_family(family: FrozenFamily, assessment: MarketData) -> FamilyReport:
    """Evaluate the registered cohort under the frozen predictive benchmark."""
    if type(assessment) is not MarketData:
        raise TypeError("family assessment requires observable MarketData")
    info = canonical(assessment.information_set).decode()
    cohort, count, plan = family.cohort, len(family.candidates), family.test_plan

    def abstain(decision, reason):
        result = TestResult(decision, reason, procedure(plan), plan, len(cohort.origins), count)
        return FamilyReport(family, assessment.identity, info, result)

    if (
        assessment.partition != PartitionRole.ASSESSMENT
        or assessment.instruments != cohort.instruments
    ):
        return abstain(Decision.INVALID, "assessment role or roster differs from the frozen family")
    boundary = assessment.partition_boundary(family.horizon, start=cohort.start)
    try:
        family.discovery.require_disjoint(boundary)
        family.validation.require_disjoint(boundary)
    except ValueError as exc:
        return abstain(Decision.INVALID, str(exc))
    span = max(
        family.horizon - 1, family.discovery.plan.dependence_horizon if family.discovery.plan else 0
    )
    if (
        plan.estimand != ESTIMAND
        or plan.dependence_span < span
        or (
            plan.bootstrap
            and (
                plan.bootstrap.method == Resampling.IID
                or plan.bootstrap.studentization != Studentization.PER_DRAW_HAC
            )
        )
    ):
        return abstain(
            Decision.UNSUPPORTED,
            "test plan differs from the registered estimand or dependence span",
        )
    try:
        index, labels = assessment.predictive_rows(family.horizon, start=cohort.start)
    except ValueError as exc:
        return abstain(Decision.INSUFFICIENT, str(exc))
    if tuple(assessment.origins[index]) != cohort.origins or not np.isfinite(labels).all():
        return abstain(
            Decision.INSUFFICIENT, "labels or origins differ from the fixed complete cohort"
        )
    matrix = np.empty((len(index), count))
    diagnostics = []
    try:
        with np.errstate(over="raise", invalid="raise", divide="raise", under="ignore"):
            error = labels - family.validation_label_mean
            for j, candidate in enumerate(family.candidates):
                hypothesis = Hypothesis(parse_expression(candidate.expression), family.horizon)
                x = candidate.direction * evaluate(hypothesis, assessment).values[index]
                if not np.isfinite(x).all():
                    return abstain(
                        Decision.INSUFFICIENT, "selected candidate has missing assessment inputs"
                    )
                fitted = (x - candidate.validation_signal_mean) * candidate.validation_slope
                matrix[:, j] = np.mean(fitted * (2 * error - fitted), axis=1)
                measured = np.mean(
                    [_pearson(a, b) or 0.0 for a, b in zip(x.T, labels.T, strict=True)]
                )
                original = candidate.direction * candidate.discovery_ic
                diagnostics.append(
                    DirectionDiagnostic(
                        candidate.identifier,
                        original,
                        float(measured),
                        float(original - measured),
                        bool(measured < 0),
                    )
                )
    except (ValueError, KeyError):
        return abstain(
            Decision.INVALID, "assessment schema differs from the frozen expression inputs"
        )
    except FloatingPointError as exc:
        return abstain(Decision.NUMERICAL_FAILURE, str(exc))
    result = evaluate_differences(matrix, plan, seed_roots=family.seed_roots)
    return FamilyReport(family, assessment.identity, info, result, tuple(diagnostics))
