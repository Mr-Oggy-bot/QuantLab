"""Four effort-bounded discovery baselines with complete attempt receipts."""

from collections import deque
from dataclasses import asdict, dataclass, replace
from itertools import combinations, combinations_with_replacement
from math import isfinite
from random import Random

import numpy as np

from quantlab.data.storage import canonical, sha256
from quantlab.discovery.language import (
    LANGUAGE_VERSION,
    Expr,
    Hypothesis,
    Program,
    compile_hypothesis,
    expression_object,
)
from quantlab.discovery.ledger import Ledger
from quantlab.discovery.market import MarketData
from quantlab.discovery.partitions import PartitionBoundary, PartitionRole
from quantlab.discovery.scoring import ESTIMAND, Score, _score, comparison_rows

ALGORITHMS = ("random", "exhaustive", "beam", "evolutionary")


@dataclass(frozen=True, slots=True)
class Budget:
    attempts: int
    work: int
    depth: int
    minimum_coverage: float
    complexity_penalty: float
    beam_width: int = 4

    def __post_init__(self):
        if (
            type(self.attempts) is not int
            or not 1 <= self.attempts <= 2000
            or type(self.work) is not int
            or not 1 <= self.work <= 50_000_000
            or type(self.depth) is not int
            or not 2 <= self.depth <= 8
            or type(self.beam_width) is not int
            or not 1 <= self.beam_width <= 16
            or not 0 < self.minimum_coverage <= 1
            or not isfinite(self.complexity_penalty)
            or self.complexity_penalty < 0
        ):
            raise ValueError("invalid bounded search policy")


@dataclass(frozen=True, slots=True)
class Candidate:
    program: Program
    score: Score
    discovery_identity: str = ""
    tie_break: bytes = b""
    discovery_boundary: PartitionBoundary | None = None


@dataclass(frozen=True, slots=True)
class SearchResult:
    proposals: int
    unique: int
    duplicates: int
    rejected: int
    scored: int
    numerical_failures: int
    work: int
    ranked: tuple[Candidate, ...]
    eligible_identity: str | None = None
    horizon: int = 1
    first_origin: int = 0


def _expansions(root, terminals, return_fields):
    yield Expr("neg", (root,))
    for step in (1, 2, 4):
        yield Expr("lag", (root,), step)
    yield Expr("mean", (root,), 3)
    yield Expr("ewmean", (root,), (4, 0.4))
    yield Expr("rank", (root,))
    yield Expr("volatility", (root,), 4)
    yield Expr("momentum", (root,), 4)
    for field in return_fields:
        yield Expr("risk_adjust", (root, Expr("volatility", (field,), 4)))
    for other in terminals:
        for op in ("add", "sub", "mul", "div"):
            yield Expr(op, (root, other))
    zero = Expr("constant", (), 0)
    yield Expr("where", (Expr("gt", (root, zero)), root, zero))


def _order(candidate):
    return (
        -candidate.score.objective,
        candidate.program.complexity.work_per_cell,
        candidate.tie_break,
    )


def _fingerprint(data, name):
    field = data.field(name)
    # Preserve each column's time series while making the fingerprint invariant to asset order.
    profiles = sorted(sha256(np.ascontiguousarray(col).tobytes()) for col in field.values.T)
    return (field.spec.unit, field.spec.axis, field.spec.currency or "", profiles)


def _anonymous_expression(root, bindings):
    if root.op == "input":
        return Expr("input", (), bindings[root.parameter])
    args = tuple(_anonymous_expression(arg, bindings) for arg in root.args)
    if root.op in {"mul", "add"}:
        args = tuple(sorted(args, key=lambda child: canonical(expression_object(child))))
    return Expr(root.op, args, root.parameter)


