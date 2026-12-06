"""Arm definitions, information boundaries and metric calculations."""

import math

import numpy as np
import pytest
from calibration_lab import arms as am
from calibration_lab import environments as ev
from calibration_lab import harness as hs
from calibration_lab import metrics as mx

CFG = am.ArmConfig(discovery=200, gap=5, assessment=250, frozen=5, draws=199, mean_block=3.0)


def _market(name="A6_mixture", seed=0, pool=20, instruments=3, cfg=CFG):
    return ev.ENVIRONMENTS[name](np.random.default_rng(seed), cfg.periods, instruments, pool)


def _run(scores, market, cfg=CFG, seed=1):
    lookback = np.array([c.lookback for c in market.candidates])
    fixed = np.array([c.fixed_direction for c in market.candidates])
    return am.run_arms(scores, lookback, cfg, np.random.default_rng(seed), fixed=fixed)


# ------------------------------------------------------------------------------------------
# Arm structure
# ------------------------------------------------------------------------------------------
def test_arms_share_the_frozen_family_and_direction():
    m = _market()
    out = _run(m.scores, m)
    for a in ("C", "C_BH", "D"):
        np.testing.assert_array_equal(out[a].selected, out["B"].selected)
        np.testing.assert_array_equal(out[a].direction, out["B"].direction)
    for o in out.values():
        assert o.selected.size == o.rejected.size == o.abstained.size == o.direction.size
        assert o.selected.size <= CFG.frozen


def test_e_family_has_one_member_per_correlation_cluster():
    m = _market("A3_redundant_true", pool=20)
    out = _run(m.scores, m)
    disc = m.scores[: CFG.discovery][:, out["E"].selected]
    c = np.corrcoef(disc, rowvar=False)
    assert np.all(np.abs(c[~np.eye(c.shape[0], dtype=bool)]) < CFG.dedup_corr)
    decisions = {p["decision"] for p in out["E"].provenance}
    assert decisions <= {"frozen", "duplicate", "below_rank", "degenerate_in_discovery"}
    assert len(out["E"].provenance) == len(m.candidates)  # every candidate recorded


def test_discovery_never_reads_gap_or_assessment_rows():
    """Poison every non-discovery row: B–E frozen families and directions are unchanged."""
    m = _market()
    poisoned = m.scores.copy()
    poisoned[CFG.discovery :] = 1e6 * np.random.default_rng(9).normal(
        size=poisoned[CFG.discovery :].shape
    )
    a, b = _run(m.scores, m), _run(poisoned, m)
    for arm in ("B", "C", "D", "E"):
        np.testing.assert_array_equal(a[arm].selected, b[arm].selected)
        np.testing.assert_array_equal(a[arm].direction, b[arm].direction)


def test_assessment_never_reads_discovery_or_gap_rows():
    """Poison the gap rows: assessment decisions depend on assessment rows only."""
    m = _market()
    base = _run(m.scores, m)
    poisoned = m.scores.copy()
    poisoned[CFG.discovery : CFG.discovery + CFG.gap] = 1e6  # gap rows are read by nobody but A
    other = _run(poisoned, m)
    for arm in ("B", "C", "C_BH", "D", "E"):
        np.testing.assert_array_equal(base[arm].rejected, other[arm].rejected)
        np.testing.assert_allclose(base[arm].lower_bound, other[arm].lower_bound)


def test_direction_is_frozen_before_assessment():
    """Flipping the sign of the assessment rows changes decisions, never the direction."""
    m = _market("A1_strong", pool=10)
    flipped = m.scores.copy()
    a0 = CFG.discovery + CFG.gap
    flipped[a0:] *= -1
    a, b = _run(m.scores, m), _run(flipped, m)
    for arm in ("B", "D", "E"):
        np.testing.assert_array_equal(a[arm].direction, b[arm].direction)
    assert a["D"].rejected.any() and not b["D"].rejected.any()


def test_vault_is_one_shot_and_requires_a_frozen_family():
    v = am.AssessmentVault(np.zeros((10, 3)))
    with pytest.raises(RuntimeError):
        v.open(np.array([0, 1]), np.array([1, 0]))
    v.open(np.array([0, 1]), np.array([1, -1]))
    with pytest.raises(RuntimeError):
        v.open(np.array([0]), np.array([1]))


