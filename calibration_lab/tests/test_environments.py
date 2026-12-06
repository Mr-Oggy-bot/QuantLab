"""Monte Carlo verification of every analytic truth theta_j, and environment metadata."""

import math

import numpy as np
import pytest
from calibration_lab import environments as ev
from calibration_lab.oracles.resampling import newey_west_se

TRUTH_CHECKED = [n for n, e in ev.ENVIRONMENTS.items() if e.assumption != "information_violation"]


@pytest.mark.statistical
@pytest.mark.parametrize("name", TRUTH_CHECKED)
def test_analytic_theta_matches_long_simulation(name):
    """Sample mean of each score column is within 5 HAC standard errors of its stated theta.

    The HAC lag is 60 periods: it covers the persistent cost-candidate scores (phi = 0.95).
    Regime and break scores are mean-checked against the full-sample average, which is the
    stated theta.
    """
    env = ev.ENVIRONMENTS[name]
    rng = np.random.default_rng(abs(hash(name)) % 2**32)
    m = env(rng, 40000, 4, 8)
    assert m.scores.shape == (40000, 8)
    for j, cand in enumerate(m.candidates):
        x = m.scores[:, j]
        se = newey_west_se(x, lags=60)
        assert abs(x.mean() - cand.theta) <= 5 * se, (name, cand, x.mean(), se)


def test_truths_are_exact_where_derived():
    s = ev.SIGMA
    m = ev.ENVIRONMENTS["A5_costs"](np.random.default_rng(0), 50, 2, 6)
    th = {c.name: c.theta for c in m.candidates}
    assert th["fast_signal_net"] == pytest.approx(s * (0.05 - 0.06 * math.sqrt(4 / math.pi)))
    assert th["fast_signal_net"] < 0 < th["slow_signal_net"]
    m = ev.ENVIRONMENTS["A4_incremental"](np.random.default_rng(0), 50, 2, 6)
    th = {c.name: c.theta for c in m.candidates}
    assert th["x2_perp_x1"] == pytest.approx(s * 0.02 * 0.8)
    m = ev.ENVIRONMENTS["A2_interaction"](np.random.default_rng(0), 50, 2, 6)
    th = {c.name: c.theta for c in m.candidates}
    assert th["x1"] == th["x2"] == 0 and th["mul(x1,x2)"] > 0


def test_in_sample_demeaning_biases_the_null_statistic_upward():
    """Stambaugh: E[(s_t - s_bar) r_{t+1}] = -E[s_bar r_{t+1}] > 0 when corr(u, e) < 0.

    Identical draws with and without demeaning; 300 replications at T = 200, N = 1.
    """
    diffs = []
    for r in range(300):
        causal = ev.gen_stambaugh(np.random.default_rng(r), 200, 1, 1)
        biased = ev.gen_stambaugh(np.random.default_rng(r), 200, 1, 1, demean=True)
        diffs.append(biased.scores.mean() - causal.scores.mean())
    diffs = np.array(diffs)
    assert diffs.mean() > 4 * diffs.std(ddof=1) / math.sqrt(diffs.size)


def test_metadata_and_gating():
    gating = {n for n, e in ev.ENVIRONMENTS.items() if e.gates_error_control}
    assert gating == {
        f"N{i}_" + s
        for i, s in [
            (1, "iid_gaussian"),
            (2, "factor"),
            (3, "garch"),
            (4, "heavy_tails"),
            (5, "persistent"),
            (6, "stambaugh"),
            (7, "redundant"),
            (8, "overlapping_horizon"),
        ]
    }
    for e in ev.ENVIRONMENTS.values():
        if e.kind == "stress":
            assert not e.gates_error_control
        m = e(np.random.default_rng(1), 30, 2, 9)
        assert len(m.candidates) == 9 and m.scores.shape == (30, 9)
        assert set(m.representable) <= set(m.mechanisms)
        if e.kind == "null":
            assert not m.false_null.any()


def test_generation_is_deterministic_and_order_is_randomised():
    e = ev.ENVIRONMENTS["A6_mixture"]
    a = e(np.random.default_rng(5), 100, 3, 12)
    b = e(np.random.default_rng(5), 100, 3, 12)
    np.testing.assert_array_equal(a.scores, b.scores)
    positions = {
        [c.name for c in e(np.random.default_rng(s), 20, 1, 12).candidates].index("mechanism0")
        for s in range(30)
    }
    assert len(positions) > 5


def test_overlapping_horizon_null_scores_are_autocorrelated_as_derived():
    """N8: corr(d_t, d_{t+j}) = phi^j (h - j) / h for j < h (single instrument, one column)."""
    m = ev.gen_overlapping_horizon(np.random.default_rng(4), 60000, 1, 1)
    d = m.scores[:, 0] - m.scores[:, 0].mean()

    def acf(j):
        return float(np.dot(d[:-j], d[j:]) / np.dot(d, d))

    assert acf(1) == pytest.approx(0.9 * 4 / 5, abs=0.03)
    assert acf(3) == pytest.approx(0.9**3 * 2 / 5, abs=0.03)
    assert abs(acf(5)) < 0.03 and abs(acf(8)) < 0.03
    assert m.candidates[0].theta == 0.0
