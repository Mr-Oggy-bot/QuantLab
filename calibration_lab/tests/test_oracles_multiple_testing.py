"""Hand-calculated, cross-derivation and established-reference checks for multiple testing."""

from fractions import Fraction

import numpy as np
import pytest
from calibration_lab.oracles import multiple_testing as mt

P = [0.01, 0.04, 0.03, 0.005]


def test_hand_case_four_hypotheses():
    """Sorted p: .005, .01, .03, .04 (original indices 3, 0, 2, 1); m = 4.

    Bonferroni: 4p                                     -> [.04, .16, .12, .02]
    Holm: 4(.005)=.02, 3(.01)=.03, 2(.03)=.06, max(.06, 1(.04)) -> [.03, .06, .06, .02]
    BH: m p / j = .02, .02, .04, .04; running min from the top -> [.02, .04, .04, .02]
    BY: BH * c(4), c(4) = 1 + 1/2 + 1/3 + 1/4 = 25/12
    """
    np.testing.assert_allclose(mt.bonferroni_adjusted(P), [0.04, 0.16, 0.12, 0.02])
    np.testing.assert_allclose(mt.holm_adjusted(P), [0.03, 0.06, 0.06, 0.02])
    np.testing.assert_allclose(mt.bh_adjusted(P), [0.02, 0.04, 0.04, 0.02])
    c4 = float(Fraction(25, 12))
    assert mt.harmonic(4) == pytest.approx(c4, abs=1e-15)
    np.testing.assert_allclose(mt.by_adjusted(P), np.array([0.02, 0.04, 0.04, 0.02]) * c4)


def test_hand_case_ties():
    """p = [.02, .02, .02, .5]. Holm: .08, max(.08, .06), max(.08, .04), .5.

    BH: 4p/j = .08, .04, .0267, .5; running min from the top gives .02667 for all three ties.
    """
    p = [0.02, 0.02, 0.02, 0.5]
    np.testing.assert_allclose(mt.holm_adjusted(p), [0.08, 0.08, 0.08, 0.5])
    np.testing.assert_allclose(mt.bh_adjusted(p), [0.08 / 3] * 3 + [0.5])


@pytest.mark.parametrize("method", ["bonferroni", "holm", "fdr_bh", "fdr_by"])
def test_matches_statsmodels_reference(method):
    multitest = pytest.importorskip("statsmodels.stats.multitest")
    rng = np.random.default_rng(1)
    ours = {
        "bonferroni": mt.bonferroni_adjusted,
        "holm": mt.holm_adjusted,
        "fdr_bh": mt.bh_adjusted,
        "fdr_by": mt.by_adjusted,
    }[method]
    for m in (1, 2, 5, 17, 60):
        p = np.round(rng.uniform(size=m) ** 2, 3)  # rounding creates ties
        ref = multitest.multipletests(p, method=method)[1]
        np.testing.assert_allclose(ours(p), ref, rtol=1e-12, atol=1e-15)


RULES = [
    (mt.bonferroni_adjusted, mt.bonferroni_reject),
    (mt.holm_adjusted, mt.holm_reject),
    (mt.bh_adjusted, mt.bh_reject),
    (mt.by_adjusted, mt.by_reject),
]


@pytest.mark.parametrize(("closed", "rule"), RULES)
def test_closed_form_equals_decision_oracle(closed, rule):
    rng = np.random.default_rng(2)
    for _ in range(200):
        m = int(rng.integers(1, 12))
        p = rng.uniform(size=m) ** rng.uniform(0.5, 4)
        if rng.random() < 0.3:
            p = np.round(p, 2)
        np.testing.assert_allclose(closed(p), mt.adjusted_from_decisions(p, rule), rtol=1e-9)
        for alpha in (0.01, 0.05, 0.1, 0.2):
            np.testing.assert_array_equal(rule(p, alpha), closed(p) <= alpha * (1 + 1e-12))


def test_holm_equals_brute_force_closed_testing():
    rng = np.random.default_rng(3)
    for _ in range(150):
        p = rng.uniform(size=int(rng.integers(1, 9))) ** 3
        np.testing.assert_allclose(
            mt.holm_adjusted(p), mt.closed_bonferroni_adjusted(p), rtol=1e-12
        )


@pytest.mark.parametrize("closed", [r[0] for r in RULES])
def test_adjusted_properties(closed):
    """Adjusted >= raw, <= 1, monotone in raw p, permutation-equivariant, ties equal."""
    rng = np.random.default_rng(4)
    for _ in range(100):
        p = np.round(rng.uniform(size=int(rng.integers(1, 30))), 2)
        a = closed(p)
        assert np.all(a >= p - 1e-15) and np.all(a <= 1)
        order = np.argsort(p, kind="stable")
        assert np.all(np.diff(a[order]) >= -1e-15)
        perm = rng.permutation(p.size)
        np.testing.assert_allclose(closed(p[perm]), a[perm])
        for v in np.unique(p):
            assert np.ptp(a[p == v]) == 0


def test_procedure_ordering_relations():
    """Bonferroni >= Holm; BH <= Holm; BY >= BH (elementwise)."""
    rng = np.random.default_rng(5)
    for _ in range(100):
        p = rng.uniform(size=int(rng.integers(1, 25))) ** 2
        assert np.all(mt.bonferroni_adjusted(p) >= mt.holm_adjusted(p) - 1e-15)
        assert np.all(mt.bh_adjusted(p) <= mt.holm_adjusted(p) + 1e-15)
        assert np.all(mt.by_adjusted(p) >= mt.bh_adjusted(p) - 1e-15)


@pytest.mark.parametrize("closed", [r[0] for r in RULES])
def test_degenerate_inputs_are_refused_not_dropped(closed):
    assert closed([]).size == 0
    for bad in ([0.1, np.nan], [0.1, np.inf], [-0.01], [1.2], [[0.1, 0.2]]):
        with pytest.raises(ValueError):
            closed(bad)
    np.testing.assert_allclose(closed([0.0, 1.0]), closed([0.0, 1.0]))  # boundaries accepted


def test_single_hypothesis_is_unadjusted():
    for closed in (r[0] for r in RULES):
        assert closed([0.037])[0] == pytest.approx(0.037)
