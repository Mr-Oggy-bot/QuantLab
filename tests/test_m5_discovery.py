"""Independent temporal checks, bounded-search receipts, and attribution probes."""

import json
from dataclasses import asdict
from types import SimpleNamespace

import numpy as np
import pytest
from hypothesis import given
from hypothesis import strategies as st

from quantlab.data.features import Freshness
from quantlab.data.records import Clock, PriceBar, Provenance, TreasuryYield
from quantlab.data.storage import DatasetStore, RawSnapshot, canonical, sha256
from quantlab.discovery.evaluator import evaluate
from quantlab.discovery.language import (
    Expr,
    Hypothesis,
    ValueType,
    compile_hypothesis,
    expression_object,
    parse_expression,
)
from quantlab.discovery.ledger import Ledger, verify_ledger
from quantlab.discovery.market import M2Input, MarketData
from quantlab.discovery.search import ALGORITHMS, Budget, discover
from quantlab.evaluation.discovery_attribution import attribution_graph
from quantlab.observations import Observations
from quantlab.reproducibility.config import PlantedSignalConfig
from tests.test_m2_temporal import date


def _input(name):
    return Expr("input", (), name)


def _market(periods=30, width=2):
    times = np.arange(periods)
    x = np.column_stack(tuple((times + i) ** 2 % 13 - i for i in range(width)))
    y = np.column_stack(tuple((2 * times + i) ** 3 % 17 for i in range(width))) / 500
    return MarketData.from_observations(Observations(y, x[..., None], times, times))


def _program(expr, data, horizon=1):
    return compile_hypothesis(Hypothesis(expr, horizon), data.schema, width=len(data.instruments))


def test_parser_future_and_dimension_rejection():
    schema = {"a": ValueType("price", "panel", "USD"), "r": ValueType("excess", "panel")}
    with pytest.raises(ValueError, match="unknown operation"):
        parse_expression('["exec",null,[]]')
    with pytest.raises(ValueError, match="positive"):
        compile_hypothesis(Hypothesis(Expr("lag", (_input("r"),), -1)), schema, width=2)
    with pytest.raises(ValueError, match="positive"):
        Hypothesis(_input("r"), 0)
    with pytest.raises(ValueError, match="dimensions"):
        compile_hypothesis(Hypothesis(Expr("add", (_input("r"), _input("a")))), schema, width=2)


def test_canonicalization_roundtrip_and_no_unsafe_identity():
    data = _market()
    source = _input("signal0")
    scalar = Expr("constant", (), 2)
    a = Expr("add", (source, scalar))
    b = Expr("add", (scalar, source))
    assert _program(a, data).key == _program(b, data).key
    assert _program(a, data).key != _program(a, data, horizon=2).key
    parsed = parse_expression(json.dumps(expression_object(a)))
    assert _program(parsed, data).key == _program(a, data).key
    double = Expr("neg", (Expr("neg", (source,)),))
    assert _program(double, data).key == _program(source, data).key
    shifted = Expr("lag", (source,), 1)
    scaled_zero = Expr("mul", (shifted, Expr("constant", (), 0)))
    result = evaluate(Hypothesis(scaled_zero), data).values
    assert np.isnan(result[0]).all()
    assert (result[1:] == 0).all()


