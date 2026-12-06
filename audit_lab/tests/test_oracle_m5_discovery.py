"""Oracle lab, M5 discovery (scenarios 12, 15, 16 and red-team findings AUD-M5-*).

The reference evaluator below re-implements each operator with explicit Python loops from
the M5 specification text, not from ``quantlab.discovery.evaluator``.
"""

import ast
import json
import math
from pathlib import Path

import numpy as np
import pytest

pytest.importorskip("quantlab.discovery", reason="M5 not present in this subject")
from reference.stats import pearson

import quantlab.discovery as discovery_pkg
from quantlab.discovery.evaluator import evaluate
from quantlab.discovery.language import Expr, Hypothesis, compile_hypothesis
from quantlab.discovery.ledger import Ledger
from quantlab.discovery.market import MarketData
from quantlab.discovery.search import Budget, _score, discover
from quantlab.observations import Observations


def market(returns, signals):
    t = np.arange(len(returns))
    return MarketData.from_observations(Observations(returns, signals, t, t))


def inp(name):
    return Expr("input", (), name)


def program(expr, data, horizon=1):
    return compile_hypothesis(Hypothesis(expr, horizon), data.schema, width=len(data.instruments))


BUDGET = Budget(40, 50_000_000, 5, 0.5, 0.0)


# Reference evaluator ---------------------------------------------------------------------------
def ref_window(col, w, fn):
    out = [math.nan] * len(col)
    for t in range(w - 1, len(col)):
        frame = col[t - w + 1 : t + 1]
        if all(math.isfinite(v) for v in frame):
            out[t] = fn(frame)
    return out


def ref_ops():
    def mean(f):
        return math.fsum(f) / len(f)

    def pstd(f):
        m = mean(f)
        return math.sqrt(math.fsum((v - m) ** 2 for v in f) / len(f))

    def ew(alpha):
        def fn(f):
            ws = [(1 - alpha) ** j for j in range(len(f))][::-1]  # j = 0 at the newest row
            return math.fsum(w * v for w, v in zip(ws, f, strict=True)) / math.fsum(ws)

        return fn

    return mean, pstd, ew


@pytest.mark.parametrize("seed", range(3))
def test_evaluator_windows_match_reference(seed):
    rng = np.random.default_rng(seed)
    r = rng.normal(0, 0.01, (80, 3))
    s = rng.normal(size=(80, 3, 1))
    data = market(r, s)
    mean, pstd, ew = ref_ops()
    cases = [
        (Expr("mean", (inp("signal0"),), 5), lambda c: ref_window(c, 5, mean), "signal"),
        (Expr("volatility", (inp("return"),), 7), lambda c: ref_window(c, 7, pstd), "return"),
        (
            Expr("ewmean", (inp("signal0"),), (6, 0.3)),
            lambda c: ref_window(c, 6, ew(0.3)),
            "signal",
        ),
        (
            Expr("momentum", (inp("return"),), 4),
            lambda c: ref_window(c, 4, math.fsum),
            "return",
        ),  # excess: sum
    ]
    for expr, ref, src in cases:
        got = evaluate(Hypothesis(expr), data).values
        for j in range(3):
            col = list(s[:, j, 0] if src == "signal" else r[:, j])
            np.testing.assert_allclose(got[:, j], ref(col), rtol=1e-12, atol=1e-15, equal_nan=True)


def test_evaluator_lag_and_rank_match_reference():
    rng = np.random.default_rng(4)
    data = market(rng.normal(0, 0.01, (30, 4)), rng.normal(size=(30, 4, 1)))
    s = rng.normal(size=1)  # unused; keeps generator state explicit
    del s
    lagged = evaluate(Hypothesis(Expr("lag", (inp("signal0"),), 2)), data).values
    sig = data.field("signal0").values
    assert np.isnan(lagged[:2]).all()
    np.testing.assert_array_equal(lagged[2:], sig[:-2])
    ranked = evaluate(Hypothesis(Expr("rank", (inp("signal0"),))), data).values
    for t in range(30):
        row = list(sig[t])
        expect = [sorted(row).index(v) / 3 for v in row]  # no ties in continuous draws
        np.testing.assert_allclose(ranked[t], expect, atol=1e-15)


# Metamorphic: causality, extension, canonical equivalence ----------------------------------------
def test_future_perturbation_does_not_change_past_values():
    rng = np.random.default_rng(5)
    r, s = rng.normal(0, 0.01, (120, 3)), rng.normal(size=(120, 3, 2))
    r2, s2 = r.copy(), s.copy()
    r2[70:] *= -3
    s2[70:] += 5
    expr = Expr(
        "where",
        (
            Expr(
                "gt",
                (Expr("volatility", (inp("return"),), 4), Expr("volatility", (inp("return"),), 12)),
            ),
            inp("signal0"),
            Expr("neg", (inp("signal1"),)),
        ),
    )
    a = evaluate(Hypothesis(expr), market(r, s)).values
    b = evaluate(Hypothesis(expr), market(r2, s2)).values
    np.testing.assert_array_equal(a[:70], b[:70])


