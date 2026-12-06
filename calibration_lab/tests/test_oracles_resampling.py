"""Bootstrap max-statistic and Romano–Wolf oracles, each checked for its mathematical reason."""

import math

import numpy as np
import pytest
from calibration_lab.oracles import resampling as rs


def _stats(d, draws=199, seed=0, block=1.0, **kw):
    rng = np.random.default_rng(seed)
    n = np.asarray(d).shape[0]
    idx = rs.stationary_bootstrap_indices(n, block, draws, rng)
    return rs.bootstrap_statistics(d, idx, **kw)


# ------------------------------------------------------------------------------------------
# Index generators
# ------------------------------------------------------------------------------------------
@pytest.mark.parametrize("gen", ["iid", "circular", "stationary"])
def test_index_generators_are_valid_and_marginally_uniform(gen):
    rng = np.random.default_rng(1)
    n, draws = 300, 3000
    idx = {
        "iid": lambda: rs.iid_indices(n, draws, rng),
        "circular": lambda: rs.circular_block_indices(n, 7, draws, rng),
        "stationary": lambda: rs.stationary_bootstrap_indices(n, 7.0, draws, rng),
    }[gen]()
    assert idx.shape == (draws, n) and idx.min() >= 0 and idx.max() < n
    w = rs.index_counts(idx, n)
    np.testing.assert_array_equal(w.sum(axis=1), n)
    # Each period appears once per draw in expectation. The MC sd of the mean count is
    # <= sqrt(block * 2 / draws) for block resampling, so 0.15 is a > 5-sigma band.
    assert np.abs(w.mean(axis=0) - 1).max() < 0.15


def test_stationary_bootstrap_block_length_is_geometric_with_requested_mean():
    """P(idx[t] continues idx[t-1]) = 1 - 1/L (+ chance 1/(nL) that a new start continues)."""
    rng = np.random.default_rng(2)
    n, draws, mean_block = 500, 2000, 5.0
    idx = rs.stationary_bootstrap_indices(n, mean_block, draws, rng)
    cont = np.mean((idx[:, 1:] - idx[:, :-1]) % n == 1)
    expected = (1 - 1 / mean_block) + (1 / mean_block) / n
    se = math.sqrt(expected * (1 - expected) / (draws * (n - 1)))
    assert abs(cont - expected) < 6 * se + 1e-3  # +1e-3 for within-row dependence


def test_stationary_bootstrap_with_unit_block_is_iid():
    rng = np.random.default_rng(3)
    idx = rs.stationary_bootstrap_indices(1000, 1.0, 200, rng)
    cont = np.mean((idx[:, 1:] - idx[:, :-1]) % 1000 == 1)
    assert cont < 0.005  # only by chance (1/n)


# ------------------------------------------------------------------------------------------
# Centring and studentisation
# ------------------------------------------------------------------------------------------
def test_null_centring_removes_the_sample_effect():
    """Centred draws estimate the law of (theta_hat - theta)/se: mean ~ 0 even when theta = 5."""
    rng = np.random.default_rng(4)
    d = 5 + rng.normal(size=(400, 2))
    centred = _stats(d, draws=999)
    raw = _stats(d, draws=999, centre=False)
    assert np.abs(np.nanmean(centred.tstar, axis=0)).max() < 0.15
    assert np.all(np.nanmean(raw.tstar, axis=0) > 50)  # uncentred draws reproduce the alternative
    # Consequence: with centring a true effect is rejected, without it it never is.
    assert np.all(rs.marginal_pvalues(centred.t, centred.tstar) < 0.01)
    assert np.all(rs.marginal_pvalues(raw.t, raw.tstar) > 0.3)


