"""Independent re-audit tests for the remediated contract (integration checkpoint 7eec382).

These exercise interfaces introduced by the remediation (directional assessment, fixed
cohort, declared freshness schedule, execution-horizon binding, feasibility boundary). They
skip on subjects that predate those interfaces. Expectations come from closed forms, plain
Python, or explicit hand derivations; production code is never reused as an oracle.

New findings from this re-audit carry IDs AUD-RA-xx. Each confirmed defect has an observed
test plus a strict xfail encoding the corrected behaviour (AssertionError only).
"""

import json
import math
from datetime import UTC, datetime, timedelta

import numpy as np
import pytest

pytest.importorskip("quantlab.discovery", reason="M5 not present in this subject")
from quantlab.discovery.language import Expr
from quantlab.discovery.ledger import Ledger
from quantlab.discovery.market import MarketData
from quantlab.discovery.search import Budget, assess, discover

from quantlab.observations import Observations


def market(returns, signals):
    t = np.arange(len(returns))
    return MarketData.from_observations(Observations(returns, signals, t, t))


def inp(name):
    return Expr("input", (), name)


def budget(attempts=2):
    return Budget(attempts, 50_000_000, 4, 0.5, 0.0)


def _need(obj, *names):
    missing = [n for n in names if not hasattr(obj, n)]
    if missing:
        pytest.skip(f"subject predates the remediated interface ({missing})")


def _panel(beta_pre, beta_post, *, t=800, split=400, n=3, seed=31):
    rng = np.random.default_rng(seed)
    s = rng.normal(size=(t, n, 1))
    r = 0.01 * rng.normal(size=(t, n))
    beta = np.where(np.arange(1, t) < split, beta_pre, beta_post)[:, None]
    r[1:] += beta * s[:-1, :, 0]
    return r, s


def _freeze_assess(tmp_path, r, s, *, split=400, start=None, minimum_ic=0.0, tag="d"):
    data = market(r, s)
    prefix = data.prefix(split)
    path = tmp_path / f"{tag}.jsonl"
    with Ledger(path) as led:
        res = discover(
            prefix, led, algorithm="exhaustive", seed=1, budget=budget(), code_version="a"
        )
        frozen = next(c for c in res.ranked if c.program.inputs == ("signal0",))
        first = len(prefix.origins) - 1 if start is None else start
        score = assess(frozen, data, budget(), led, start=first, minimum_ic=minimum_ic)
    rows = [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines()]
    return frozen, score, rows


# =================================================================================================
# AUD-M5-05: frozen direction, oriented IC and reversal status (closed-form expectations)
# =================================================================================================
@pytest.mark.parametrize(
    ("pre", "post", "direction", "status"),
    [
        (0.008, -0.008, 1, "sign_instability"),
        (0.008, 0.008, 1, "positive_predictability"),
        (-0.008, -0.008, -1, "negative_predictability"),
        (-0.008, 0.008, -1, "sign_instability"),
    ],
)
def test_m505_frozen_direction_and_status(tmp_path, pre, post, direction, status):
    """Discovery fixes d = sign(IC_disc); assessment reports d * IC_assess and its status."""
    r, s = _panel(pre, post)
    frozen, score, _ = _freeze_assess(tmp_path, r, s, minimum_ic=0.08)
    _need(score, "direction", "oriented_pearson", "directional_status")
    assert frozen.score.direction == direction == (1 if frozen.score.pearson > 0 else -1)
    assert score.direction == direction  # frozen, not re-estimated on assessment data
    assert score.oriented_pearson == pytest.approx(direction * score.pearson, abs=1e-15)
    assert abs(score.pearson) > 0.3  # strong, so the 0.08 floor is not the deciding factor
    assert score.directional_status == status


def test_m505_below_floor_is_inconclusive_for_either_sign(tmp_path):
    for k, (pre, post) in enumerate([(0.008, -0.008), (0.008, 0.008)]):
        r, s = _panel(pre, post)
        _, score, _ = _freeze_assess(tmp_path, r, s, minimum_ic=0.99, tag=f"f{k}")
        _need(score, "directional_status")
        assert score.directional_status == "inconclusive"