@given(
    st.lists(st.sampled_from(("neg", "lag", "mean", "ewmean")), min_size=1, max_size=5),
    st.integers(8, 25),
)
def test_generated_temporal_trees_match_independent_scalar_oracle(ops, cut):
    data = _market()
    x = data.field("signal0").values[:, 0].tolist()
    tree = _input("signal0")
    for op in ops:
        width = None if op == "neg" else (3, 0.5) if op == "ewmean" else 3
        tree = Expr(op, (tree,), width)
        prior, x = x, []
        for t, z in enumerate(prior):
            if op == "neg":
                x.append(-z)
            elif op == "lag":
                x.append(prior[t - 3] if t >= 3 else np.nan)
            elif t < 2:
                x.append(np.nan)
            elif op == "mean":
                x.append(sum(prior[t - 2 : t + 1]) / 3)
            else:
                x.append((prior[t - 2] + 2 * prior[t - 1] + 4 * z) / 7)
    full = evaluate(Hypothesis(tree), data).values
    prefix = evaluate(Hypothesis(tree), data.prefix(cut)).values
    np.testing.assert_allclose(full[:, 0], x, rtol=1e-13, atol=1e-14, equal_nan=True)
    np.testing.assert_array_equal(full[:cut], prefix)


@given(
    st.recursive(
        st.sampled_from(("price", "return")), lambda child: st.tuples(child, child), max_leaves=12
    )
)
def test_generated_dimension_trees_are_deterministically_rejected_or_typed(tree):
    schema = {"price": ValueType("price", "panel", "USD"), "return": ValueType("return", "panel")}

    def independent(node):
        if isinstance(node, str):
            return _input(node), node
        a, unit_a = independent(node[0])
        b, unit_b = independent(node[1])
        return Expr("add", (a, b)), unit_a if unit_a == unit_b else None

    node, unit = independent(tree)

    def depth(t):
        return 1 if isinstance(t, str) else 1 + max(map(depth, t))

    if unit is None or depth(tree) > 8:
        with pytest.raises(ValueError):
            compile_hypothesis(Hypothesis(node), schema, width=2)
    else:
        assert compile_hypothesis(Hypothesis(node), schema, width=2).result == schema[unit]


def test_conditional_validity_and_division_failure():
    data = _market()
    a = _input("signal0")
    zero = Expr("sub", (a, a))
    ratio = Expr("div", (a, zero))
    output = evaluate(Hypothesis(ratio), data)
    assert np.isnan(output.values).all()
    assert output.invalid_operations == 60
    where = Expr("where", (Expr("gt", (Expr("lag", (a,), 1), zero)), a, ratio))
    values = evaluate(Hypothesis(where), data).values
    assert np.isnan(values[0]).all()
    assert values[2, 0] == data.field("signal0").values[2, 0]


def _m2_store(tmp_path):
    store = DatasetStore(tmp_path)
    raw = b"invented M5 test observations"
    snapshot = RawSnapshot(
        source="synthetic",
        terms="synthetic",
        payload_sha256=sha256(raw),
        resource="fixture",
        retrieved_at=date(8),
    )
    parent = store.put_raw(raw, snapshot)
    receipt = Provenance(
        source=snapshot.source,
        terms=snapshot.terms,
        raw_sha256=snapshot.payload_sha256,
        locator="fixture",
    )
    return store, parent, receipt


def test_m2_cross_section_and_yield_reference_alignment(tmp_path):
    store, parent, receipt = _m2_store(tmp_path)

    def clock(observed, available):
        return Clock(observation=date(observed), availability=date(available), ingestion=date(8))

    def bar(series, day, close):
        return PriceBar(
            series=series,
            venue="TEST",
            currency="USD",
            open=close,
            high=close,
            low=close,
            close=close,
            start=date(day - 1),
            clock=clock(day, day),
            provenance=receipt,
        )

    def yield_record(tenor, day, available, value):
        return TreasuryYield(
            series="curve",
            tenor=tenor,
            value=value,
            clock=clock(day, available),
            provenance=receipt,
        )

    rows = (
        bar("A", 0, 10),
        bar("B", 0, 12),
        bar("A", 1, 13),
        bar("A", 2, 14),
        bar("B", 2, 15),
        yield_record("2 Yr", 0, 0, 2),
        yield_record("10 Yr", 0, 0, 4),
        yield_record("2 Yr", 1, 1, 3),
        yield_record("10 Yr", 1, 2, 6),
    )
    version = store.publish(
        name="synthetic",
        partition="synthetic_ground_truth",
        transform="test",
        rows=rows,
        raw_parents=(parent,),
    )
    data = MarketData.from_m2(
        store,
        version,
        (date(0), date(1), date(2)),
        ("A", "B"),
        (
            M2Input("price", "bar", ("A", "B"), ValueType("price", "panel", "USD")),
            M2Input("short", "treasury_yield", ("curve",), ValueType("yield", "shared"), "2 Yr"),
            M2Input("long", "treasury_yield", ("curve",), ValueType("yield", "shared"), "10 Yr"),
        ),
    )
    assert np.isnan(data.field("price").values[1, 1])
    assert np.isnan(evaluate(Hypothesis(Expr("rank", (_input("price"),))), data).values[1]).all()
    spread = evaluate(Hypothesis(Expr("spread", (_input("long"), _input("short")))), data).values
    np.testing.assert_array_equal(spread[:, 0], [2, np.nan, 3])