@pytest.mark.parametrize("mode", ["bootstrap_se", "iid"])
def test_studentisation_makes_statistics_scale_invariant(mode):
    rng = np.random.default_rng(5)
    d = rng.normal(size=(300, 3)) + np.array([0.1, 0.0, 0.2])
    a = _stats(d, studentize=mode)
    b = _stats(d * [1.0, 1000.0, 0.001], studentize=mode)
    np.testing.assert_allclose(a.t, b.t, rtol=1e-9)
    np.testing.assert_allclose(a.tstar, b.tstar, rtol=1e-7, atol=1e-9)
    np.testing.assert_allclose(
        rs.romano_wolf_adjusted(a.t, a.tstar), rs.romano_wolf_adjusted(b.t, b.tstar)
    )


def test_without_studentisation_a_high_variance_column_dominates():
    """Why studentise: unscaled, the max is driven by the high-variance column."""
    rng = np.random.default_rng(6)
    d = rng.normal(size=(300, 2)) * [1.0, 50.0]
    d[:, 0] += 0.4  # strong effect on the low-variance column
    s = _stats(d, studentize="bootstrap_se")
    u = _stats(d, studentize="none")
    assert rs.romano_wolf_adjusted(s.t, s.tstar)[0] < 0.01
    assert rs.romano_wolf_adjusted(u.t, u.tstar)[0] > 0.2


# ------------------------------------------------------------------------------------------
# Joint resampling, stepdown and closed testing
# ------------------------------------------------------------------------------------------
def test_joint_resampling_learns_perfect_dependence():
    """k identical columns: the max-T law is the marginal law, so no multiplicity penalty."""
    rng = np.random.default_rng(7)
    x = rng.normal(size=300) + 0.12
    s = _stats(np.column_stack([x, x, x, x]), draws=499)
    marg = rs.marginal_pvalues(s.t, s.tstar)
    np.testing.assert_allclose(rs.maxt_single_step_pvalues(s.t, s.tstar), marg)
    np.testing.assert_allclose(rs.romano_wolf_adjusted(s.t, s.tstar), marg)


def test_hand_calculated_stepdown():
    """t = [3, 2, 0.25]; draws (rows) of centred statistics; B = 4.

    Row maxima over all: 2.5, 3.5, 1.5, 0.0     -> p(H0) = (1 + #{>=3})/5 = 2/5
    Active {1,2} maxima: 2.5, 0.3, 1.5, 0.0     -> p(H1) = max(.4, (1 + 1)/5) = .4
    Active {2}: 0.2, 0.3, 1.5, 0.0              -> p(H2) = max(.4, (1 + 2)/5) = .6
    Single step uses all-max for every j        -> [.4, .6, .8]
    """
    t = np.array([3.0, 2.0, 0.25])
    tstar = np.array([[0.5, 2.5, 0.2], [3.5, 0.1, 0.3], [1.0, 1.0, 1.5], [0.0, 0.0, 0.0]])
    np.testing.assert_allclose(rs.romano_wolf_adjusted(t, tstar), [0.4, 0.4, 0.6])
    np.testing.assert_allclose(rs.maxt_single_step_pvalues(t, tstar), [0.4, 0.6, 0.8])
    np.testing.assert_allclose(rs.marginal_pvalues(t, tstar), [0.4, 0.4, 0.6])
    np.testing.assert_allclose(rs.closed_maxt_adjusted(t, tstar), [0.4, 0.4, 0.6])


def test_ties_between_statistic_and_draws_count_against_rejection():
    t = np.array([1.0])
    tstar = np.array([[1.0], [0.0], [2.0], [0.5]])
    assert rs.marginal_pvalues(t, tstar)[0] == pytest.approx(3 / 5)
    assert rs.romano_wolf_adjusted(t, tstar)[0] == pytest.approx(3 / 5)