class _Proposals:
    def __init__(self, terminals, schema, mode, seed, budget, terminals_only):
        self.terminals = terminals
        self.mode = mode
        self.rng = Random(seed)
        self.width = budget.beam_width
        self.depth = budget.depth
        self.tail = deque(terminals)
        self.terminals_only = terminals_only
        self.return_fields = tuple(
            t for t in terminals if schema[t.parameter].unit in {"return", "excess"}
        )
        scores = tuple(t for t in terminals if schema[t.parameter].unit == "score")
        self.tail.extend(Expr("mul", pair) for pair in combinations_with_replacement(scores, 2))
        zero = Expr("constant", (), 0)
        for left, right in combinations(scores, 2):
            for signal, gate in ((left, right), (right, left)):
                self.tail.append(
                    Expr("where", (Expr("gt", (gate, zero)), signal, Expr("neg", (signal,))))
                )
        if terminals_only:
            self.tail = deque(terminals)
        self.enumeration = deque((node, 1) for node in terminals)
        self.current = iter(())
        self.cursors = {}

    def _enumerate(self):
        for _ in range(2):
            found = next(self.current, None)
            if found is not None:
                return found
            if not self.enumeration:
                break
            node, level = self.enumeration.popleft()
            self.current = iter((child, level + 1) for child in self.expansions(node))
        return None

    def next(self, archive):
        if self.tail:
            return self.tail.popleft(), ()
        if self.terminals_only:
            return None
        if self.mode == "random":
            node = self.rng.choice(self.terminals)
            for _ in range(self.rng.randrange(1, self.depth)):
                node = self.rng.choice(tuple(self.expansions(node)))
            return node, ()
        if self.mode == "beam":
            for champion in sorted(archive.values(), key=_order)[: self.width]:
                parent = champion.program
                cursor = self.cursors.setdefault(parent.key, self.expansions(parent.root))
                node = next(cursor, None)
                if node is not None:
                    return node, (parent.key,)
        if self.mode == "evolutionary" and archive:
            pool = sorted(archive.values(), key=_order)[: self.width * 4]
            selected = min(self.rng.choices(pool, k=3), key=_order).program
            if len(pool) > 1 and self.rng.random() < 0.25:
                mate = self.rng.choice(pool).program
                return Expr(self.rng.choice(("add", "sub", "mul")), (selected.root, mate.root)), (
                    selected.key,
                    mate.key,
                )
            return self.rng.choice(tuple(self.expansions(selected.root))), (selected.key,)
        item = self._enumerate()
        if item is None:
            return None
        node, depth = item
        if depth < self.depth:
            self.enumeration.append((node, depth))
        return node, ()

    def expansions(self, root):
        return _expansions(root, self.terminals, self.return_fields)


def discover(
    data: MarketData,
    ledger: Ledger,
    *,
    algorithm: str,
    seed: int,
    budget: Budget,
    code_version: str,
    horizon: int = 1,
    start: int = 0,
    terminals_only: bool = False,
) -> SearchResult:
    if type(data) is not MarketData or type(ledger) is not Ledger:
        raise TypeError("discovery requires a typed observable market and an exclusive ledger")
    if algorithm not in ALGORITHMS or type(seed) is not int or not code_version:
        raise ValueError("invalid search algorithm, seed, or code version")
    if data.partition != PartitionRole.DISCOVERY:
        raise ValueError("search requires a discovery partition")
    boundary = data.partition_boundary(horizon, start=start)
    if boundary.plan is not None and horizon != boundary.plan.horizon:
        raise ValueError("forecast horizon differs from the registered partition plan")
    comparison = comparison_rows(data, horizon, start)
    origins, _, _, membership = comparison
    info = {
        "dataset": data.identity,
        "information_set": data.information_set,
        "algorithm": algorithm,
        "seed": seed,
        "code_version": code_version,
        "horizon": horizon,
        "language_version": LANGUAGE_VERSION,
        "scoring_version": "panel-direction-v1",
        "estimand": ESTIMAND,
        "edge_classes": ("statistical", "incremental_statistical"),
        "first_origin_index": start,
        "terminals_only": terminals_only,
    }
    cohort = {
        instrument: data.origins[origins[membership[:, i]]].tolist()
        for i, instrument in enumerate(data.instruments)
    }
    ledger.append("search_started", **info, budget=asdict(budget), comparison_cohort=cohort)
    schema = data.schema
    fields = sorted(
        (name for name in schema if schema[name].unit != "bool"),
        key=lambda n: _fingerprint(data, n),
    )
    terminals = tuple(Expr("input", (), name) for name in fields)
    bindings = {name: str(i) for i, name in enumerate(fields)}
    proposals = _Proposals(terminals, schema, algorithm, seed, budget, terminals_only)
    seen, archive = set(), {}
    attempts = duplicates = rejected = failures = work = 0
    for number in range(1, budget.attempts + 1):
        item = proposals.next(archive)
        if item is None:
            break
        raw, parents = item
        attempts += 1
        ledger.append(
            "proposal",
            **info,
            generation=number,
            parents=parents,
            expression=expression_object(raw),
        )
        outcome = {"generation": number}
        try:
            program = compile_hypothesis(
                Hypothesis(raw, horizon), schema, width=len(data.instruments)
            )
            outcome.update(
                identity=program.key,
                canonical=expression_object(program.root),
                complexity=asdict(program.complexity),
                inputs=program.inputs,
            )
            if program.key in seen:
                duplicates += 1
                outcome["status"] = "duplicate"
            else:
                seen.add(program.key)
                cost = program.complexity.work_per_cell * len(data.origins) * len(data.instruments)
                if program.complexity.depth > budget.depth or work + cost > budget.work:
                    rejected += 1
                    outcome["status"] = "over_budget"
                else:
                    work += cost
                    score = _score(program, data, budget, comparison=comparison)
                    outcome.update(status=score.status, evidence=asdict(score), work=cost)
                    failures += int(score.invalid_operations > 0)
                    if score.objective is not None:
                        tie = _anonymous_expression(program.root, bindings)
                        archive[program.key] = Candidate(
                            program,
                            score,
                            data.identity,
                            canonical(expression_object(tie)),
                            boundary,
                        )
        except (ValueError, ArithmeticError, np.linalg.LinAlgError) as exc:
            rejected += 1
            outcome.update(status="rejected", reason=str(exc))
        ledger.append("outcome", **info, **outcome)
    stats = SearchResult(
        attempts,
        len(seen),
        duplicates,
        rejected,
        len(archive),
        failures,
        work,
        tuple(sorted(archive.values(), key=_order)),
        data.eligible_identity,
        horizon,
        start,
    )
    ledger.append(
        "search_finished",
        **info,
        proposals=attempts,
        unique=len(seen),
        duplicates=duplicates,
        rejected=rejected,
        scored=len(archive),
        work=work,
    )
    return stats


