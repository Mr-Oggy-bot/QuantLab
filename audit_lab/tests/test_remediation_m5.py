"""Expanded independent counterexamples for the High findings (remediation verification).

Findings: AUD-M5-01 (panel scoring), AUD-M5-02 (name-keyed / offered proposals),
AUD-M5-05 (sign-free screening), AUD-X-01 (horizon vs execution delay), plus AUD-M5-03
(adversarial candidate-specific missingness).

Interface policy. Scores are read from the *trial ledger* written by ``discover`` and from
``assess`` return values, which are the evidence interfaces, not from private helpers. If a
remediation renames these, ``_evidence`` fails loudly with INTERFACE CHANGED; the original
counterexample must then be preserved and a replacement test documented (handoff §4).
Expectations come from ``reference.stats`` (plain-Python Pearson) or from closed forms.

Every ``xfail(strict=True)`` encodes the *corrected* behaviour: it turns red (XPASS) when the
remediation lands. The paired plain test records today's observed behaviour.
"""

import ast
import itertools
import json
import math
import re
from pathlib import Path

import numpy as np
import pytest

pytest.importorskip("quantlab.discovery", reason="M5 not present in this subject")
import quantlab.discovery as discovery_pkg
from quantlab.discovery.language import Expr, expression_object
from quantlab.discovery.ledger import Ledger
from quantlab.discovery.market import MarketData
from quantlab.discovery.search import Budget, assess, discover
from reference.stats import pearson

from quantlab.observations import Observations


class InterfaceChangedError(AssertionError):
    pass


CHARACTERIZATION = "DEFECT CHARACTERIZATION (observed at 013b0e7); must fail once remediated:"
POLICY = "POLICY SUPERSEDED (documented fixed complete-cohort abstention, 5e5b763):"


def market(returns, signals):
    t = np.arange(len(returns))
    return MarketData.from_observations(Observations(returns, signals, t, t))


def inp(name):
    return Expr("input", (), name)


def budget(attempts):
    return Budget(attempts, 50_000_000, 4, 0.5, 0.0)


def search(data, path, *, attempts, algorithm="exhaustive", seed=1, horizon=1):
    with Ledger(path) as led:
        result = discover(
            data,
            led,
            algorithm=algorithm,
            seed=seed,
            budget=budget(attempts),
            code_version="audit",
            horizon=horizon,
        )
    rows = [json.loads(x) for x in Path(path).read_text(encoding="utf-8").splitlines()]
    return result, rows


def _evidence(rows, expr):
    """Evidence of the outcome paired with the proposal of ``expr`` (matched by raw object)."""
    target = expression_object(expr)
    generations = [
        r["payload"]["generation"]
        for r in rows
        if r["event"] == "proposal" and r["payload"].get("expression") == target
    ]
    if not generations:
        raise InterfaceChangedError(f"INTERFACE CHANGED or not proposed: {target}")
    for r in rows:
        p = r["payload"]
        if r["event"] == "outcome" and p.get("generation") == generations[0]:
            if "status" not in p:
                raise InterfaceChangedError("INTERFACE CHANGED: outcome lacks status")
            return p.get("evidence"), p["status"]
    raise InterfaceChangedError("INTERFACE CHANGED: proposal without paired outcome")


def _pearson(rows, expr):
    ev, status = _evidence(rows, expr)
    if ev is None:
        return None, status
    if "pearson" not in ev:
        raise InterfaceChangedError("INTERFACE CHANGED: evidence lacks pearson")
    return ev["pearson"], status


# =================================================================================================
# AUD-M5-01: instrument permutation and multi-asset aggregation
# =================================================================================================
def _heterogeneous_panel(seed=10, t=600, n=4):
    """Signal predicts each instrument with a different strength; instrument 0 has none."""
    rng = np.random.default_rng(seed)
    s = rng.normal(size=(t, n, 1))
    r = 0.01 * rng.normal(size=(t, n))
    beta = np.array([0.0, 0.004, 0.008, 0.012])[:n]
    r[1:] += beta * s[:-1, :, 0]
    return r, s