def test_stepdown_equals_closed_testing_and_decisions():
    """Subset monotonicity: for i = (s), max over S containing i of p_S is attained at A_r.

    Here r is the rank of the top element of S, and A_r contains S. So the one-pass stepdown
    equals closed max-T testing exactly, and decisions at alpha are {adjusted <= alpha}.
    """
    rng = np.random.default_rng(8)
    for _ in range(60):
        k = int(rng.integers(1, 7))
        rho = rng.uniform(-0.2, 0.9)
        cov = np.full((k, k), rho) + (1 - rho) * np.eye(k)
        d = rng.multivariate_normal(rng.normal(0, 0.1, k), cov, size=120)
        s = _stats(d, draws=99, seed=int(rng.integers(1e9)))
        adj = rs.romano_wolf_adjusted(s.t, s.tstar)
        np.testing.assert_allclose(adj, rs.closed_maxt_adjusted(s.t, s.tstar))
        marg = rs.marginal_pvalues(s.t, s.tstar)
        single = rs.maxt_single_step_pvalues(s.t, s.tstar)
        assert np.all(adj >= marg - 1e-15) and np.all(adj <= single + 1e-15)
        order = np.argsort(-s.t, kind="stable")
        assert np.all(np.diff(adj[order]) >= 0)  # monotone in the stepdown order
        for alpha in (0.05, 0.1, 0.25):
            np.testing.assert_array_equal(
                rs.romano_wolf_reject(s.t, s.tstar, alpha), adj <= alpha + 1e-12
            )


def test_simultaneous_lower_bound_is_dual_to_single_step_maxt():
    rng = np.random.default_rng(9)
    for _ in range(40):
        d = rng.normal(size=(150, 4)) + rng.normal(0, 0.15, 4)
        s = _stats(d, draws=199, seed=int(rng.integers(1e9)))
        lb = rs.simultaneous_lower_bounds(s, 0.05)
        single = rs.maxt_single_step_pvalues(s.t, s.tstar)
        np.testing.assert_array_equal(lb > 0, single <= 0.05)


# ------------------------------------------------------------------------------------------
# Degenerate statistics
# ------------------------------------------------------------------------------------------
def test_constant_score_abstains_and_is_excluded_from_the_max():
    rng = np.random.default_rng(10)
    x = rng.normal(size=(200, 2)) + np.array([0.15, 0.0])
    d = np.column_stack([x, np.full(200, 3.0)])  # constant positive score: se = 0
    s = _stats(d, draws=299)
    assert s.degenerate.tolist() == [False, False, True]
    for f in (rs.marginal_pvalues, rs.maxt_single_step_pvalues, rs.romano_wolf_adjusted):
        assert np.isnan(f(s.t, s.tstar)[2])
    assert not rs.romano_wolf_reject(s.t, s.tstar, 0.99)[2]
    alone = _stats(x, draws=299)
    np.testing.assert_allclose(
        rs.romano_wolf_adjusted(s.t, s.tstar)[:2], rs.romano_wolf_adjusted(alone.t, alone.tstar)
    )


def test_non_finite_scores_are_refused():
    with pytest.raises(ValueError):
        _stats(np.array([[1.0], [np.nan], [2.0]]))


# ------------------------------------------------------------------------------------------
# Classical statistics
# ------------------------------------------------------------------------------------------
def test_newey_west_hand_case_and_lag_rule():
    """x = 1..4, lag 1: gamma0 = 1.25, gamma1 = 0.3125, weight 1/2; S = 1.5625; se = .625."""
    assert rs.newey_west_se([1, 2, 3, 4], lags=1) == pytest.approx(0.625)
    assert rs.newey_west_lags(100) == 4 and rs.newey_west_lags(500) == 5
    assert rs.newey_west_se([1, 2, 3, 4], lags=0) == pytest.approx(math.sqrt(1.25 / 4))