def test_m505_assessment_receipt_carries_no_ranking_objective(tmp_path):
    """Phase 4 item 1: the assessment receipt must not carry the exploratory objective, while
    discovery receipts still do (ranking happens only in discovery)."""
    r, s = _panel(0.008, -0.008)
    frozen, score, rows = _freeze_assess(tmp_path, r, s)
    _need(score, "directional_status")
    finished = [x for x in rows if x["event"] == "assessment_finished"]
    started = [x for x in rows if x["event"] == "assessment_started"]
    assert len(finished) == len(started) == 1
    assert finished[0]["payload"]["evidence"]["objective"] is None
    assert started[0]["payload"]["frozen_direction"] == frozen.score.direction
    scored = [x for x in rows if x["event"] == "outcome" and x["payload"].get("status") == "scored"]
    assert scored and all(x["payload"]["evidence"]["objective"] is not None for x in scored)


def test_m505_assessment_on_the_discovery_sample_is_rejected(tmp_path):
    data = market(*_panel(0.008, 0.008))
    with Ledger(tmp_path / "a.jsonl") as led:
        res = discover(data, led, algorithm="exhaustive", seed=1, budget=budget(), code_version="a")
        with pytest.raises(ValueError):
            assess(res.ranked[0], data, budget(), led, start=0)


def test_ra03_assessment_window_may_overlap_the_discovery_prefix(tmp_path):
    """AUD-RA-03 (observed, Low): identity inequality is the only out-of-sample check, so a
    superset dataset with start=0 re-scores every discovery row and is accepted."""
    r, s = _panel(0.008, 0.008)
    _, score, rows = _freeze_assess(tmp_path, r, s, start=0)
    started = next(x for x in rows if x["event"] == "assessment_started")
    assert started["payload"]["first_origin_index"] == 0
    assert score.count > 2 * 399  # discovery rows (0..398) are inside the assessment cohort


@pytest.mark.xfail(
    strict=True,
    raises=AssertionError,
    reason="AUD-RA-03: assess does not reject an assessment window overlapping discovery rows",
)
def test_ra03_overlapping_assessment_window_is_rejected(tmp_path):
    r, s = _panel(0.008, 0.008)
    try:
        _freeze_assess(tmp_path, r, s, start=0)
    except ValueError:
        return
    raise AssertionError("overlapping assessment accepted")


# =================================================================================================
# AUD-M5-01/03: fixed cohort, order invariance of abstention and coverage
# =================================================================================================
def _masked_panel():
    rng = np.random.default_rng(11)
    t, n = 400, 4
    s = rng.normal(size=(t, n, 2))
    s[:, :, 1] = 1.0
    s[:, 0, 1] = 0.0  # div(signal0, signal1) invalid on instrument 0 only
    r = 0.01 * rng.normal(size=(t, n))
    r[1:, 1:] += 0.006 * s[:-1, 1:, 0]
    return r, s


def _outcome(rows, expr_obj):
    gen = next(
        x["payload"]["generation"]
        for x in rows
        if x["event"] == "proposal" and x["payload"]["expression"] == expr_obj
    )
    return next(
        x["payload"] for x in rows if x["event"] == "outcome" and x["payload"]["generation"] == gen
    )


