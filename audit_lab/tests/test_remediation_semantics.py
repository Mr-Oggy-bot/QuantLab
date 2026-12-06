"""Independent verification of freshness (AUD-M2-01) and lot-rounding (AUD-M3-01) semantics,
and of the previously untested M3 failure modes F9, F12-F15, F17 (F18 is a review item).

Oracles: ``reference.temporal``-style brute force, exact ``Fraction`` / ``Decimal``
arithmetic, hand-derived closed forms, and explicit double loops. Production arithmetic is
never reused for an expectation.
"""

import copy
import functools
import itertools
import json
import math
import random
from datetime import UTC, datetime, timedelta
from decimal import Decimal, localcontext
from fractions import Fraction
from pathlib import Path

import numpy as np
import pytest


# =================================================================================================
# Freshness (AUD-M2-01): randomized brute-force sweep of the rolling-return window
# =================================================================================================
def _freshness_cases(n_cases=300, seed=20261206):
    rng = random.Random(seed)
    cases = []
    for _ in range(n_cases):
        days = list(range(2, 16))
        if rng.random() < 0.3:  # an occasional missing return creates a gap
            days.remove(rng.choice(days[1:-1]))
        recs = []
        prev = 1
        for d in days:
            delay = rng.choice([0, 0, 0, 3, 30, 50])  # hours after the close
            recs.append((d, prev, delay, round(rng.uniform(-0.03, 0.03), 6)))
            prev = d
        decision_day = rng.randint(4, 16)
        decision_hour = rng.choice([20, 21, 23])
        width = rng.choice([1, 2, 3])
        cases.append((recs, decision_day, decision_hour, width))
    return cases


def _oracle_window(recs, decision, width, at):
    """Brute force: available records, newest ``width`` by observation, contiguity, staleness."""
    available = [x for x in recs if at(x[0]) + timedelta(hours=x[2]) <= decision]
    available.sort(key=lambda x: x[0])
    if len(available) < width:
        return "insufficient", None, None, False
    window = available[-width:]
    for left, right in itertools.pairwise(window):
        if right[1] != left[0]:
            return "gap", None, None, False
    value = Fraction(1)
    for x in window:
        value *= 1 + Fraction(str(x[3]))
    newest = window[-1][0]
    stale = any(at(x[0]) <= decision and x[0] > newest for x in recs)  # scheduled, not yet known
    return "ok", float(value - 1), newest, stale


CHARACTERIZATION = "DEFECT CHARACTERIZATION (observed at 013b0e7); must fail once remediated"
CALENDAR = range(2, 16)  # every scheduled close in the fixture, including deliberately missing ones


@functools.cache
def _freshness_sweep(policy="default"):
    """Run the sweep once per policy; every returned value is checked against the oracle.

    ``default``: the original call, ``Input("return")`` with the subject's default freshness.
    ``scheduled``: from 7eec382, the caller declares the latest *scheduled* close at or before
    the decision (taken from the fixture calendar, never from availability) as the expected
    reference. Under it a window is stale if its newest observation is not that close.
    Returns the case-mix counts and the list of unjustified rejections of fresh windows.
    """
    m2 = pytest.importorskip("quantlab.data.temporal", reason="M2 not present in this subject")
    from quantlab.data.features import FeatureCompiler, Input, Window
    from quantlab.data.records import Clock, Provenance, TotalReturn

    if policy == "scheduled":
        try:
            from quantlab.data.features import Freshness
        except ImportError:
            pytest.skip("subject predates the declared-schedule freshness contract")

    prov = Provenance(source="audit", raw_sha256="0" * 64, locator="fixture", terms="synthetic")

    def at(d):
        return datetime(2026, 1, d, 21, tzinfo=UTC)

    counts = {"ok": 0, "stale_returned": 0, "stale_rejected": 0, "unavailable_ok": 0}
    fresh_rejected = []
    for recs, dday, dhour, width in _freshness_cases():
        records = [
            TotalReturn(
                series="X",
                clock=Clock(
                    observation=at(d),
                    availability=at(d) + timedelta(hours=h),
                    ingestion=at(d) + timedelta(hours=h),
                ),
                provenance=prov,
                start=at(p),
                value=v,
                basis="synthetic",
            )
            for d, p, h, v in recs
        ]
        decision = datetime(2026, 1, dday, dhour, tzinfo=UTC)
        status, value, newest, stale = _oracle_window(recs, decision, width, at)
        source = Input("return")
        if policy == "scheduled":
            scheduled = max(d for d in CALENDAR if at(d) <= decision)
            source = Input("return", freshness=Freshness("exact", expected_reference=at(scheduled)))
            stale = stale or (status == "ok" and newest != scheduled)
        try:
            fv = FeatureCompiler(m2.TemporalIndex(records)).evaluate(
                Window(source, "rolling_return", width), decision, "X"
            )
        except m2.Unavailable:
            if status == "ok" and not stale:  # rejection of a fresh, complete window
                fresh_rejected.append((dday, dhour, width))
            counts["stale_rejected" if status == "ok" else "unavailable_ok"] += 1
            continue
        assert status == "ok", (status, recs, decision, width)  # never a value from a bad window
        assert fv.value == pytest.approx(value, rel=1e-12, abs=1e-15)
        assert fv.observation == at(newest)  # the reported observation is truthful
        counts["stale_returned" if stale else "ok"] += 1
    # Record the case mix so a degenerate sweep cannot pass silently. Under the 7eec382 default
    # contract (exact reference == decision instant) only the ~1/3 of decisions taken exactly
    # at the 21:00 close can return a value, so the returned-window floor is policy-specific.
    # This is a test-quality guard, not a property of the subject.
    floor = 20 if policy == "default" else 50
    assert counts["ok"] > floor and counts["unavailable_ok"] > 20, counts
    return counts, tuple(fresh_rejected)


