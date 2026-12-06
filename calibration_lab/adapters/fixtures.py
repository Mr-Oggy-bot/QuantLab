"""Comparison fixtures for engine conformance.

HAND fixtures are small enough to verify with pencil and paper (studentize "none", so
t = theta_hat and t* = theta* - theta_hat; every expected value is derived in the comments).
GENERATED fixtures use lab environments and are checked against brute-force closed max-T
testing (``oracles.resampling.closed_maxt_adjusted``), a different code path from the
stepdown under test.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from ..environments import ENVIRONMENTS
from ..oracles import resampling as rs


@dataclass(frozen=True)
class Fixture:
    name: str
    oriented: np.ndarray
    indices: np.ndarray
    studentize: str
    alpha: float
    t: np.ndarray
    marginal_p: np.ndarray
    adjusted_p: np.ndarray
    rejected: np.ndarray
    abstained: np.ndarray


def _a(*x):
    return np.array(x, dtype=float)


HAND = (
    # d0 = (1, 2, 3, 2): theta 2. d1 = (0, 1, -1, 2): theta 0.5. B = 3 explicit draws:
    #   [0,0,1,1] -> (1.5, 0.5) -> t* = (-0.5, 0.0)
    #   [2,2,3,3] -> (2.5, 0.5) -> t* = ( 0.5, 0.0)
    #   [1,2,3,0] -> (2.0, 0.5) -> t* = ( 0.0, 0.0)
    # marginal: p0 = (1 + #{t*0 >= 2}) / 4 = 1/4, p1 = (1 + #{t*1 >= 0.5}) / 4 = 1/4.
    # stepdown: H0 first over {0,1}: maxima (0, 0.5, 0), #{>= 2} = 0 -> 1/4; then H1 over
    #   {1}: #{0 >= 0.5} = 0 -> 1/4, running max 1/4. Adjusted (1/4, 1/4): both rejected at
    #   alpha 0.3, none at 0.2.
    Fixture(
        "hand_two_hypotheses_alpha_0.3",
        np.column_stack([_a(1, 2, 3, 2), _a(0, 1, -1, 2)]),
        np.array([[0, 0, 1, 1], [2, 2, 3, 3], [1, 2, 3, 0]]),
        "none",
        0.3,
        _a(2.0, 0.5),
        _a(0.25, 0.25),
        _a(0.25, 0.25),
        np.array([True, True]),
        np.array([False, False]),
    ),
    Fixture(
        "hand_two_hypotheses_alpha_0.2",
        np.column_stack([_a(1, 2, 3, 2), _a(0, 1, -1, 2)]),
        np.array([[0, 0, 1, 1], [2, 2, 3, 3], [1, 2, 3, 0]]),
        "none",
        0.2,
        _a(2.0, 0.5),
        _a(0.25, 0.25),
        _a(0.25, 0.25),
        np.array([False, False]),
        np.array([False, False]),
    ),
    # Tie: d = (0, 4), theta 2. Draw [1,1] -> theta* 4 -> t* = 2 = t (a tie, counted
    # against rejection); draw [0,0] -> t* = -2. p = (1 + 1) / 3 = 2/3.
    Fixture(
        "hand_tie_counts_against_rejection",
        _a(0, 4)[:, None],
        np.array([[1, 1], [0, 0]]),
        "none",
        0.7,
        _a(2.0),
        _a(2 / 3),
        _a(2 / 3),
        np.array([True]),
        np.array([False]),
    ),
    # Degenerate: column 1 is constant -> abstains (NaN statistics, never rejected) and is
    # excluded from the max. Column 0 as in the first fixture: p = 1/4 with active set {0}.
    Fixture(
        "hand_constant_column_abstains",
        np.column_stack([_a(1, 2, 3, 2), _a(3, 3, 3, 3)]),
        np.array([[0, 0, 1, 1], [2, 2, 3, 3], [1, 2, 3, 0]]),
        "none",
        0.3,
        _a(2.0, np.nan),
        _a(0.25, np.nan),
        _a(0.25, np.nan),
        np.array([True, False]),
        np.array([False, True]),
    ),
)


def generated(env="A6_mixture", seed=0, n=300, k=8, draws=199, studentize="bootstrap_se"):
    """Environment-generated case; expected adjusted p-values from brute-force closed testing."""
    rng = np.random.default_rng(seed)
    market = ENVIRONMENTS[env](rng, n, 3, k)
    d = market.scores
    d = d * np.where(d.mean(axis=0) >= 0, 1.0, -1.0)  # a fixed orientation for the fixture
    idx = rs.stationary_bootstrap_indices(n, 4.0, draws, rng)
    stats = rs.bootstrap_statistics(d, idx, studentize=studentize)
    closed = rs.closed_maxt_adjusted(stats.t, stats.tstar)
    return d, idx, stats, closed
