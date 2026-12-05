"""Scorer-side, information-set-relative attribution for registered DGP cases."""

from dataclasses import asdict, dataclass

from quantlab.discovery.language import Expr, Program
from quantlab.evaluation.hypotheses import HYPOTHESIS_REGISTRY_VERSION, resolve_truth
from quantlab.evaluation.truth import Category


@dataclass(frozen=True, slots=True)
class Edge:
    source: str
    target: str
    relation: str
    information_set: tuple[str, ...]
    horizon: int
    evidence: str


@dataclass(frozen=True, slots=True)
class AttributionGraph:
    expression: str
    classification: str
    edges: tuple[Edge, ...]
    abstention_reason: str | None

    def as_record(self):
        return asdict(self)


def _unscaled(node: Expr):
    while node.op == "neg":
        node = node.args[0]
    return node


def attribution_graph(
    program: Program, cfg, *, probe: str = "independent", evidence_run: str, generator_version: str
) -> AttributionGraph:
    """Classify anchored structures only. Truth inputs stay outside search."""
    provenance = (
        f"{evidence_run}/{cfg.generator}@{generator_version}/registry-{HYPOTHESIS_REGISTRY_VERSION}"
    )
    if program.horizon != 1:
        return AttributionGraph(program.key, "unresolved", (), "registry scope is one step")
    node = _unscaled(program.root)

    # Sign reversal preserves finite representable cells. Scaling can underflow,
    # overflow or erase variation on a particular evaluation grid.
    def edge(target, relation, info):
        return Edge(program.key, target, relation, info, program.horizon, provenance)

    if cfg.generator == "null_market":
        return AttributionGraph(
            program.key, "null", (edge("return_next", "no_mean_edge", program.inputs),), None
        )
    if node.op in {"mul", "div"}:
        return AttributionGraph(
            program.key,
            "unresolved",
            (),
            "scaling requires a grid-specific numerical equivalence witness",
        )

    if (
        node.op == "input"
        and node.parameter == "signal1"
        and probe in {"correlated_proxy", "exact_copy"}
    ):
        direct = resolve_truth(cfg, "signal_0")
        if direct.holds is True:
            edges = (
                edge(
                    "signal0",
                    "same_observations" if probe == "exact_copy" else "observed_proxy",
                    ("signal0", "signal1"),
                ),
                edge("return_next", "marginal_prediction", ("signal1",)),
                edge("return_next", "conditionally_redundant", ("signal0", "signal1")),
            )
            return AttributionGraph(program.key, "redundant", edges, None)

    if node.op == "input":
        name = node.parameter
        if name == "signal0":
            predictor = "signal_0"
        elif name == "return":
            predictor = "return_lag"
        elif name.startswith("signal") and name[6:].isdigit():
            predictor = "signal_junk"
        else:
            return AttributionGraph(
                program.key, "unresolved", (), "input is outside the truth registry"
            )
        truth = resolve_truth(
            cfg, predictor, signal_index=int(name[6:]) if predictor == "signal_junk" else 1
        )
        if truth.holds is True:
            edges = [edge("return_next", "marginal_prediction", (name,))]
            category = "direct" if predictor == "signal_0" else "inherited"
            baseline = "return_lag" if category == "direct" else "signal_0"
            marginal = resolve_truth(cfg, predictor, Category.INCREMENTAL, baseline=(baseline,))
            if marginal.holds is not None:
                edges.append(
                    edge(
                        "return_next",
                        "incremental_prediction" if marginal.holds else "conditionally_redundant",
                        (name, baseline),
                    )
                )
            return AttributionGraph(program.key, category, tuple(edges), None)
        if truth.holds is False:
            return AttributionGraph(
                program.key, "null", (edge("return_next", "no_mean_edge", (name,)),), None
            )
        if (
            name == "signal0"
            and cfg.generator == "regime_market"
            and len({row[0] for row in cfg.signal_coefficients}) > 1
        ):
            return AttributionGraph(
                program.key,
                "regime_dependent",
                (
                    edge(
                        "return_next",
                        "oracle_regime_coefficient",
                        ("signal0", "oracle_next_regime"),
                    ),
                ),
                "observable marginal and incremental edge are unresolved",
            )

    if (
        node.op == "lag"
        and node.args[0] == Expr("input", (), "signal0")
        and cfg.generator in {"null_market", "planted_signal"}
    ):
        truth = resolve_truth(cfg, "signal_0")
        category = "inherited" if truth.holds is True and cfg.signal_persistence > 0 else "null"
        relation = "inherited_through_persistence" if category == "inherited" else "no_mean_edge"
        return AttributionGraph(
            program.key,
            category,
            (edge("return_next", relation, (f"signal0_lag{node.parameter}",)),),
            None,
        )
    return AttributionGraph(
        program.key, "unresolved", (), "unsupported expression or conditioning set"
    )