def _conventions(r, s, h=1):
    """Reference panel IC aggregations (scores at t against r_{t+h})."""
    x, y = s[:-h, :, 0], r[h:]
    pooled = pearson(list(x.ravel()), list(y.ravel()))
    per_instrument = [pearson(list(x[:, j]), list(y[:, j])) for j in range(r.shape[1])]
    per_date = [pearson(list(x[i]), list(y[i])) for i in range(len(x))]
    return {
        "pooled": pooled,
        "mean_time_series": math.fsum(per_instrument) / len(per_instrument),
        "mean_cross_section": math.fsum(per_date) / len(per_date),
        "column0": per_instrument[0],
    }


@pytest.mark.xfail(strict=True, raises=AssertionError, reason=CHARACTERIZATION + " AUD-M5-01")
def test_m501_score_tracks_column_zero_under_every_rotation(tmp_path):
    """Observed (AUD-M5-01): the reported IC follows whichever instrument is placed first."""
    r, s = _heterogeneous_panel()
    seen = []
    for k in range(4):
        perm = [(j + k) % 4 for j in range(4)]
        _, rows = search(market(r[:, perm], s[:, perm]), tmp_path / f"r{k}.jsonl", attempts=2)
        got, _ = _pearson(rows, inp("signal0"))
        ref = pearson(list(s[:-1, perm[0], 0]), list(r[1:, perm[0]]))
        assert got == pytest.approx(ref, abs=1e-12)
        seen.append(got)
    assert max(seen) - min(seen) > 0.3  # spread across rotations of one and the same panel


def test_m501_score_invariant_under_all_24_instrument_permutations(tmp_path):
    """AUD-M5-01 regression (strict xfail until 5e5b763)."""
    r, s = _heterogeneous_panel()
    values = set()
    for i, perm in enumerate(itertools.permutations(range(4))):
        perm = list(perm)
        _, rows = search(market(r[:, perm], s[:, perm]), tmp_path / f"p{i}.jsonl", attempts=2)
        values.add(round(_pearson(rows, inp("signal0"))[0], 12))
    assert len(values) == 1


def test_m501_score_matches_a_documented_panel_aggregation(tmp_path):
    """AUD-M5-01 regression (strict xfail until 5e5b763).

    Pooled, mean time-series or mean cross-sectional IC is acceptable; column 0 is not.
    """
    r, s = _heterogeneous_panel()
    _, rows = search(market(r, s), tmp_path / "a.jsonl", attempts=2)
    got, _ = _pearson(rows, inp("signal0"))
    refs = _conventions(r, s)
    assert any(
        abs(got - refs[k]) < 1e-9 for k in ("pooled", "mean_time_series", "mean_cross_section")
    ), (got, refs)


def test_m501_guard_replicating_every_instrument_leaves_score_unchanged(tmp_path):
    """Regression guard (passes today; must still pass after remediation).

    Duplicating the whole panel leaves pooled, mean time-series and mean cross-sectional IC
    unchanged, so a correct aggregation must not move. Detects weighting defects in fixes.
    """
    r, s = _heterogeneous_panel()
    _, a = search(market(r, s), tmp_path / "a.jsonl", attempts=2)
    _, b = search(
        market(np.concatenate([r, r], 1), np.concatenate([s, s], 1)),
        tmp_path / "b.jsonl",
        attempts=2,
    )
    assert _pearson(a, inp("signal0"))[0] == pytest.approx(
        _pearson(b, inp("signal0"))[0], abs=1e-12
    )


def _instrument_zero_masked_panel():
    """div(signal0, signal1) is invalid only on instrument 0 (signal1 == 0 there)."""
    rng = np.random.default_rng(11)
    t, n = 400, 4
    s = rng.normal(size=(t, n, 2))
    s[:, :, 1] = 1.0
    s[:, 0, 1] = 0.0
    r = 0.01 * rng.normal(size=(t, n))
    r[1:, 1:] += 0.006 * s[:-1, 1:, 0]
    return r, s