def test_e_abstains_when_the_gap_is_shorter_than_the_lookback():
    cfg = am.ArmConfig(discovery=200, gap=0, assessment=250, frozen=5, draws=99)
    m = _market("A5_costs", cfg=cfg)  # cost candidates have lookback 1
    out = _run(m.scores, m, cfg)
    assert out["E"].status == "ineligible_gap" and out["E"].selected.size == 0
    rec = mx.score_outcome(out["E"], m.theta, m.candidates)
    assert rec["status"] == "ineligible_gap" and rec["R"] == 0


def test_degenerate_assessment_score_abstains_in_every_arm():
    m = _market("N1_iid_gaussian", pool=8)
    scores = m.scores.copy()
    out0 = _run(scores, m)
    j = out0["B"].selected[0]
    scores[CFG.discovery + CFG.gap :, j] = 0.5  # constant positive assessment score
    lookback = np.array([c.lookback for c in m.candidates])
    alone = am.run_arms(scores, lookback, CFG, np.random.default_rng(1), arms=("B", "D"))
    for arm in ("B", "D"):  # isolated, so the abstention rule itself is what is checked
        i = int(np.flatnonzero(alone[arm].selected == j)[0])
        assert alone[arm].abstained[i] and not alone[arm].rejected[i]
    out = _run(scores, m)
    for arm in ("B", "C", "C_BH", "D"):
        i = int(np.flatnonzero(out[arm].selected == j)[0])
        assert out[arm].abstained[i] and not out[arm].rejected[i]


# ------------------------------------------------------------------------------------------
# Metrics
# ------------------------------------------------------------------------------------------
def test_wilson_known_value():
    lo, hi = mx.wilson(5, 100)
    assert lo == pytest.approx(0.02154, abs=5e-5) and hi == pytest.approx(0.11175, abs=5e-5)
    assert mx.wilson(0, 10)[0] == 0.0


def _outcome(selected, direction, rejected, abstained=None):
    selected = np.array(selected)
    return am.ArmOutcome(
        "X",
        selected,
        np.array(direction),
        np.array(rejected),
        np.zeros(selected.size, bool) if abstained is None else np.array(abstained),
        np.full(selected.size, -np.inf),
        True,
    )


def test_score_outcome_hand_case():
    """theta = [.1, 0, -.1, .2]; family [0, 1, 2, 3] with direction [+, +, -, -].

    Oriented truth [.1, 0, .1, -.2]: false nulls {0, 2}. Rejected {0, 1, 3} gives V = 2
    (hypotheses 1 and 3), S = 1, FDP = 2/3. Hypothesis 3 is a true signal frozen with the wrong
    sign, which makes it a false discovery.
    """
    cands = [
        ev.Candidate("a", 0.1, "M"),
        ev.Candidate("b", 0.0),
        ev.Candidate("c", -0.1, "N"),
        ev.Candidate("d", 0.2, "M"),
    ]
    rec = mx.score_outcome(
        _outcome([0, 1, 2, 3], [1, 1, -1, -1], [True, True, False, True]),
        np.array([0.1, 0, -0.1, 0.2]),
        cands,
    )
    assert (rec["V"], rec["S"], rec["R"], rec["true_nulls"], rec["false_nulls"]) == (2, 1, 3, 2, 2)
    assert rec["family"] == 4 and rec["abstained"] == 0
    assert rec["mechanisms_recovered"] == ["M"]


def test_fdr_is_the_mean_of_per_replication_fdp_not_pooled():
    """FDP_r = 0, 1/2, 1 -> FDR = 1/2, while pooled V/R = 2/4 = 0.5 by coincidence here.

    A second set (FDP 0, 0, 1/10) separates them: FDR = 1/30, pooled = 1/12.
    """

    def rec(v, s):
        return {
            "V": v,
            "S": s,
            "R": v + s,
            "false_nulls": s,
            "true_nulls": v,
            "mechanisms_recovered": [],
            "covered_all": None,
            "covered_count": 0,
            "covered_eligible": 0,
            "abstained": 0,
            "family": 5,
            "status": "ok",
            "seconds": 0.0,
        }

    a = mx.summarize([rec(0, 1), rec(1, 1), rec(1, 0)], 1)
    assert a["fdr"] == pytest.approx(0.5) and a["fwer"] == pytest.approx(2 / 3)
    b = mx.summarize([rec(0, 1), rec(0, 1), rec(1, 9)], 1)
    assert b["fdr"] == pytest.approx(1 / 30)
    assert b["per_hypothesis_type1"] == pytest.approx(1.0)  # 1 false of 1 true null