def test_dataset_extension_preserves_prefix_values():
    rng = np.random.default_rng(6)
    data = market(rng.normal(0, 0.01, (150, 2)), rng.normal(size=(150, 2, 1)))
    expr = Expr("ewmean", (Expr("momentum", (inp("return"),), 5),), (8, 0.25))
    full = evaluate(Hypothesis(expr), data).values
    pre = evaluate(Hypothesis(expr), data.prefix(90)).values
    np.testing.assert_array_equal(full[:90], pre)


@pytest.mark.parametrize(
    ("left", "right"),
    [
        (
            Expr("add", (inp("signal0"), inp("signal1"))),
            Expr("add", (inp("signal1"), inp("signal0"))),
        ),
        (Expr("neg", (Expr("neg", (inp("signal0"),)),)), inp("signal0")),
        (
            Expr(
                "mul",
                (Expr("mul", (Expr("constant", (), 2), Expr("constant", (), 3))), inp("signal0")),
            ),
            Expr("mul", (Expr("constant", (), 6.0), inp("signal0"))),
        ),
    ],
)
def test_canonically_equal_expressions_have_equal_keys_and_values(left, right):
    rng = np.random.default_rng(8)
    data = market(rng.normal(0, 0.01, (40, 3)), rng.normal(size=(40, 3, 2)))
    assert program(left, data).key == program(right, data).key
    np.testing.assert_array_equal(
        evaluate(Hypothesis(left), data).values, evaluate(Hypothesis(right), data).values
    )


def test_noncommutative_operations_are_not_merged():
    data = market(np.zeros((10, 2)) + 0.001, np.arange(40.0).reshape(10, 2, 2))
    a = program(Expr("sub", (inp("signal0"), inp("signal1"))), data)
    b = program(Expr("sub", (inp("signal1"), inp("signal0"))), data)
    assert a.key != b.key
    assert program(inp("signal0"), data, 1).key != program(inp("signal0"), data, 2).key


# AUD-M5-01: discovery scores only the first instrument -------------------------------------------
def _column_zero_market():
    rng = np.random.default_rng(0)
    t, n = 400, 4
    s = rng.normal(size=(t, n, 1))
    r = 0.01 * rng.normal(size=(t, n))
    r[1:, 1:] += 0.005 * s[:-1, 1:, 0]  # signal predicts assets 1..3; asset 0 is pure noise
    return r, s


def test_m5_score_matches_equal_asset_and_pooled_oracles():
    """AUD-M5-01. Independent per-asset and pooled references."""
    r, s = _column_zero_market()
    got = _score(program(inp("signal0"), market(r, s)), market(r, s), BUDGET)
    expected = [pearson(list(s[:-1, i, 0]), list(r[1:, i])) for i in range(r.shape[1])]
    assert got.pearson == pytest.approx(sum(expected) / len(expected), abs=1e-12)
    assert [a.pearson for a in got.assets] == pytest.approx(expected, abs=1e-12)
    pooled = pearson(list(s[:-1, :, 0].ravel()), list(r[1:].ravel()))
    assert got.pooled_pearson == pytest.approx(pooled, abs=1e-12)


def test_m5_score_is_permutation_invariant():
    r, s = _column_zero_market()
    perm = [1, 0, 2, 3]
    a = _score(program(inp("signal0"), market(r, s)), market(r, s), BUDGET)
    b = _score(
        program(inp("signal0"), market(r[:, perm], s[:, perm])),
        market(r[:, perm], s[:, perm]),
        BUDGET,
    )
    assert a.pearson == pytest.approx(b.pearson, abs=1e-12)


# AUD-M5-02: search treats the input named "signal0" specially ------------------------------------
def _proposals(data, tmp_path, tag, algorithm="exhaustive"):
    path = tmp_path / f"{tag}.jsonl"
    with Ledger(path) as led:
        discover(
            data,
            led,
            algorithm=algorithm,
            seed=1,
            budget=Budget(12, 50_000_000, 4, 0.5, 0.0),
            code_version="audit",
        )
    rows = [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines()]
    return [row["payload"]["expression"] for row in rows if row["event"] == "proposal"]


def _rename(obj, mapping):
    if isinstance(obj, list):
        return [_rename(x, mapping) for x in obj]
    return mapping.get(obj, obj) if isinstance(obj, str) else obj


def test_search_generic_gates_offer_either_input_as_proxy(tmp_path):
    rng = np.random.default_rng(2)
    props = _proposals(
        market(rng.normal(0, 0.01, (60, 2)), rng.normal(size=(60, 2, 2))), tmp_path, "a"
    )
    gates = [p for p in props if p[0] == "where"]
    assert {gate[2][0][2][0][1] for gate in gates} == {"signal0", "signal1"}