@pytest.mark.xfail(
    strict=True,
    raises=AssertionError,
    reason="CONTRACT 7eec382 (AUD-RA-05): default exact freshness requires the newest close to "
    "equal the decision instant, so fresh off-close decisions are rejected unless a schedule is "
    "declared. Original assertion kept; replacement: test_freshness_scheduled_reference_*",
)
def test_freshness_sweep_matches_brute_force_and_reports_true_observation():
    """Original guard: every rejection must be justified by the oracle (gap, short, stale)."""
    _, fresh_rejected = _freshness_sweep("default")
    assert fresh_rejected == (), f"{len(fresh_rejected)} fresh windows rejected"


@pytest.mark.xfail(strict=True, raises=AssertionError, reason=CHARACTERIZATION + " AUD-M2-01")
def test_freshness_stale_windows_are_returned_today():
    """Observed (AUD-M2-01) at 013b0e7: stale-but-contiguous windows returned without a flag."""
    counts, _ = _freshness_sweep("default")
    assert counts["stale_returned"] > 0 and counts["stale_rejected"] == 0, counts


def test_freshness_no_stale_window_is_returned_unflagged():
    """AUD-M2-01 regression (was strict xfail until 7eec382)."""
    counts, _ = _freshness_sweep("default")
    assert counts["stale_returned"] == 0, counts


def test_freshness_scheduled_reference_sweep_is_exact_safe_and_live():
    """Replacement for the original guard under the declared-schedule contract.

    Safety: no stale or incomplete window is ever returned, and every returned value and
    observation equals the brute-force oracle. Liveness: no fresh, complete window is rejected.
    """
    counts, fresh_rejected = _freshness_sweep("scheduled")
    assert counts["stale_returned"] == 0, counts
    assert fresh_rejected == (), fresh_rejected


# =================================================================================================
# Lot rounding (AUD-M3-01): exact grid sweep
# =================================================================================================
LOT_GRIDS = [  # (NAV, price, lot) with exact decimal inputs; target lots = w * NAV / (P * lot)
    ("100", "1", "1"),
    ("1000", "10", "1"),
    ("100", "0.5", "2"),
    ("250", "2.5", "1"),
]


@functools.cache
def _lot_sweep():
    bt = pytest.importorskip("quantlab.backtest", reason="M3 not present in this subject")
    from quantlab.backtest.strategies import ScheduleStrategy

    out = []
    for nav, price, lot in LOT_GRIDS:
        for k in range(1, 100):
            w = Fraction(k, 100)
            exact = w * Fraction(nav) / (Fraction(price) * Fraction(lot))
            oracle = math.floor(exact) * Fraction(lot)  # shares
            p = np.full((3, 1), float(price))
            res = bt.BacktestEngine(
                bt.MarketPanel(p, np.zeros((3, 1, 0)), reference_close=p[0].copy()),
                bt.ExecutionConditions.constant(3, 1),
                bt.ExecutionConfig(delay=0, initial_cash=float(nav), lot_size=float(lot)),
            ).run(ScheduleStrategy(np.array([[k / 100], [np.nan], [np.nan]])))
            out.append((nav, price, lot, k, float(oracle), float(res.positions[0, 0]), res))
    return out