def test_m501_coverage_and_abstention_are_order_invariant(tmp_path):
    """Replacement for the coverage half of test_m501_panel_coverage_counts_all_instruments:
    coverage is 3/4 of the cohort wherever the invalid instrument sits, and the decision is
    the same for every position (so the first column has no special role)."""
    from quantlab.discovery.language import expression_object

    r, s = _masked_panel()
    target = expression_object(Expr("div", (inp("signal0"), inp("signal1"))))
    seen = set()
    for k in range(4):
        perm = [(j + k) % 4 for j in range(4)]
        path = tmp_path / f"p{k}.jsonl"
        with Ledger(path) as led:
            discover(
                market(r[:, perm], s[:, perm]),
                led,
                algorithm="exhaustive",
                seed=1,
                budget=budget(80),
                code_version="a",
            )
        rows = [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines()]
        out = _outcome(rows, target)
        ev = out.get("evidence") or {}
        if "assets" not in ev:
            pytest.skip("subject predates per-asset receipts")
        effective = sorted(a["effective"] for a in ev["assets"])
        seen.add((out["status"], round(ev["coverage"], 12), tuple(effective)))
    assert len(seen) == 1
    _, coverage, effective = seen.pop()
    assert coverage == pytest.approx(0.75, abs=1e-12) and effective == (0, 399, 399, 399)


# =================================================================================================
# AUD-RA-01: a fixed declared reference on a multi-date M2 panel repeats one stale value
# =================================================================================================
def _scheduled_panel(tmp_path, reference_day):
    from quantlab.data.features import Freshness
    from quantlab.data.records import Clock, PriceBar, Provenance
    from quantlab.data.storage import DatasetStore, RawSnapshot, sha256
    from quantlab.discovery.language import ValueType
    from quantlab.discovery.market import M2Input

    def day(d):
        return datetime(2026, 2, 1, 21, tzinfo=UTC) + timedelta(days=d)

    store = DatasetStore(tmp_path / "store")
    raw = b"audit fixture: five daily closes"
    snap = RawSnapshot(
        source="synthetic",
        terms="synthetic",
        payload_sha256=sha256(raw),
        resource="fixture",
        retrieved_at=day(9),
    )
    parent = store.put_raw(raw, snap)
    prov = Provenance(source="synthetic", terms="synthetic", raw_sha256=sha256(raw), locator="f")
    bars = tuple(
        PriceBar(
            series="A",
            venue="TEST",
            currency="USD",
            open=10.0 + d,
            high=10.0 + d,
            low=10.0 + d,
            close=10.0 + d,
            start=day(d - 1),
            clock=Clock(observation=day(d), availability=day(d), ingestion=day(9)),
            provenance=prov,
        )
        for d in range(1, 6)
    )
    version = store.publish(
        name="fixed-reference audit",
        partition="synthetic_ground_truth",
        transform="audit",
        rows=bars,
        raw_parents=(parent,),
    )
    source = M2Input(
        "price",
        "bar",
        ("A",),
        ValueType("price", "panel", "USD"),
        freshness=Freshness("exact", expected_reference=day(reference_day)),
    )
    dates = tuple(day(d) for d in range(1, 6))
    return MarketData.from_m2(store, version, dates, ("A",), (source,))


def test_ra01_fixed_reference_repeats_one_close_across_origins(tmp_path):
    """Observed (AUD-RA-01): every origin receives the day-1 close (11.0), although the
    day-2..5 closes (12..15) were each published at their own origin."""
    try:
        data = _scheduled_panel(tmp_path, 1)
    except ImportError:
        pytest.skip("subject predates declared schedules")
    np.testing.assert_array_equal(data.field("price").values[:, 0], [11.0] * 5)


@pytest.mark.xfail(
    strict=True,
    raises=AssertionError,
    reason="AUD-RA-01: one declared reference is applied to every origin of a multi-date panel",
)
def test_ra01_multi_date_panel_rejects_or_uses_per_origin_references(tmp_path):
    try:
        data = _scheduled_panel(tmp_path, 1)
    except ImportError:
        pytest.skip("subject predates declared schedules")
    except ValueError:
        return  # rejecting a single reference for many origins is acceptable
    np.testing.assert_array_equal(data.field("price").values[:, 0], [11.0, 12, 13, 14, 15])