def test_m2_panel_uses_scheduled_reference_and_respects_publication(tmp_path):
    store, parent, receipt = _m2_store(tmp_path)
    close = date(1)
    published = date(3)
    bar = PriceBar(
        series="A",
        venue="TEST",
        currency="USD",
        open=10,
        high=10,
        low=10,
        close=10,
        start=date(0),
        clock=Clock(observation=close, availability=published, ingestion=date(8)),
        provenance=receipt,
    )
    version = store.publish(
        name="synthetic schedule",
        partition="synthetic_ground_truth",
        transform="test",
        rows=(bar,),
        raw_parents=(parent,),
    )
    source = M2Input(
        "price",
        "bar",
        ("A",),
        ValueType("price", "panel", "USD"),
        freshness=Freshness("exact", expected_reference=close),
    )
    with pytest.raises(ValueError, match="single decision date"):
        MarketData.from_m2(store, version, (date(0), date(2), published), ("A",), (source,))
    for decision in (date(0), date(2)):
        before = MarketData.from_m2(store, version, (decision,), ("A",), (source,))
        assert np.isnan(before.field("price").values[0, 0])
    data = MarketData.from_m2(store, version, (published,), ("A",), (source,))
    assert data.field("price").values[0, 0] == 10
    assert data.information_set["feature_freshness"]["price"] == ["exact", None, close.isoformat()]


def test_sealed_and_non_synthetic_adapters_are_unreachable(tmp_path, monkeypatch):
    from quantlab.data import confirmation

    def forbidden(*_args, **_kwargs):
        pytest.fail("discovery attempted to call the confirmation loader")

    monkeypatch.setattr(confirmation, "open_once", forbidden)
    store, parent, _ = _m2_store(tmp_path)
    version = store.publish(
        name="dummy", partition="macro_snapshot", transform="test", rows=(), raw_parents=(parent,)
    )
    specs = (M2Input("rate", "treasury_yield", ("curve",), ValueType("yield", "shared"), "2 Yr"),)
    with pytest.raises(PermissionError, match="only synthetic"):
        MarketData.from_m2(store, version, (date(0),), ("A",), specs)
    with pytest.raises(ValueError, match="invalid object digest"):
        MarketData.from_m2(store, "../../sealed/final", (date(0),), ("A",), specs)
    with pytest.raises(TypeError, match="registered observable"):
        MarketData(("A",), (0,), {}, "sealed_final")


def test_latent_transport_rejected():
    times = np.arange(6)
    forged = SimpleNamespace(
        returns=np.ones((6, 1)),
        signals=np.zeros((6, 1, 1)),
        ground_truth={"secret": True},
        return_available=times,
        signal_available=times,
    )
    with pytest.raises(TypeError, match="observable-only"):
        MarketData.from_observations(forged)