def test_lot_rounding_guard_never_overbuys_and_never_overdraws():
    """Regression guard (passes today; must still pass after any remediation)."""
    for nav, price, lot, k, oracle, got, res in _lot_sweep():
        assert got <= oracle + 1e-9 * float(lot), (nav, price, lot, k, got, oracle)
        assert float(res.cash[0]) >= -1e-9, (nav, price, lot, k)
        assert abs(got / float(lot) - round(got / float(lot))) < 1e-9  # whole lots only


@pytest.mark.xfail(strict=True, raises=AssertionError, reason=CHARACTERIZATION + " AUD-M3-01")
def test_lot_rounding_losses_are_exactly_one_lot_on_exact_grid_points():
    """Observed (AUD-M3-01): every mismatch is exactly one lot short on an exact grid point."""
    misses = [(n, p, lot, k, o, g) for n, p, lot, k, o, g, _ in _lot_sweep() if g != o]
    assert misses
    assert all(abs((o - g) - float(lot)) < 1e-9 for _, _, lot, _, o, g in misses)


def test_lot_rounding_reaches_every_exact_grid_target():
    """AUD-M3-01 regression (was strict xfail until 5e5b763)."""
    misses = [(n, p, lot, k, o, g) for n, p, lot, k, o, g, _ in _lot_sweep() if g != o]
    assert misses == []