# =================================================================================================
# AUD-X-01: horizon bound to execution delay (replacement test promised in the handoff)
# =================================================================================================
def test_x01_execution_binding_and_bound_horizon_ic_match_oracle(tmp_path):
    """For delay d the only admissible horizon is d + 1, and the IC M5 reports at that horizon
    equals the executable oracle corr(s_t, r_{t+1+d}) = rho * phi**d (anti-persistent DGP)."""
    timing = pytest.importorskip("quantlab.integration.timing")
    from quantlab.backtest.contracts import ExecutionConfig

    rng = np.random.default_rng(15)
    t, rho, phi = 20_000, 0.1, -0.8
    s = np.zeros(t)
    for i in range(1, t):
        s[i] = phi * s[i - 1] + math.sqrt(1 - phi**2) * rng.normal()
    r = np.zeros(t)
    r[1:] = rho * s[:-1] + math.sqrt(1 - rho**2) * rng.normal(size=t - 1)
    data = market(0.01 * r[:, None], s[:, None, None])
    for d in (0, 1, 2):
        cfg = ExecutionConfig(delay=d)
        for h in (1, 2, 3, 4):
            if h == d + 1:
                timing.require_execution_horizon(h, cfg)
            else:
                with pytest.raises(ValueError):
                    timing.require_execution_horizon(h, cfg)
        with Ledger(tmp_path / f"h{d}.jsonl") as led:
            res = discover(
                data,
                led,
                algorithm="exhaustive",
                seed=1,
                budget=budget(),
                code_version="a",
                horizon=d + 1,
            )
        ic = next(c for c in res.ranked if c.program.inputs == ("signal0",)).score.pearson
        assert abs(ic - rho * phi**d) < 4 / math.sqrt(t), (d, ic)
    with pytest.raises(ValueError):
        timing.require_execution_horizon(2, ExecutionConfig(delay=1, timing="next_open"))


# =================================================================================================
# AUD-X-02: feasibility boundary (closed-form budget arithmetic)
# =================================================================================================
def _alloc(weights, ids=None, cash=0.0):
    intents = pytest.importorskip("quantlab.backtest.intents")
    ids = ids or tuple(f"i{k}" for k in range(len(weights)))
    n = len(weights)
    return intents, intents.TargetAllocation(ids, tuple(weights), cash, (0.0,) * n, (1.0,) * n)


def test_x02_solver_residual_within_tolerance_is_repaired_minimally():
    from math import fsum

    intents, target = _alloc([0.5, 0.3, 0.2 + 5e-10])
    audit = intents.validate_allocation(target, target.instruments)
    assert fsum(audit.submitted) <= 1.0
    assert abs(fsum(audit.submitted) - 1.0) <= 8 * math.ulp(1.0)
    assert audit.repair_magnitude <= 1e-9 + 8 * math.ulp(1.0)
    changed = [a != b for a, b in zip(audit.submitted, target.weights, strict=True)]
    assert sum(changed) <= 1  # one coordinate at most


@pytest.mark.parametrize("excess", [2e-9, 1e-6, 1e-3])
def test_x02_material_budget_violation_is_rejected(excess):
    from quantlab.backtest.contracts import InfeasibleAllocation

    intents, target = _alloc([0.5, 0.3, 0.2 + excess])
    with pytest.raises(InfeasibleAllocation):
        intents.validate_allocation(target, target.instruments)


def test_x02_repair_is_equivariant_to_instrument_order():
    intents, a = _alloc([0.5, 0.3, 0.2 + 5e-10], ("x", "y", "z"))
    _, b = _alloc([0.2 + 5e-10, 0.5, 0.3], ("z", "x", "y"))
    ra = dict(
        zip(a.instruments, intents.validate_allocation(a, a.instruments).submitted, strict=True)
    )
    rb = dict(
        zip(a.instruments, intents.validate_allocation(b, a.instruments).submitted, strict=True)
    )
    assert ra == rb