def test_label_realization_follows_decision_horizon():
    data = _market()
    origin, labels = data.predictive_rows(2, start=3)
    assert origin[0] == 3
    for pos, label in zip(origin, labels, strict=True):
        expected = [((2 * (int(pos) + 2) + asset) ** 3) % 17 / 500 for asset in range(2)]
        np.testing.assert_array_equal(label, expected)


def test_discovery_prefix_owns_only_its_eligible_buffer():
    market = _market()
    prefix = market.prefix(12)
    for name in prefix.schema:
        assert not np.shares_memory(prefix.field(name).values, market.field(name).values)
        assert len(prefix.field(name).values) == 12
    _, labels = prefix.predictive_rows(1)
    np.testing.assert_array_equal(labels[-1], market.field("return").values[11])


def test_all_searches_retained_and_reproducible(tmp_path):
    data = _market().prefix(20)
    budget = Budget(30, 14000, 4, 0.7, 0.01)
    for algorithm in ALGORITHMS:
        artifacts = []
        for replay in range(2):
            dest = tmp_path / f"{algorithm}_{replay}.jsonl"
            with Ledger(dest) as ledger:
                result = discover(
                    data, ledger, algorithm=algorithm, seed=4, budget=budget, code_version="test"
                )
                anchor = ledger.anchor
            verify_ledger(dest, anchor)
            rows = [json.loads(line) for line in dest.read_bytes().splitlines()]
            proposals = [r["payload"]["generation"] for r in rows if r["event"] == "proposal"]
            outcomes = [r["payload"] for r in rows if r["event"] == "outcome"]
            assert proposals == [row["generation"] for row in outcomes]
            assert len(proposals) == result.proposals == budget.attempts
            assert result.work <= budget.work
            assert result.ranked
            artifacts.append(dest.read_bytes())
        assert artifacts[0] == artifacts[1]


def test_ledger_tamper_tail_and_incomplete_pair_detection(tmp_path):
    path = tmp_path / "original.jsonl"
    with Ledger(path) as ledger:
        ledger.append("search_started")
        ledger.append("proposal", dataset="synthetic", algorithm="beam", generation=1)
        pending = ledger.anchor
        ledger.append(
            "outcome",
            dataset="synthetic",
            algorithm="beam",
            generation=1,
            status="rejected",
            reason="bad dimensions",
        )
        anchor = ledger.anchor
    with pytest.raises(FileExistsError), Ledger(path):
        pass
    lines = path.read_bytes().splitlines(keepends=True)
    changed = tmp_path / "changed.jsonl"
    changed.write_bytes(b"".join(lines).replace(b"bad dimensions", b"fake dimensions"))
    with pytest.raises(ValueError, match="invalid ledger event"):
        verify_ledger(changed, anchor)
    changed.write_bytes(b"".join(lines[:-1]))
    with pytest.raises(ValueError, match="pinned manifest"):
        verify_ledger(changed, anchor)
    with pytest.raises(ValueError, match="unresolved attempt"):
        verify_ledger(changed, pending)


def test_attribution_distinguishes_inheritance_and_redundancy():
    cfg = PlantedSignalConfig(
        n_periods=100,
        n_assets=2,
        n_signals=2,
        volatility=0.02,
        signal_ic=0.4,
        signal_persistence=0.8,
    )
    schema = {
        "return": ValueType("excess", "panel"),
        "signal0": ValueType("score", "panel"),
        "signal1": ValueType("score", "panel"),
    }
    expected = {
        "signal0": ("direct", "incremental_prediction"),
        "return": ("inherited", "conditionally_redundant"),
        "signal1": ("redundant", "conditionally_redundant"),
    }
    for name, (label, relation) in expected.items():
        program = compile_hypothesis(Hypothesis(_input(name)), schema, width=2)
        graph = attribution_graph(
            program, cfg, probe="exact_copy", evidence_run="test", generator_version="0.1.0"
        )
        assert graph.classification == label
        assert relation in {item.relation for item in graph.edges}
        assert canonical(asdict(graph))