def test_search_is_equivariant_to_relabelling_signals(tmp_path):
    rng = np.random.default_rng(2)
    r, s = rng.normal(0, 0.01, (60, 2)), rng.normal(size=(60, 2, 2))
    a = _proposals(market(r, s), tmp_path, "a")
    b = _proposals(market(r, s[:, :, ::-1]), tmp_path, "b")
    swap = {"signal0": "signal1", "signal1": "signal0"}
    assert sorted(map(json.dumps, a)) == sorted(json.dumps(_rename(x, swap)) for x in b)


# Scenario 12: candidate-specific missingness -----------------------------------------------------
def test_s12_candidates_cannot_improve_rank_by_dropping_comparison_rows():
    """AUD-M5-03. Fix a common warmup or require incomplete candidates to abstain."""
    rng = np.random.default_rng(3)
    data = market(rng.normal(0, 0.01, (300, 2)), rng.normal(size=(300, 2, 1)))
    a = _score(program(inp("signal0"), data), data, BUDGET)
    masked = Expr(
        "add",
        (
            inp("signal0"),
            Expr("mul", (Expr("constant", (), 0), Expr("mean", (inp("signal0"),), 64))),
        ),
    )
    b = _score(program(masked, data), data, BUDGET)
    assert a.cohort_count == b.cohort_count == 2 * 299
    assert b.count == 2 * (299 - 63) and b.missing_on_cohort == 2 * 63
    assert b.objective is None and b.status == "missing_on_cohort"
    a = _score(program(inp("signal0"), data), data, BUDGET, start=63)
    b = _score(program(masked, data), data, BUDGET, start=63)
    assert a.count == b.count and a.pearson == pytest.approx(b.pearson, abs=1e-12)


def test_panel_coverage_reports_healthy_cells_and_abstains_for_missing_asset():
    """Expanded Claude counterexample with the fixed-cohort abstention contract."""
    rng = np.random.default_rng(11)
    x = rng.normal(size=(400, 4, 2))
    x[:, :, 1] = 1
    x[:, 0, 1] = 0
    r = 0.01 * rng.normal(size=(400, 4))
    r[1:, 1:] += 0.006 * x[:-1, 1:, 0]
    data = market(r, x)
    masked = Expr("div", (inp("signal0"), inp("signal1")))
    result = _score(program(masked, data), data, BUDGET)
    assert result.coverage == 0.75
    assert [asset.effective for asset in result.assets] == [0, 399, 399, 399]
    assert result.objective is None and result.status == "missing_on_cohort"


# Scenario 15: latent simulator state isolation ---------------------------------------------------
def test_s15_discovery_accepts_only_observables():
    from quantlab.reproducibility.config import PlantedSignalConfig
    from quantlab.simulation import generate

    cfg = PlantedSignalConfig(
        generator="planted_signal",
        n_periods=50,
        n_assets=3,
        n_signals=2,
        mean_return=0.0,
        volatility=0.01,
        cross_correlation=0.2,
        signal_persistence=0.9,
        innovation="gaussian",
        signal_ic=0.2,
        planted_signal_index=0,
    )
    m = generate(cfg, 11)
    with pytest.raises(TypeError):
        MarketData.from_observations(m)
    with pytest.raises(TypeError):
        MarketData(("a",), [0], {}, "forged")
    from quantlab.evaluation.oracle import export_observations

    data = MarketData.from_observations(export_observations(m))
    assert set(data.schema) == {"return", "signal0", "signal1"}


# Scenario 16: sealed evaluation data isolation ---------------------------------------------------
def test_s16_discovery_code_has_no_route_to_sealed_data():
    root = Path(discovery_pkg.__file__).resolve().parent
    files = [*root.glob("*.py"), root.parent / "evaluation" / "discovery_attribution.py"]
    for f in files:
        tree = ast.parse(f.read_text(encoding="utf-8"))
        mods = {n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) and n.module}
        mods |= {a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names}
        assert not any("confirmation" in m or "sealed" in m for m in mods), f
        assert "open_once" not in f.read_text(encoding="utf-8"), f


# Statistical vs executable edge (cross-component with M3 timing) ---------------------------------
def test_m5_horizon_one_label_is_the_delay_zero_return():
    """AUD-X-01. h=1 scores s_t against r_{t+1}: M3 delay 0. Delay 1 earns r_{t+2} (h=2)."""
    rng = np.random.default_rng(9)
    t = 20_000
    rho, phi = 0.1, 0.5
    s = np.zeros(t)
    for i in range(1, t):
        s[i] = phi * s[i - 1] + math.sqrt(1 - phi**2) * rng.normal()
    r = np.zeros(t)
    r[1:] = rho * s[:-1] + math.sqrt(1 - rho**2) * rng.normal(size=t - 1)
    data = market(r[:, None] * 0.01, s[:, None, None])
    h1 = _score(program(inp("signal0"), data, 1), data, BUDGET).pearson
    h2 = _score(program(inp("signal0"), data, 2), data, BUDGET).pearson
    se = 1 / math.sqrt(t)
    assert abs(h1 - rho) < 4 * se and abs(h2 - rho * phi) < 4 * se  # reference: rho * phi**k
