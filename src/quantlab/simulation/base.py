"""Shared machinery for synthetic markets.

Timing convention (used everywhere in QuantLab, see MATHEMATICAL_SPECIFICATION.md §1):

* ``returns[t, i]`` is the simple excess return of asset ``i`` realised over the
  interval ``(t-1, t]``; it becomes known at the close of period ``t``.
* ``signals[t, i, k]`` is observable at the close of period ``t``.
* A decision made with information up to and including period ``t`` can earn at the
  earliest ``returns[t+1]``. The valid predictive pairs are ``(signals[t], returns[t+1])``.

Random-number discipline: one ``SeedSequence(seed)`` is spawned into independent
child streams, one per random component. Each component is drawn in a single call
in time-major order, so the first ``T'`` rows of a length-``T`` market are identical
to a length-``T'`` market with the same seed (prefix stability). This is what makes
"the past does not depend on the future" mechanically testable.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from typing import Any

import numpy as np

# Indices into the spawned child streams. Never reorder: doing so changes every
# historical dataset for a given seed. Append new components at the end only.
STREAM_SIGNAL_INIT = 0
STREAM_SIGNAL_INNOVATION = 1
STREAM_RETURN_GAUSSIAN = 2
STREAM_RETURN_CHI2_MIXING = 3
N_STREAMS = 4


def spawn_generators(seed: int) -> list[np.random.Generator]:
    children = np.random.SeedSequence(seed).spawn(N_STREAMS)
    return [np.random.Generator(np.random.PCG64(c)) for c in children]


def array_sha256(arr: np.ndarray) -> str:
    """Content hash of an array: dtype, shape and C-ordered bytes."""
    a = np.ascontiguousarray(arr)
    h = hashlib.sha256()
    h.update(str(a.dtype.str).encode())
    h.update(str(a.shape).encode())
    h.update(a.tobytes())
    return h.hexdigest()


def constant_correlation_cholesky(n: int, c: float) -> np.ndarray:
    """Lower Cholesky factor of R = (1-c) I + c 11'. PD for 0 <= c < 1."""
    if not 0.0 <= c < 1.0:
        raise ValueError("c must satisfy 0 <= c < 1")
    r = np.full((n, n), c, dtype=np.float64)
    np.fill_diagonal(r, 1.0)
    return np.linalg.cholesky(r)


def draw_unit_variance_innovations(
    rng_gauss: np.random.Generator,
    rng_mix: np.random.Generator,
    n_periods: int,
    n_assets: int,
    cross_correlation: float,
    innovation: str,
    df: float | None,
) -> np.ndarray:
    """eps[t] i.i.d. over t, E=0, Var=1 per asset, Corr(eps_i, eps_j) = c.

    gaussian:  eps_t = L z_t,                  z_t ~ N(0, I)
    student_t: eps_t = sqrt((nu-2)/nu) * L z_t / sqrt(W_t / nu),  W_t ~ chi2(nu)
               i.e. a multivariate t with nu d.o.f. scaled to unit variance; each
               marginal is exactly a scaled Student-t(nu). W_t is common to all assets,
               so assets are tail-dependent even when c = 0 (documented limitation).
    """
    z = rng_gauss.standard_normal((n_periods, n_assets))
    if n_assets > 1 and cross_correlation > 0.0:
        z = z @ constant_correlation_cholesky(n_assets, cross_correlation).T
    if innovation == "gaussian":
        return z
    if innovation == "student_t":
        assert df is not None
        w = rng_mix.chisquare(df, size=n_periods)
        scale = np.sqrt((df - 2.0) / df) / np.sqrt(w / df)
        return z * scale[:, None]
    raise ValueError(f"unknown innovation kind: {innovation}")


def draw_ar1_signals(
    rng_init: np.random.Generator,
    rng_innov: np.random.Generator,
    n_periods: int,
    n_assets: int,
    n_signals: int,
    phi: float,
) -> tuple[np.ndarray, np.ndarray]:
    """Stationary Gaussian AR(1) signals with unit marginal variance.

    s_{-1} ~ N(0,1) (unobserved pre-sample value, drawn from the stationary law)
    s_t = phi s_{t-1} + sqrt(1-phi^2) u_t,  u_t ~ N(0,1) i.i.d.

    Returns (signals[0..T-1], s_{-1}). Signals are independent across assets and
    across signal indices.
    """
    s_prev = rng_init.standard_normal((n_assets, n_signals))
    u = rng_innov.standard_normal((n_periods, n_assets, n_signals))
    b = np.sqrt(1.0 - phi * phi)
    out = np.empty_like(u)
    s = s_prev
    for t in range(n_periods):
        s = phi * s + b * u[t]
        out[t] = s
    return out, s_prev


@dataclass(frozen=True)
class SyntheticMarket:
    """A generated market plus its exact, known data-generating properties."""

    generator: str
    generator_version: str
    seed: int
    returns: np.ndarray  # (T, N) float64
    signals: np.ndarray  # (T, N, K) float64
    ground_truth: dict[str, Any] = field(default_factory=dict)
    oracle_state: dict[str, np.ndarray] = field(default_factory=dict, repr=False)

    def __post_init__(self) -> None:
        for arr in (self.returns, self.signals):
            arr.setflags(write=False)  # generated evidence is immutable
        if self.returns.ndim != 2 or self.signals.ndim != 3:
            raise ValueError("returns must be (T,N) and signals (T,N,K)")
        if self.returns.shape != self.signals.shape[:2]:
            raise ValueError("returns and signals disagree on (T, N)")

    @property
    def n_periods(self) -> int:
        return int(self.returns.shape[0])

    def content_hashes(self) -> dict[str, str]:
        return {"returns": array_sha256(self.returns), "signals": array_sha256(self.signals)}

    def predictive_pairs(self, k: int) -> tuple[np.ndarray, np.ndarray]:
        """(signals[t, :, k], returns[t+1, :]) for t = 0..T-2: the only legal alignment."""
        return self.signals[:-1, :, k], self.returns[1:, :]