# =================================================================================================
# F9: adapter price-index drift over a long horizon
# =================================================================================================
def test_f9_total_return_index_drift_within_forward_error_bound():
    pytest.importorskip("quantlab.backtest", reason="M3 not present in this subject")
    from quantlab.backtest.adapters import panel_from_synthetic
    from quantlab.evaluation.oracle import export_observations
    from quantlab.reproducibility.config import NullMarketConfig
    from quantlab.simulation import generate

    t = 5000
    cfg = NullMarketConfig(
        generator="null_market",
        n_periods=t,
        n_assets=2,
        n_signals=1,
        mean_return=0.0003,
        volatility=0.02,
        cross_correlation=0.2,
        signal_persistence=0.5,
        innovation="gaussian",
    )
    market = generate(cfg, 77)
    panel = panel_from_synthetic(market)
    r = np.asarray(export_observations(market).returns)
    u = 2.0**-53
    worst = 0.0
    with localcontext() as ctx:
        ctx.prec = 60
        for j in range(r.shape[1]):
            level = Decimal(100)
            for i in range(t):
                level *= 1 + Decimal(float(r[i, j]))  # exact binary value of each float return
                if i in (t // 2, t - 1):
                    rel = abs((Decimal(float(panel.close[i, j])) - level) / level)
                    worst = max(worst, float(rel))
    # Forward bound for a running product of T terms: (T + 1) u (first order).
    assert worst <= (t + 1) * u, worst


# =================================================================================================
# F12-F14: metrics and inference hand cases (Windows-runnable)
# =================================================================================================
@pytest.mark.parametrize(
    "name", ["annualized_return", "annualized_volatility", "sharpe_ratio", "sortino_ratio"]
)
def test_f12_annualised_metrics_require_explicit_periods(name):
    metrics = pytest.importorskip("quantlab.backtest.metrics")
    with pytest.raises(TypeError):
        getattr(metrics, name)([0.01, -0.02, 0.03])


def test_f13_sortino_uses_full_sample_downside_deviation():
    metrics = pytest.importorskip("quantlab.backtest.metrics")
    r = [0.02, -0.01, 0.03, -0.02]
    mean = math.fsum(r) / 4
    dd_full = math.sqrt(math.fsum(min(x, 0.0) ** 2 for x in r) / 4)  # spec: over all n
    dd_subset = math.sqrt(math.fsum(x * x for x in r if x < 0) / 2)  # mutant
    expected = math.sqrt(252) * mean / dd_full
    assert metrics.sortino_ratio(r, 252) == pytest.approx(expected, rel=1e-12)
    assert abs(expected - math.sqrt(252) * mean / dd_subset) > 1.0  # the mutant is detectable


@pytest.mark.parametrize(("lags", "expected"), [(0, 2.0), (1, 1.6), (2, 2 - 0.8 * 2 / 3)])
def test_f14_newey_west_bartlett_weights_hand_case(lags, expected):
    """x = [1,2,0,4,3]: e = [-1,0,-2,2,1]; gamma0 = 10/5 = 2; gamma1 = -2/5; gamma2 = 0.
    L=1: 2 + 2(1 - 1/2)(-0.4) = 1.6.  L=2: 2 + 2(2/3)(-0.4) + 2(1/3)(0) = 1.4666...
    An L vs L+1 off-by-one gives 2 + 2(2/3)(-0.4) = 1.4667 at L=1, detectably different."""
    inference = pytest.importorskip("quantlab.backtest.inference")
    got = inference.newey_west_long_run_variance([1.0, 2.0, 0.0, 4.0, 3.0], lags)
    assert got == pytest.approx(expected, rel=1e-12)


# =================================================================================================
# F15: purged k-fold and walk-forward splits vs an explicit double-loop oracle
# =================================================================================================
def _oracle_kfold_train(n, a, b, h, e):
    test_spans = [(i, i + h) for i in range(a, b)]
    train = []
    for j in range(n):
        if a <= j < b:
            continue
        overlaps = any(not (j + h < lo or j > hi) for lo, hi in test_spans)
        embargoed = b <= j < b + e  # embargo only *after* the test fold
        if not overlaps and not embargoed:
            train.append(j)
    return train


@pytest.mark.parametrize(("h", "e"), [(0, 0), (2, 0), (0, 3), (2, 3), (5, 1)])
def test_f15_purged_kfold_matches_double_loop_oracle(h, e):
    splits = pytest.importorskip("quantlab.backtest.splits")
    n, k = 30, 4
    for train, test in splits.purged_kfold_splits(n, k, h, e):
        a, b = int(test[0]), int(test[-1]) + 1
        assert list(test) == list(range(a, b))
        assert list(train) == _oracle_kfold_train(n, a, b, h, e), (a, b, h, e)


@pytest.mark.parametrize(("h", "e"), [(0, 0), (2, 0), (2, 3)])
def test_f15_walk_forward_trains_only_on_purged_past(h, e):
    splits = pytest.importorskip("quantlab.backtest.splits")
    n = 40
    for train, test in splits.purged_walk_forward_splits(n, 7, h, e, min_train=5):
        a, b = int(test[0]), int(test[-1]) + 1
        expect = [j for j in _oracle_kfold_train(n, a, b, h, e) if j < a]
        assert list(train) == expect
        assert all(j + h < a for j in train)  # every training label ends before the test starts


# =================================================================================================
# F17: common random numbers are invariant to campaign order
# =================================================================================================
def _phantom_spec():
    import quantlab

    root = Path(quantlab.__file__).resolve().parents[2]
    spec = json.loads((root / "configs" / "m3_phantom_alpha.json").read_text(encoding="utf-8"))
    for dgp in spec["dgps"].values():
        dgp["n_periods"], dgp["n_assets"] = 150, 4
    return spec


def test_f17_run_seed_outputs_do_not_depend_on_dgp_or_strategy_order(monkeypatch):
    pa = pytest.importorskip("quantlab.evaluation.phantom_alpha", reason="M3 not present")
    spec = _phantom_spec()
    forward = {(r["dgp"], r["strategy"], r["variant"]): r for r in pa.run_seed(spec, 4242)}
    reverse_spec = copy.deepcopy(spec)
    reverse_spec["dgps"] = dict(reversed(list(spec["dgps"].items())))
    monkeypatch.setattr(pa, "STRATEGIES", dict(reversed(list(pa.STRATEGIES.items()))))
    backward = {(r["dgp"], r["strategy"], r["variant"]): r for r in pa.run_seed(reverse_spec, 4242)}
    assert forward.keys() == backward.keys()
    for key, rec in forward.items():
        assert json.dumps(rec, sort_keys=True) == json.dumps(backward[key], sort_keys=True), key


def test_f17_planted_with_zero_ic_is_bit_identical_to_null():
    """The preregistered CRN claim: planted(rho=0) == null_market for the same seed."""
    pytest.importorskip("quantlab.evaluation.phantom_alpha", reason="M3 not present")
    from quantlab.reproducibility.config import NullMarketConfig, PlantedSignalConfig
    from quantlab.simulation import generate

    spec = _phantom_spec()
    null = dict(spec["dgps"]["null"])
    planted = dict(spec["dgps"]["planted"], signal_ic=0.0)
    a = generate(NullMarketConfig(**null), 99).content_hashes()
    b = generate(PlantedSignalConfig(**planted), 99).content_hashes()
    assert a["returns"] == b["returns"] and a["signals"] == b["signals"]