@pytest.mark.xfail(strict=True, raises=AssertionError, reason=CHARACTERIZATION + " AUD-M5-01")
def test_m501_invalid_first_instrument_hides_a_valid_panel(tmp_path):
    """Observed: 3 of 4 instruments are fully valid, yet the candidate is never scored."""
    r, s = _instrument_zero_masked_panel()
    expr = Expr("div", (inp("signal0"), inp("signal1")))
    _, rows = search(market(r, s), tmp_path / "a.jsonl", attempts=80)
    _, status = _evidence(rows, expr)
    assert status == "insufficient_coverage"


@pytest.mark.xfail(
    strict=True,
    raises=AssertionError,
    reason=POLICY + " a 3-of-4 complete candidate abstains instead of being scored. The "
    "coverage half of this assertion is a regression in test_m501_coverage_*",
)
def test_m501_panel_coverage_counts_all_instruments(tmp_path):
    r, s = _instrument_zero_masked_panel()
    expr = Expr("div", (inp("signal0"), inp("signal1")))
    _, rows = search(market(r, s), tmp_path / "a.jsonl", attempts=80)
    ev, status = _evidence(rows, expr)
    assert status == "scored" and ev["coverage"] == pytest.approx(0.75, abs=0.01)


# =================================================================================================
# AUD-M5-02: the planted target must not be privileged by name or handed to the search
# =================================================================================================
def _string_constants(path):
    tree = ast.parse(Path(path).read_text(encoding="utf-8"))
    return {
        n.value for n in ast.walk(tree) if isinstance(n, ast.Constant) and isinstance(n.value, str)
    }


@pytest.mark.xfail(strict=True, raises=AssertionError, reason=CHARACTERIZATION + " AUD-M5-02")
def test_m502_search_source_names_a_specific_signal():
    """Observed: discovery code contains a literal signal name."""
    root = Path(discovery_pkg.__file__).resolve().parent
    names = {
        c for f in root.glob("*.py") for c in _string_constants(f) if re.fullmatch(r"signal\d+", c)
    }
    assert names == {"signal0"}


def test_m502_search_source_is_name_blind():
    """AUD-M5-02 regression (strict xfail until 5e5b763)."""
    root = Path(discovery_pkg.__file__).resolve().parent
    names = {
        c for f in root.glob("*.py") for c in _string_constants(f) if re.fullmatch(r"signal\d+", c)
    }
    assert names == set()


@pytest.mark.parametrize("planted", [0, 1, 2])
def test_m502_first_generation_of_planted_terminal(tmp_path, planted):
    """Observed: every input is offered as a bare terminal in the first generations, so the
    planted predictor is evaluated within the first (inputs + 1) proposals wherever it sits.
    A 'discovery' benchmark therefore needs targets that are not terminals (see bench_unoffered).
    """
    rng = np.random.default_rng(12)
    s = rng.normal(size=(300, 2, 3))
    r = 0.01 * rng.normal(size=(300, 2))
    r[1:] += 0.01 * s[:-1, :, planted]
    _, rows = search(market(r, s), tmp_path / "a.jsonl", attempts=8)
    target = expression_object(inp(f"signal{planted}"))
    gen = [
        x["payload"]["generation"]
        for x in rows
        if x["event"] == "proposal" and x["payload"]["expression"] == target
    ]
    assert gen and gen[0] <= 4


# =================================================================================================
# AUD-M5-05: directional freezing and sign-reversal detection
# =================================================================================================
def _reversal_market(t=800, split=400, beta=0.008, seed=13):
    """IC is +beta-driven before ``split`` and exactly sign-reversed after it."""
    rng = np.random.default_rng(seed)
    s = rng.normal(size=(t, 1, 1))
    r = 0.01 * rng.normal(size=(t, 1))
    sign = np.where(np.arange(1, t) < split, 1.0, -1.0)
    r[1:, 0] += sign * beta * s[:-1, 0, 0]
    return r, s