# =================================================================================================
# AUD-M3-01 follow-up: the decimal-grid sizing must never overdraw cash on binary NAV values
# =================================================================================================
def test_m301_decimal_grid_never_buys_beyond_cash_on_binary_nav():
    bt = pytest.importorskip("quantlab.backtest")
    from quantlab.backtest.strategies import ScheduleStrategy

    rng = np.random.default_rng(5)
    worst = 0.0
    for _ in range(300):
        nav = float(rng.uniform(50, 5000))  # arbitrary binary64 values, not decimal literals
        price = float(rng.uniform(0.5, 300))
        lot = float(rng.choice([1.0, 0.1, 0.01, 5.0]))
        w = float(rng.uniform(0.01, 1.0))
        p = np.full((3, 1), price)
        res = bt.BacktestEngine(
            bt.MarketPanel(p, np.zeros((3, 1, 0)), reference_close=p[0].copy()),
            bt.ExecutionConditions.constant(3, 1),
            bt.ExecutionConfig(delay=0, initial_cash=nav, lot_size=lot),
        ).run(ScheduleStrategy(np.array([[w], [np.nan], [np.nan]])))
        worst = min(worst, float(res.cash[0]))
        shares = float(res.positions[0, 0])
        assert shares * price <= w * nav * (1 + 1e-12) + 1e-9
    assert worst >= -1e-9 * 5000


# =================================================================================================
# Phase 4: a declared schedule can never yield unpublished, future or stale information
# =================================================================================================
def test_scheduled_reference_never_returns_unpublished_or_future_information():
    """Brute-force sweep over (decision, declared reference) pairs on an hourly grid.

    Returns for days 2..6 are observed at 21:00; the day-6 return is published 6 h late.
    Oracle (documented 7eec382 contract, features.Freshness.require): exact freshness with a
    declared reference R yields a 2-period window at decision D iff R <= D, R is the NEWEST
    observation published by D, and both window rows are published by D. A newer published
    close therefore makes an older declaration fail closed (it never selects an older window).
    Safety: any returned value must report observation R and equal the brute-force product.
    """
    from quantlab.data.features import FeatureCompiler, Freshness, Input, Window
    from quantlab.data.records import Clock, Provenance, TotalReturn
    from quantlab.data.temporal import TemporalIndex, Unavailable

    def day(d, hour=21):
        return datetime(2026, 1, 1, hour, tzinfo=UTC) + timedelta(days=d)

    prov = Provenance(source="synthetic", terms="synthetic", raw_sha256="0" * 64, locator="a")
    published = {}
    rows = []
    for d in range(2, 7):
        obs = day(d)
        avail = obs + timedelta(hours=6 if d == 6 else 0)
        published[obs] = (avail, 0.01 * d)
        rows.append(
            TotalReturn(
                series="X",
                clock=Clock(observation=obs, availability=avail, ingestion=avail),
                provenance=prov,
                start=day(d - 1),
                value=0.01 * d,
                basis="synthetic",
            )
        )
    compiler = FeatureCompiler(TemporalIndex(rows))
    grid = [day(3) + timedelta(hours=h) for h in range(0, 5 * 24, 1)]
    obs_sorted = sorted(published)
    returned = rejected = 0
    for decision in grid:
        for reference in [*obs_sorted, day(4, 12), day(7)]:
            node = Window(
                Input("return", freshness=Freshness("exact", expected_reference=reference)),
                "rolling_return",
                2,
            )
            computable = reference <= decision and reference in published
            if computable:
                i = obs_sorted.index(reference)
                window = obs_sorted[i - 1 : i + 1] if i >= 1 else []
                newest = max(o for o in obs_sorted if published[o][0] <= decision)
                computable = (
                    newest == reference
                    and len(window) == 2
                    and all(published[o][0] <= decision for o in window)
                )
            try:
                got = compiler.evaluate(node, decision, "X")
            except Unavailable:
                rejected += 1
                assert not computable, (decision, reference)
                continue
            returned += 1
            assert computable, (decision, reference)
            assert got.observation == reference
            expected = math.prod(1 + published[o][1] for o in window) - 1
            assert got.value == pytest.approx(expected, rel=1e-12)
    assert returned > 50 and rejected > 50, (returned, rejected)