def test_abstentions_are_counted_not_hidden():
    cands = [ev.Candidate(n, 0.0) for n in "abc"]
    rec = mx.score_outcome(
        _outcome([0, 1, 2], [1, 1, 1], [False, False, False], [True, False, True]),
        np.zeros(3),
        cands,
    )
    assert rec["abstained"] == 2 and rec["family"] == 3
    s = mx.summarize([rec], 0)
    assert s["abstention_rate"] == pytest.approx(2 / 3)


# ------------------------------------------------------------------------------------------
# Runner
# ------------------------------------------------------------------------------------------
def test_replication_is_deterministic_and_order_free():
    cfg = am.ArmConfig(discovery=100, gap=2, assessment=120, frozen=3, draws=49)
    task = ("N2_factor", 3, cfg.__dict__, 77, 3, 10, am.ARMS)

    def strip(rec):  # CPU timings legitimately differ between runs
        rec = dict(rec, generation_seconds=None)
        rec["arms"] = {k: dict(v, seconds=None) for k, v in rec["arms"].items()}
        return rec

    assert strip(hs.replicate(task)) == strip(hs.replicate(task))
    a = hs.seeds_for(77, "N2_factor", 3)[0].normal(size=4)
    b = hs.seeds_for(77, "N2_factor", 3)[0].normal(size=4)
    np.testing.assert_array_equal(a, b)
    assert not np.array_equal(a, hs.seeds_for(77, "N3_garch", 3)[0].normal(size=4))


@pytest.mark.statistical
def test_small_calibration_separates_naive_from_corrected_arms():
    """N1, m = 5 frozen true nulls, R = 200 replications, B = 199.

    Expected FWER: B ~ 1 - .95^5 = .23; Holm and Romano–Wolf <= .05 (99.9% upper bound for
    p = .05 at n = 200 is about 23 of 200). A, which selects and tests on the same rows,
    should be far above alpha.
    """
    cfg = am.ArmConfig(discovery=150, gap=2, assessment=200, frozen=5, draws=199, mean_block=1.0)
    counts = dict.fromkeys(am.ARMS, 0)
    for r in range(200):
        out = hs.replicate(("N1_iid_gaussian", r, cfg.__dict__, 2026, 2, 20, am.ARMS))
        for a, rec in out["arms"].items():
            counts[a] += rec["V"] >= 1
    assert counts["A"] > 100, counts
    assert 25 <= counts["B"] <= 70, counts
    assert counts["C"] <= 23 and counts["D"] <= 23, counts
    assert (
        counts["D"] >= counts["C"] - 3
    )  # RW is not more conservative than Holm here (up to MC noise)
    assert math.isfinite(counts["E"])


def test_windows_are_disjoint_and_chronological():
    for cfg in (CFG, am.ArmConfig(discovery=10, gap=0, assessment=7, frozen=2)):
        d, a = cfg.windows()
        assert d.start == 0 and d.stop == cfg.discovery
        assert a.start == cfg.discovery + cfg.gap >= d.stop and a.stop == cfg.periods
        assert a.stop - a.start == cfg.assessment


def test_every_candidate_has_a_provenance_record_including_failures():
    """A candidate that is degenerate in discovery is recorded, not silently dropped."""
    m = _market("A3_redundant_true", pool=12)
    scores = m.scores.copy()
    scores[: CFG.discovery, 0] = 0.0  # degenerate in discovery
    out = _run(scores, m)
    prov = {p["candidate"]: p["decision"] for p in out["E"].provenance}
    assert len(prov) == len(m.candidates) and prov[0] == "degenerate_in_discovery"
    frozen = [p for p in out["E"].provenance if p["decision"] == "frozen"]
    assert len(frozen) == out["E"].selected.size