def _freeze_and_assess(tmp_path, r, s, split):
    data = market(r, s)
    prefix = data.prefix(split)
    with Ledger(tmp_path / "d.jsonl") as led:
        result = discover(
            prefix, led, algorithm="exhaustive", seed=1, budget=budget(2), code_version="audit"
        )
        frozen = next(c for c in result.ranked if c.program.inputs == ("signal0",))
        score = assess(frozen, data, budget(2), led, start=len(prefix.origins) - 1)
    return frozen.score, score


@pytest.mark.xfail(strict=True, raises=AssertionError, reason=CHARACTERIZATION + " AUD-M5-05")
def test_m505_sign_reversed_candidate_keeps_a_high_objective(tmp_path):
    """Observed: discovery IC > 0, assessment IC < 0, assessment objective stays large."""
    r, s = _reversal_market()
    disc, test = _freeze_and_assess(tmp_path, r, s, 400)
    assert disc.pearson > 0.3 and test.pearson < -0.3
    assert test.objective is not None and test.objective > 0.3


def test_m505_sign_reversal_never_yields_a_positive_assessment_objective(tmp_path):
    """AUD-M5-05 regression (strict xfail until 7eec382). Satisfied by objective None; the
    directional semantics are checked separately in test_m505_frozen_direction_*."""
    r, s = _reversal_market()
    _, test = _freeze_and_assess(tmp_path, r, s, 400)
    assert test.objective is None or test.objective <= 0


def test_m505_reference_one_sided_screen_counts_reversals():
    """Reference decision rule the remediation should match (pure Python, no subject code).

    A frozen direction d = sign(IC_discovery) confirms only if d * IC_assessment >= threshold.
    The |IC| rule confirms both signs, so under a symmetric null it doubles the lead rate.
    """

    def one_sided(d_ic, a_ic, thr):
        return math.copysign(1.0, d_ic) * a_ic >= thr

    def two_sided(_d_ic, a_ic, thr):
        return abs(a_ic) >= thr

    cases = [(0.2, 0.15), (0.2, -0.15), (-0.2, -0.15), (-0.2, 0.15), (0.2, 0.01)]
    assert [one_sided(d, a, 0.1) for d, a in cases] == [True, False, True, False, False]
    assert [two_sided(d, a, 0.1) for d, a in cases] == [True, True, True, True, False]


# =================================================================================================
# AUD-M5-03: adversarial candidate-specific missingness
# =================================================================================================
def _selective_mask_market(seed=14, t=3000):
    """signal1 is a causal regime flag z_t in {0, 1}. Returns are predictable only when z=1,
    and very noisy when z=0. div(signal0, signal1) equals signal0 where z=1 and is invalid
    where z=0, so it is 'scored' only on the favourable rows (coverage ~ 0.6 >= 0.5).
    """
    rng = np.random.default_rng(seed)
    z = (rng.random(t) < 0.6).astype(float)
    s = np.zeros((t, 1, 2))
    s[:, 0, 0] = rng.normal(size=t)
    s[:, 0, 1] = z
    noise = np.where(z[:-1] == 1, 0.01, 0.1) * rng.normal(size=t - 1)
    r = np.zeros((t, 1))
    r[1:, 0] = np.where(z[:-1] == 1, 0.01 * s[:-1, 0, 0], 0.0) + noise
    return r, s


def _objectives(tmp_path):
    r, s = _selective_mask_market()
    _, rows = search(market(r, s), tmp_path / "a.jsonl", attempts=80)
    full, _ = _evidence(rows, inp("signal0"))
    masked, status = _evidence(rows, Expr("div", (inp("signal0"), inp("signal1"))))
    return full, masked, status


@pytest.mark.xfail(strict=True, raises=AssertionError, reason=CHARACTERIZATION + " AUD-M5-03")
def test_m503_selective_invalidity_outranks_identical_signal(tmp_path):
    """Observed. On their common eligible rows the two candidates are *identical*, yet the
    masked one wins by a wide margin because each is scored on its own rows."""
    full, masked, status = _objectives(tmp_path)
    assert status == "scored" and 0.5 <= masked["coverage"] < 0.7
    assert masked["objective"] > 2 * full["objective"]