def assess(
    candidate: Candidate,
    data: MarketData,
    budget: Budget,
    ledger: Ledger,
    *,
    start: int,
    minimum_ic: float = 0.0,
):
    """Assess a frozen discovery direction under a registered descriptive IC floor."""
    if (
        type(data) is not MarketData
        or type(candidate) is not Candidate
        or type(ledger) is not Ledger
    ):
        raise TypeError("assessment requires a frozen candidate, observable market, and ledger")
    if data.identity == candidate.discovery_identity or not 0 <= minimum_ic <= 1:
        raise ValueError("assessment needs a distinct observable sample and a valid IC floor")
    if data.partition != PartitionRole.ASSESSMENT or candidate.discovery_boundary is None:
        raise ValueError(
            "assessment requires an assessment partition and frozen discovery boundary"
        )
    candidate.discovery_boundary.require_disjoint(
        data.partition_boundary(candidate.program.horizon, start=start)
    )
    program = compile_hypothesis(
        Hypothesis(candidate.program.root, candidate.program.horizon),
        data.schema,
        width=len(data.instruments),
    )
    info = {
        "identity": program.key,
        "canonical": expression_object(program.root),
        "dataset": data.identity,
        "information_set": data.information_set,
        "first_origin_index": start,
        "horizon": program.horizon,
        "frozen_direction": candidate.score.direction,
        "minimum_directional_ic": minimum_ic,
    }
    ledger.append("assessment_started", **info)
    try:
        score = orient_assessment(candidate, _score(program, data, budget, start), minimum_ic)
    except (ValueError, ArithmeticError, np.linalg.LinAlgError) as exc:
        ledger.append("assessment_finished", **info, status="rejected", reason=str(exc))
        raise
    ledger.append("assessment_finished", **info, status=score.status, evidence=asdict(score))
    return score


def orient_assessment(candidate: Candidate, score: Score, minimum_ic: float) -> Score:
    direction = candidate.score.direction
    oriented = None if score.pearson is None else direction * score.pearson
    status = "inconclusive"
    if direction and oriented is not None and abs(oriented) >= minimum_ic and oriented != 0:
        if oriented < 0:
            status = "sign_instability"
        else:
            status = "positive_predictability" if direction > 0 else "negative_predictability"
    return replace(
        score,
        objective=None,
        direction=direction,
        oriented_pearson=oriented,
        directional_status=status,
    )
