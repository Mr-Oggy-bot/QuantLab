"""Design calculations against brute force and Monte Carlo."""

import numpy as np
import pytest
from calibration_lab import design as dz
from calibration_lab.metrics import wilson
from scipy.stats import binom, norm


def test_max_passing_count_matches_brute_force():
    for n in (50, 200, 1000):
        for bound in (0.07, 0.08, 0.1):
            brute = max([x for x in range(n + 1) if wilson(x, n)[1] <= bound], default=-1)
            assert dz.max_passing_count(n, bound) == brute


def test_gate_pass_probability_is_a_binomial_cdf_and_monotone():
    n = 1000
    x = dz.max_passing_count(n, 0.08)
    assert dz.gate_pass_probability(0.05, n) == pytest.approx(binom.cdf(x, n, 0.05))
    probs = [dz.gate_pass_probability(p, n) for p in (0.03, 0.05, 0.07, 0.09)]
    assert probs == sorted(probs, reverse=True)
    # Previously recorded (RESEARCH_PREP_REFINEMENT §6): 0.972 at p = .05, R = 1000.
    assert dz.gate_pass_probability(0.05, 1000) == pytest.approx(0.972, abs=0.002)


def test_joint_bounds():
    j = dz.joint_pass([0.9, 0.95])
    assert j["independent"] == pytest.approx(0.855)
    assert j["frechet_lower"] == pytest.approx(0.85) and j["frechet_upper"] == 0.9


def test_selection_probability_matches_monte_carlo():
    """Independent-null approximation checked by direct simulation of the same model."""
    rng = np.random.default_rng(0)
    ic, n_inst, nd, pool, m = 0.05, 10, 500, 50, 5
    lam = dz.noncentrality(ic, n_inst, nd)
    reps = 40000
    ts = lam + rng.normal(size=reps)
    nulls = np.abs(rng.normal(size=(reps, pool - 1)))
    hit = (ts > 0) & ((nulls > np.abs(ts)[:, None]).sum(axis=1) < m)
    mc = hit.mean()
    assert dz.selection_probability(ic, n_inst, nd, pool, m) == pytest.approx(
        mc, abs=4 * np.sqrt(mc * (1 - mc) / reps) + 1e-3
    )


def test_assessment_power_hand_value():
    """lambda = 0.05 sqrt(10 * 500 / 1.0025) = 3.531; power at alpha .05: Phi(3.531 - 1.645)."""
    lam = 0.05 * np.sqrt(5000 / 1.0025)
    assert dz.assessment_power(0.05, 10, 500, 0.05) == pytest.approx(norm.cdf(lam - norm.isf(0.05)))


def test_contains_nominal_probability_matches_monte_carlo():
    rng = np.random.default_rng(3)
    n, p, reps = 300, 0.06, 20000
    xs = rng.binomial(n, p, size=reps)
    hits = np.mean([wilson(int(x), n)[0] <= 0.05 <= wilson(int(x), n)[1] for x in xs])
    assert dz.contains_nominal_probability(p, n) == pytest.approx(hits, abs=0.015)
    assert dz.at_least(3, 7, 1.0) == 1.0 and dz.at_least(1, 1, 0.3) == pytest.approx(0.3)


def test_joint_e1_e2_reduces_to_known_cases():
    from calibration_lab.design import gate_pass_probability, joint_e1_e2

    # One family with equal bounds: exactly the single-family gate.
    assert abs(joint_e1_e2([0.06], 2000, 0.08, 0.08) - gate_pass_probability(0.06, 2000)) < 1e-12
    # A non-binding pooled bound: the product of independent per-family passes.
    rates = [0.05, 0.06, 0.07]
    prod = 1.0
    for p in rates:
        prod *= gate_pass_probability(p, 500)
    assert abs(joint_e1_e2(rates, 500, 0.08, 0.999) - prod) < 1e-12
    # Adding the pooled requirement can only lower acceptance.
    assert joint_e1_e2([0.06] * 8, 2000) <= gate_pass_probability(0.06, 2000) ** 8
    # At 0.06 everywhere E2 binds (design section 8: 0.521 jointly vs 0.598 for E1 alone).
    assert joint_e1_e2([0.06] * 8, 2000) < gate_pass_probability(0.06, 2000) ** 8 - 0.05