# ------------------------------------------------------------------------------------------
# Small Monte Carlo calibration (fixed seeds, Wilson-based tolerances)
# ------------------------------------------------------------------------------------------
@pytest.mark.statistical
def test_stepdown_size_and_power_under_iid_gaussian():
    """k = 5 independent nulls, n = 200, B = 199, R = 300 replications.

    For FWER = 0.05, the 99.9% binomial range of rejections is about [5, 29] of 300. Power:
    one hypothesis at theta = 0.35 sd (ncp ~ 4.9) is rejected in > 85% of replications.
    """
    rng = np.random.default_rng(11)
    fw, pw = 0, 0
    for _ in range(300):
        d = rng.normal(size=(200, 5))
        s = _stats(d, draws=199, seed=int(rng.integers(1e9)))
        fw += rs.romano_wolf_reject(s.t, s.tstar, 0.05).any()
        d[:, 0] += 0.35
        s = _stats(d, draws=199, seed=int(rng.integers(1e9)))
        pw += rs.romano_wolf_reject(s.t, s.tstar, 0.05)[0]
    assert 5 <= fw <= 29, fw
    assert pw >= 255, pw


# ------------------------------------------------------------------------------------------
# Experimental block studentisers (lab 0.4.0)
# ------------------------------------------------------------------------------------------
def test_block_batch_with_unit_blocks_equals_iid_studentisation():
    rng = np.random.default_rng(21)
    d = rng.normal(size=(60, 3))
    idx = rs.circular_block_indices(60, 1, 199, rng)
    a = rs.bootstrap_statistics(d, idx, studentize="block_batch", block=1)
    b = rs.bootstrap_statistics(d, idx, studentize="iid")
    np.testing.assert_allclose(a.t, b.t, rtol=1e-12)
    np.testing.assert_allclose(a.tstar, b.tstar, rtol=1e-10)


def test_block_studentisers_hand_case():
    """n = 6, l = 2: batch means (1.5, 3.5, 5.5); circular block means s = 0..5."""
    x = np.array([1.0, 2.0, 3.0, 4.0, 5.0, 6.0])
    idx = np.array([[2, 3, 2, 3, 0, 1], [5, 0, 1, 2, 3, 4]])  # whole circular blocks
    bb = rs.bootstrap_statistics(x, idx, studentize="block_batch", block=2)
    assert bb.se[0] == pytest.approx(np.std([1.5, 3.5, 5.5], ddof=1) / np.sqrt(3))
    circ = np.array([1.5, 2.5, 3.5, 4.5, 5.5, 3.5])  # (6 + 1) / 2 wraps
    bo = rs.bootstrap_statistics(x, idx, studentize="block_overlap", block=2)
    assert bo.se[0] == pytest.approx(np.sqrt(np.mean((circ - 3.5) ** 2) / 3))
    # draw 0 blocks (3,4)(3,4)(1,2): means (3.5, 3.5, 1.5); draw 1 blocks (6,1)(2,3)(4,5):
    # means (3.5, 2.5, 4.5), so theta* = 3.5 and t* = 0. se* comes from the own block means.
    for b, means in enumerate([(3.5, 3.5, 1.5), (3.5, 2.5, 4.5)]):
        se_star = np.std(means, ddof=1) / np.sqrt(3)
        theta_star = np.mean(means)
        assert bb.tstar[b, 0] == pytest.approx((theta_star - 3.5) / se_star)


def test_block_studentisers_refuse_unsupported_inputs():
    rng = np.random.default_rng(2)
    d = rng.normal(size=(60, 2))
    sb = rs.stationary_bootstrap_indices(60, 5.0, 50, rng)
    cb = rs.circular_block_indices(60, 5, 50, rng)
    with pytest.raises(ValueError):
        rs.bootstrap_statistics(d, sb, studentize="block_batch", block=5)  # not whole blocks
    with pytest.raises(ValueError):
        rs.bootstrap_statistics(d, cb, studentize="block_batch", block=7)  # 7 does not divide 60
    with pytest.raises(ValueError):
        rs.bootstrap_statistics(d, cb, studentize="block_overlap")  # no block length
    stats = rs.bootstrap_statistics(d * 9.0, cb, studentize="block_overlap", block=5)
    ref = rs.bootstrap_statistics(d, cb, studentize="block_overlap", block=5)
    np.testing.assert_allclose(stats.t, ref.t)  # scale-invariant
