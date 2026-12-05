"""Four effort-bounded discovery baselines with complete attempt receipts."""

from collections import deque
from dataclasses import asdict, dataclass
from math import isfinite
from random import Random

import numpy as np

from quantlab.discovery.evaluator import _execute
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
from quantlab.research.alpha import information_coefficients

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
class Score:
    count: int
    coverage: float
    pearson: float | None
    incremental: float | None
    invalid_operations: int
    objective: float | None
    status: str
    input_rank: int | None = None


@dataclass(frozen=True, slots=True)
class Candidate:
    program: Program
    score: Score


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


def _score(program: Program, data: MarketData, budget: Budget, start: int = 0) -> Score:
    evaluation = _execute(program, data)
    index, labels = data.predictive_rows(program.horizon, start=start)
    scores = evaluation.values[index, 0]
    response = labels[:, 0]
    control = data.field("return").values[index, 0]
    mask = np.isfinite(scores) & np.isfinite(response) & np.isfinite(control)
    n = int(mask.sum())
    coverage = n / len(index)
    if n < 5 or coverage < budget.minimum_coverage:
        return Score(
            n, coverage, None, None, evaluation.invalid_operations, None, "insufficient_coverage"
        )
    x, y, baseline = scores[mask], response[mask], control[mask]
    marginal = information_coefficients(x, y).pearson
    if marginal is None:
        return Score(n, coverage, None, None, evaluation.invalid_operations, None, "constant")
    # Normalize columns before solving to avoid scale-dependent rank decisions.
    x, y = x / np.max(np.abs(x)), y / np.max(np.abs(y))
    maximum = np.max(np.abs(baseline))
    controls = np.column_stack((np.ones(n), baseline / maximum)) if maximum else np.ones((n, 1))
    design = np.column_stack((controls, x))
    if np.linalg.matrix_rank(design) == np.linalg.matrix_rank(controls):
        incremental = 0.0
    else:
        sample = np.column_stack((x, y))
        parameters = np.linalg.lstsq(controls, sample, rcond=None)[0]
        residual = sample - controls @ parameters
        variation = np.linalg.norm(residual, axis=0)
        epsilon = np.finfo(float).eps * n
        incremental = (
            information_coefficients(*residual.T).pearson if np.min(variation) > epsilon else None
        )
    complexity = program.complexity
    penalty = budget.complexity_penalty * (
        complexity.operators + 0.25 * complexity.lookback + 0.05 * complexity.work_per_cell
    )
    objective = coverage * (abs(marginal) + 0.5 * abs(incremental or 0.0)) - penalty
    inputs = np.column_stack([data.field(name).values[index[mask], 0] for name in program.inputs])
    inputs = inputs[np.isfinite(inputs).all(axis=1)]
    input_rank = None
    if len(inputs) >= 2:
        scale = np.max(np.abs(inputs), axis=0)
        scaled = inputs / np.where(scale > 0, scale, 1)
        input_rank = int(np.linalg.matrix_rank(scaled - scaled.mean(axis=0)))
    return Score(
        n,
        coverage,
        marginal,
        incremental,
        evaluation.invalid_operations,
        objective,
        "scored",
        input_rank,
    )


def _expansions(root, terminals):
    yield Expr("neg", (root,))
    for step in (1, 2, 4):
        yield Expr("lag", (root,), step)
    yield Expr("mean", (root,), 3)
    yield Expr("ewmean", (root,), (4, 0.4))
    yield Expr("rank", (root,))
    yield Expr("volatility", (root,), 4)
    yield Expr("momentum", (root,), 4)
    yield Expr("risk_adjust", (root, Expr("volatility", (Expr("input", (), "return"),), 4)))
    for other in terminals:
        for op in ("add", "sub", "mul", "div"):
            yield Expr(op, (root, other))
    zero = Expr("constant", (), 0)
    yield Expr("where", (Expr("gt", (root, zero)), root, zero))


def _order(candidate):
    return (
        -candidate.score.objective,
        candidate.program.complexity.work_per_cell,
        candidate.program.key,
    )


class _Proposals:
    def __init__(self, terminals, mode, seed, budget):
        self.terminals = terminals
        self.mode = mode
        self.rng = Random(seed)
        self.width = budget.beam_width
        self.depth = budget.depth
        self.tail = deque(terminals)
        primary = Expr("input", (), "signal0")
        returns = Expr("input", (), "return")
        if primary in terminals and returns in terminals:
            short = Expr("volatility", (returns,), 4)
            long = Expr("volatility", (returns,), 12)
            self.tail.append(
                Expr("where", (Expr("gt", (short, long)), primary, Expr("neg", (primary,))))
            )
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
            self.current = iter((child, level + 1) for child in _expansions(node, self.terminals))
        return None

    def next(self, archive):
        if self.tail:
            return self.tail.popleft(), ()
        if self.mode == "random":
            node = self.rng.choice(self.terminals)
            for _ in range(self.rng.randrange(1, self.depth)):
                node = self.rng.choice(tuple(_expansions(node, self.terminals)))
            return node, ()
        if self.mode == "beam":
            for champion in sorted(archive.values(), key=_order)[: self.width]:
                parent = champion.program
                cursor = self.cursors.setdefault(
                    parent.key, _expansions(parent.root, self.terminals)
                )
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
            return self.rng.choice(tuple(_expansions(selected.root, self.terminals))), (
                selected.key,
            )
        item = self._enumerate()
        if item is None:
            return None
        node, depth = item
        if depth < self.depth:
            self.enumeration.append((node, depth))
        return node, ()


def discover(
    data: MarketData,
    ledger: Ledger,
    *,
    algorithm: str,
    seed: int,
    budget: Budget,
    code_version: str,
    horizon: int = 1,
) -> SearchResult:
    if type(data) is not MarketData or type(ledger) is not Ledger:
        raise TypeError("discovery requires a typed observable market and an exclusive ledger")
    if algorithm not in ALGORITHMS or type(seed) is not int or not code_version:
        raise ValueError("invalid search algorithm, seed, or code version")
    data.predictive_rows(horizon)
    info = {
        "dataset": data.identity,
        "information_set": data.information_set,
        "algorithm": algorithm,
        "seed": seed,
        "code_version": code_version,
        "horizon": horizon,
        "language_version": LANGUAGE_VERSION,
    }
    ledger.append("search_started", **info, budget=asdict(budget))
    schema = data.schema
    terminals = tuple(
        Expr("input", (), name) for name, t in sorted(schema.items()) if t.unit != "bool"
    )
    proposals = _Proposals(terminals, algorithm, seed, budget)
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
                    score = _score(program, data, budget)
                    outcome.update(status=score.status, evidence=asdict(score), work=cost)
                    failures += int(score.invalid_operations > 0)
                    if score.objective is not None:
                        archive[program.key] = Candidate(program, score)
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


def assess(candidate: Candidate, data: MarketData, budget: Budget, ledger: Ledger, *, start: int):
    """Score a frozen hypothesis on a synthetic suffix and retain all outcomes."""
    if (
        type(data) is not MarketData
        or type(candidate) is not Candidate
        or type(ledger) is not Ledger
    ):
        raise TypeError("assessment requires a frozen candidate, observable market, and ledger")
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
    }
    ledger.append("assessment_started", **info)
    try:
        score = _score(program, data, budget, start)
    except (ValueError, ArithmeticError, np.linalg.LinAlgError) as exc:
        ledger.append("assessment_finished", **info, status="rejected", reason=str(exc))
        raise
    ledger.append("assessment_finished", **info, status=score.status, evidence=asdict(score))
    return score