def test_m503_masked_copy_cannot_outrank_its_source_on_common_rows(tmp_path):
    """AUD-M5-03 regression (strict xfail until 5e5b763).

    Meaning preserved: the selectively masked copy must not outrank its identical source.
    The original comparison assumed both are ranked; under the fixed complete cohort the copy
    abstains (no objective), which cannot outrank. The source must still be ranked, so the
    assertion cannot pass vacuously.
    """
    full, masked, _ = _objectives(tmp_path)
    assert full is not None and full["objective"] is not None
    assert masked["objective"] is None or masked["objective"] <= full["objective"] + 1e-12


# =================================================================================================
# AUD-X-01: predictive horizon versus execution delay
# =================================================================================================
def _ar1(t, phi, rho, seed):
    rng = np.random.default_rng(seed)
    s = np.zeros(t)
    for i in range(1, t):
        s[i] = phi * s[i - 1] + math.sqrt(1 - phi**2) * rng.normal()
    r = np.zeros(t)
    r[1:] = rho * s[:-1] + math.sqrt(1 - rho**2) * rng.normal(size=t - 1)
    return s, 0.01 * r


def test_x01_anti_persistent_signal_flips_sign_under_one_period_delay(tmp_path):
    """phi = -0.8: corr(s_t, r_{t+1}) = rho > 0, but the delay-1 executable label r_{t+2}
    has corr rho*phi < 0. M5 at h=1 reports a positive edge for a strategy that loses."""
    t, rho, phi = 20_000, 0.1, -0.8
    s, r = _ar1(t, phi, rho, 15)
    data = market(r[:, None], s[:, None, None])
    _, rows1 = search(data, tmp_path / "h1.jsonl", attempts=2, horizon=1)
    _, rows2 = search(data, tmp_path / "h2.jsonl", attempts=2, horizon=2)
    h1, h2 = _pearson(rows1, inp("signal0"))[0], _pearson(rows2, inp("signal0"))[0]
    se = 1 / math.sqrt(t)
    assert abs(h1 - rho) < 4 * se and abs(h2 - rho * phi) < 4 * se
    assert h1 > 0 > h2


def test_x01_cross_component_m3_pnl_sign_follows_delay():
    """Same DGP executed in M3 (zero costs): hold the asset when s_t > 0.
    Delay 0 earns E[1{s_t>0} r_{t+1}] > 0; delay 1 earns E[1{s_t>0} r_{t+2}] < 0."""
    bt = pytest.importorskip("quantlab.backtest", reason="M3 not present in this subject")
    from quantlab.backtest.strategies import ScheduleStrategy

    t, rho, phi = 20_000, 0.1, -0.8
    s, r = _ar1(t, phi, rho, 16)
    close = 100.0 * np.cumprod(1.0 + r)[:, None]
    panel = bt.MarketPanel(close, np.zeros((t, 1, 0)), reference_close=np.array([100.0]))
    schedule = (s > 0).astype(float)[:, None]
    means = {}
    for delay in (0, 1):
        res = bt.BacktestEngine(
            panel, bt.ExecutionConditions.constant(t, 1), bt.ExecutionConfig(delay=delay)
        ).run(ScheduleStrategy(schedule))
        means[delay] = float(np.mean(res.returns()))
    # Reference: E[1{s>0} * 0.01 * rho * phi^d * s] = 0.01 * rho * phi^d * E[s 1{s>0}]
    half_normal = 1 / math.sqrt(2 * math.pi)
    se = 0.01 * 0.75 / math.sqrt(t)  # generous: sd of daily P&L <= 0.01, ~half the days exposed
    for delay in (0, 1):
        expected = 0.01 * rho * phi**delay * half_normal
        assert abs(means[delay] - expected) < 5 * se, (delay, means[delay], expected)
    assert means[0] > 0 > means[1]
