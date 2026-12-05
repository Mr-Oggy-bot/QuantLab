"""Leakage / timing tests for the synthetic generators.

The planted signal must predict r_{t+1} and NOT be built from contemporaneous or
future returns. Two complementary checks:

1. Perturbation (causal) test: changing return innovations at time > t must not
   change any signal value at time <= t. Signals and return innovations come from
   independent streams, so signals must be invariant to ANY change in the return
   innovation stream (we replace the stream by changing only the return-side law).
2. Statistical timing test: the population cross-correlogram between the planted
   signal and returns is Corr(s_t, r_{t+h}) = rho * phi^{|h-1|} for every integer h.
   It peaks at h = +1 and is symmetric around it. Any dependence at h <= 0 comes only
   from signal persistence (s_{t-1} -> r_t), never from returns feeding into signals. A
   generator that built s_t from r_t or r_{t+1} would break this geometric pattern.
   Sample values are checked at 5 conservative SE.
"""

import numpy as np
import pytest

from quantlab.simulation import generate_planted_signal_market
from tests.conftest import planted_cfg


def test_signals_do_not_depend_on_return_innovation_law():
    """Changing the return-side innovation law (gaussian -> t) alters returns but not signals."""
    a = generate_planted_signal_market(planted_cfg(), 11)
    b = generate_planted_signal_market(planted_cfg(innovation="student_t", student_t_df=5.0), 11)
    assert not np.array_equal(a.returns, b.returns)
    assert np.array_equal(a.signals, b.signals)


def test_signals_do_not_depend_on_signal_strength():
    a = generate_planted_signal_market(planted_cfg(signal_ic=0.1), 11)
    b = generate_planted_signal_market(planted_cfg(signal_ic=0.5), 11)
    assert np.array_equal(a.signals, b.signals)


def _xcorr(s, r, lead):
    """Pooled Corr(s_t, r_{t+lead}) over assets; s, r shaped (T, N)."""
    if lead > 0:
        x, y = s[:-lead], r[lead:]
    elif lead < 0:
        x, y = s[-lead:], r[:lead]
    else:
        x, y = s, r
    x = (x - x.mean(0)) / x.std(0)
    y = (y - y.mean(0)) / y.std(0)
    return float((x * y).mean())


@pytest.mark.statistical
def test_cross_correlogram_matches_causal_structure():
    rho, phi = 0.2, 0.6
    cfg = planted_cfg(
        n_periods=20_000, n_assets=10, n_signals=1, signal_ic=rho, signal_persistence=phi
    )
    m = generate_planted_signal_market(cfg, 2026)
    s, r = m.signals[:, :, 0], m.returns
    n_eff = cfg.n_periods * cfg.n_assets
    # Conservative SE: persistence inflates variance of the sample cross-correlation by at
    # most (1+phi^2)/(1-phi^2) (Bartlett) -> ~2.1 here; we use 3x the iid SE as the unit.
    se = 3.0 / np.sqrt(n_eff)
    expected = {
        1: rho,  # tradeable predictive relation (ground truth)
        2: rho * phi,  # s_t -> s_{t+1} -> r_{t+2}
        0: rho * phi,  # contemporaneous: via s_{t-1} (NOT tradeable)
        -1: rho * phi**2,  # s_{t+1} correlates with s_{t-1}, which drove r_t
        -5: rho * phi**6,
    }
    for lead, val in expected.items():
        got = _xcorr(s, r, lead)
        assert abs(got - val) < 5 * se, (lead, got, val)