# ------------------------------------------------------------------------------------------
# Fixed-direction hypotheses and mechanism labels (pilot v1 defects)
# ------------------------------------------------------------------------------------------
def test_fixed_direction_is_never_flipped_and_ranks_by_signed_strength():
    t = np.array([-5.0, 3.0, 1.0, -2.0])
    sel, direction, _ = am.freeze(t, 2)
    assert sel.tolist() == [0, 1] and direction.tolist() == [-1, 1]
    sel, direction, _ = am.freeze(t, 2, fixed=np.array([1, 0, 0, -1]))
    # candidate 0 points the wrong way for its one-sided hypothesis (strength -5, ranked
    # last); candidate 3 is one-sided negative and its t = -2 supports it (strength 2)
    assert sel.tolist() == [1, 3] and direction.tolist() == [1, -1]
    sel, direction, _ = am.freeze(t, 2, fixed=np.array([1, 0, 0, 1]))
    assert sel.tolist() == [1, 2] and direction.tolist() == [1, 1]


def test_net_of_cost_hypotheses_are_tested_only_as_written():
    """A5: every frozen direction is +1 in every arm; the only false null is the slow signal."""
    cfg = am.ArmConfig(discovery=300, gap=5, assessment=300, frozen=5, draws=99)
    m = _market("A5_costs", cfg=cfg, pool=12)
    out = _run(m.scores, m, cfg)
    for o in out.values():
        assert np.all(o.direction == 1)
    names = [c.name for c, f in zip(m.candidates, m.false_null, strict=True) if f]
    assert names == ["slow_signal_net"]


def test_composite_mechanism_label_is_not_counted_as_recovery():
    cands = (
        ev.Candidate("x1", 1.0, "M1"),
        ev.Candidate("x2", 1.0, "M1+M2"),
        ev.Candidate("x2_perp", 1.0, "M2"),
    )
    o = am.ArmOutcome(
        "D",
        np.array([0, 1]),
        np.array([1, 1]),
        np.array([True, True]),
        np.zeros(2, bool),
        np.zeros(2),
        True,
    )
    theta = np.array([1.0, 1.0, 1.0])
    rec = mx.score_outcome(o, theta, cands, ("M1", "M2"))
    assert rec["mechanisms_recovered"] == ["M1"] and rec["S"] == 2
    summary = mx.summarize([rec], 2)
    assert summary["mechanism_recovery"] == 0.5 <= 1.0


@pytest.mark.parametrize("studentize", ["bootstrap_se", "iid"])
def test_arm_d_uses_the_configured_studentisation(studentize):
    """Arm D equals the oracle stepdown on the same indices for the configured studentiser."""
    from calibration_lab.oracles import resampling as rs

    cfg = am.ArmConfig(
        discovery=200, gap=5, assessment=250, frozen=5, draws=199, studentize=studentize
    )
    m = _market("A6_mixture", cfg=cfg)
    out = _run(m.scores, m, cfg, seed=7)["D"]
    idx = rs.stationary_bootstrap_indices(
        cfg.assessment, cfg.mean_block, cfg.draws, np.random.default_rng(7)
    )
    oriented = m.scores[cfg.discovery + cfg.gap :][:, out.selected] * out.direction
    stats = rs.bootstrap_statistics(oriented, idx, studentize=studentize)
    np.testing.assert_array_equal(out.rejected, rs.romano_wolf_reject(stats.t, stats.tstar, 0.05))
    np.testing.assert_allclose(out.lower_bound, rs.simultaneous_lower_bounds(stats, 0.05))


def test_arm_config_enforces_block_studentisation_constraints():
    with pytest.raises(ValueError):
        am.ArmConfig(discovery=10, gap=0, assessment=10, frozen=1, studentize="block_batch")
    with pytest.raises(ValueError):
        am.ArmConfig(
            discovery=10, gap=0, assessment=10, frozen=1, resampling="circular", mean_block=2.5
        )
    cfg = am.ArmConfig(
        discovery=200,
        gap=5,
        assessment=250,
        frozen=5,
        draws=99,
        resampling="circular",
        mean_block=5.0,
        studentize="block_batch",
    )
    assert cfg.block == 5
    m = _market("N8_overlapping_horizon", cfg=cfg)
    out = _run(m.scores, m, cfg)
    assert out["D"].selected.size == 5
