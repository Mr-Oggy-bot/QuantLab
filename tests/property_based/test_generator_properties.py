"""Property-based structural tests over randomly drawn valid configurations."""

import numpy as np
from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st

from quantlab.simulation import generate, generate_null_market, generate_planted_signal_market
from tests.conftest import null_cfg, planted_cfg

SETTINGS = settings(max_examples=40, deadline=None, suppress_health_check=[HealthCheck.too_slow])

common = dict(
    n_periods=st.integers(10, 120),
    n_assets=st.integers(1, 6),
    n_signals=st.integers(1, 4),
    mean_return=st.floats(-0.01, 0.01),
    volatility=st.floats(1e-4, 0.2),
    cross_correlation=st.floats(0.0, 0.95),
    signal_persistence=st.floats(0.0, 0.99),
    innovation=st.sampled_from(["gaussian", "student_t"]),
)
seeds = st.integers(0, 2**63 - 1)


def _fix_df(kw):
    kw = dict(kw)
    if kw["innovation"] == "student_t":
        kw["student_t_df"] = 4.5 + kw["n_assets"]  # any valid df > 4
    return kw


@SETTINGS
@given(kw=st.fixed_dictionaries(common), rho=st.floats(-0.9, 0.9), seed=seeds)
def test_shapes_finiteness_and_timing_alignment(kw, rho, seed):
    kw = _fix_df(kw)
    for cfg in (null_cfg(**kw), planted_cfg(**kw, signal_ic=rho)):
        m = generate(cfg, seed)
        assert m.returns.shape == (cfg.n_periods, cfg.n_assets)
        assert m.signals.shape == (cfg.n_periods, cfg.n_assets, cfg.n_signals)
        assert m.returns.dtype == np.float64 and m.signals.dtype == np.float64
        assert np.isfinite(m.returns).all() and np.isfinite(m.signals).all()
        s, r = m.predictive_pairs(0)
        assert s.shape == r.shape == (cfg.n_periods - 1, cfg.n_assets)
        assert np.array_equal(r, m.returns[1:]) and np.array_equal(s, m.signals[:-1, :, 0])


@SETTINGS
@given(
    kw=st.fixed_dictionaries(common), rho=st.floats(-0.9, 0.9), seed=seeds, extra=st.integers(1, 80)
)
def test_prefix_stability_past_independent_of_horizon(kw, rho, seed, extra):
    """Simulating further into the future must not change any past value.

    This is the mechanical no-look-ahead property of the generators: the data at
    t <= T' depends only on random draws indexed <= T'.
    """
    kw = _fix_df(kw)
    short = planted_cfg(**kw, signal_ic=rho)
    long = planted_cfg(**{**kw, "n_periods": kw["n_periods"] + extra}, signal_ic=rho)
    a, b = generate_planted_signal_market(short, seed), generate_planted_signal_market(long, seed)
    t = short.n_periods
    assert np.array_equal(a.returns, b.returns[:t])
    assert np.array_equal(a.signals, b.signals[:t])


@SETTINGS
@given(kw=st.fixed_dictionaries(common), seed=seeds)
def test_planted_with_zero_ic_is_exactly_the_null(kw, seed):
    kw = _fix_df(kw)
    n = generate_null_market(null_cfg(**kw), seed)
    p = generate_planted_signal_market(planted_cfg(**kw, signal_ic=0.0), seed)
    assert np.array_equal(n.returns, p.returns)
    assert np.array_equal(n.signals, p.signals)


@SETTINGS
@given(kw=st.fixed_dictionaries(common), rho=st.floats(-0.9, 0.9), seed=seeds)
def test_signals_identical_between_null_and_planted(kw, rho, seed):
    """Planting changes returns only; the observable signal set is the same draw."""
    kw = _fix_df(kw)
    n = generate_null_market(null_cfg(**kw), seed)
    p = generate_planted_signal_market(planted_cfg(**kw, signal_ic=rho), seed)
    assert np.array_equal(n.signals, p.signals)


@SETTINGS
@given(
    kw=st.fixed_dictionaries(common),
    seed=seeds,
    mu=st.floats(-0.05, 0.05),
    scale=st.floats(0.1, 10.0),
)
def test_location_scale_equivariance(kw, seed, mu, scale):
    """Null returns are an exact affine map of the unit innovations: r = mu + sigma*eps."""
    kw = _fix_df(kw)
    base = generate_null_market(null_cfg(**{**kw, "mean_return": 0.0, "volatility": 0.01}), seed)
    vol = min(0.01 * scale, 1.0)
    moved = generate_null_market(null_cfg(**{**kw, "mean_return": mu, "volatility": vol}), seed)
    np.testing.assert_allclose(
        moved.returns, mu + (vol / 0.01) * base.returns, rtol=1e-9, atol=1e-12
    )
