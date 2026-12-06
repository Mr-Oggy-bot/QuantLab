"""Reference bootstrap max-statistic and Romano–Wolf stepdown calculations.

Setting. For k frozen hypotheses we observe a per-period score d_{t,j}, t = 1..n. Example:
the frozen-direction strategy return s_{j,t} r_{t+1}, averaged over instruments. The
hypotheses are one-sided: H0_j: theta_j = E[d_{t,j}] <= 0 against H1_j: theta_j > 0.

Statistic. t_j = theta_hat_j / se_j.

Bootstrap. Time indices are resampled **jointly**: one index vector per draw, applied to every
hypothesis and every instrument. The bootstrap statistic is **null-centred**,
t*_j = (theta*_j - theta_hat_j) / se*_j. Under H0, the joint law of the centred statistics
approximates the law of (theta_hat - theta) / se for any subset (Romano & Wolf 2005).

Studentisation modes:
* ``bootstrap_se`` (default): se_j is the bootstrap standard deviation of theta*_j and is used
  for both t and t*. This is a fixed-scale normalisation, consistent for block bootstraps of
  weakly dependent stationary series.
* ``iid``: se_j = sd(d_j) / sqrt(n), and each draw is re-studentised with its own sd. This is
  only valid when d_j is serially uncorrelated (i.i.d. or martingale-difference scores).
* ``none``: no scaling. Not scale-invariant; kept for mutation and education only.
* ``block_batch`` / ``block_overlap`` (EXPERIMENTAL, lab 0.4.0): require **circular-block
  indices with fixed block length l** dividing n (k_b = n / l blocks per draw). Each draw is
  re-studentised from its own k_b block means: se*^2 = var(block means*, ddof=1) / k_b, a
  per-draw estimator that reflects the block structure (cf. Gotze & Kunsch 1996: the
  studentised blockwise bootstrap needs an appropriate variance estimator; only the abstract
  was checked). The original-sample studentiser differs between the two modes:
  - ``block_batch``: non-overlapping batch means, se^2 = var(batch means, ddof=1) / k_b, so t
    and t* both have denominators with about k_b - 1 degrees of freedom;
  - ``block_overlap``: all n circular block means, se^2 = mean((C_s - theta)^2) / k_b, which is
    exactly Var*(theta*) under the circular block bootstrap.
  Neither is claimed valid beyond the empirical calibration recorded in the lab report.

Each column is normalised by its own scale, so all statistics are invariant to positive
rescaling of any column. That invariance is the purpose of studentisation and is tested.

p-value conventions (B draws), with ties counted against rejection (>=):
* marginal: (1 + #{t*_j >= t_j}) / (B + 1);
* single-step max-T: (1 + #{max_l t*_l >= t_j}) / (B + 1);
* Romano–Wolf stepdown adjusted (one pass, Romano & Wolf 2016): order t descending,
  p~_(s) = max(p~_(s-1), (1 + #{max_{l in A_s} t*_l >= t_(s)}) / (B + 1)), where
  A_s = {(s), ..., (k)};
* independent oracle: brute-force closed testing with max-T local tests,
  p_i = max_{S containing i} (1 + #{max_S t* >= max_S t}) / (B + 1). Equal to the stepdown by
  the subset-monotonicity argument recorded in the tests (k <= 12).

Degenerate hypotheses have zero or non-finite standard error, for example a constant score.
They **abstain**: their statistic is NaN, they are never rejected, and the caller must report
them. They are excluded from the max over the active family. This is conservative for the
others only to the extent that the abstaining hypothesis could never have been rejected.
"""

from __future__ import annotations

import itertools
import math
from dataclasses import dataclass

import numpy as np

STUDENTIZE = ("bootstrap_se", "iid", "none", "block_batch", "block_overlap")
BLOCK_STUDENTIZE = ("block_batch", "block_overlap")


# ------------------------------------------------------------------------------------------
# Index generators (each returns a (B, n) integer array; the same row serves every column)
# ------------------------------------------------------------------------------------------
def iid_indices(n: int, draws: int, rng: np.random.Generator) -> np.ndarray:
    return rng.integers(0, n, size=(draws, n))


def circular_block_indices(n: int, block: int, draws: int, rng: np.random.Generator) -> np.ndarray:
    if block < 1:
        raise ValueError("block length must be >= 1")
    nblocks = -(-n // block)
    starts = rng.integers(0, n, size=(draws, nblocks))
    idx = (starts[:, :, None] + np.arange(block)[None, None, :]) % n
    return idx.reshape(draws, nblocks * block)[:, :n]


def stationary_bootstrap_indices(
    n: int, mean_block: float, draws: int, rng: np.random.Generator
) -> np.ndarray:
    """Politis & Romano (1994): geometric block lengths with mean ``mean_block``, wrapping."""
    if mean_block < 1:
        raise ValueError("mean block length must be >= 1")
    new = rng.random((draws, n)) < 1.0 / mean_block
    new[:, 0] = True
    starts = rng.integers(0, n, size=(draws, n))
    t = np.broadcast_to(np.arange(n), (draws, n))
    block_start = np.maximum.accumulate(np.where(new, t, 0), axis=1)
    first = np.take_along_axis(starts, block_start, axis=1)
    return (first + (t - block_start)) % n


def index_counts(indices: np.ndarray, n: int) -> np.ndarray:
    """(B, n) matrix: how many times each original period appears in each draw."""
    draws = indices.shape[0]
    flat = (indices + n * np.arange(draws)[:, None]).ravel()
    return np.bincount(flat, minlength=draws * n).reshape(draws, n).astype(float)


# ------------------------------------------------------------------------------------------
# Bootstrap statistics
# ------------------------------------------------------------------------------------------
@dataclass(frozen=True)
class BootstrapStatistics:
    theta: np.ndarray  # (k,)
    se: np.ndarray  # (k,)
    t: np.ndarray  # (k,) NaN where degenerate
    tstar: np.ndarray  # (B, k) NaN columns where degenerate
    degenerate: np.ndarray  # (k,) bool

    @property
    def draws(self) -> int:
        return self.tstar.shape[0]


def _block_ses(d, indices, block):
    """(se, se_star_batch_or_overlap) helpers for the block studentisers; see module doc."""
    n, k = d.shape
    kb = n // block
    draws = indices.shape[0]
    se_star = np.empty((draws, k))
    batch = np.empty(k)
    overlap = np.empty(k)
    starts = np.arange(n)[:, None] + np.arange(block)[None, :]
    for j in range(k):
        col = d[:, j]
        means_star = col[indices].reshape(draws, kb, block).mean(axis=2)
        se_star[:, j] = means_star.std(axis=1, ddof=1) / math.sqrt(kb)
        batch[j] = col.reshape(kb, block).mean(axis=1).std(ddof=1) / math.sqrt(kb)
        circ = col[starts % n].mean(axis=1)
        overlap[j] = math.sqrt(np.mean((circ - col.mean()) ** 2) / kb)
    return batch, overlap, se_star


def bootstrap_statistics(
    d,
    indices: np.ndarray,
    *,
    centre: bool = True,
    studentize: str = "bootstrap_se",
    block: int | None = None,
) -> BootstrapStatistics:
    d = np.asarray(d, float)
    if d.ndim == 1:
        d = d[:, None]
    if d.ndim != 2 or not np.all(np.isfinite(d)):
        raise ValueError("scores must be a finite (n, k) array")
    if studentize not in STUDENTIZE:
        raise ValueError(f"studentize must be one of {STUDENTIZE}")
    n, k = d.shape
    if indices.ndim != 2 or indices.shape[1] != n:
        raise ValueError("indices must be (B, n)")
    if studentize in BLOCK_STUDENTIZE:
        if block is None or block < 1 or n % block or n // block < 2:
            raise ValueError("block studentisation needs a block length l dividing n, n/l >= 2")
        # The per-draw estimator assumes circular-block draws made of whole blocks of length l.
        steps = np.diff(indices.reshape(indices.shape[0], n // block, block), axis=2) % n
        if block > 1 and not np.all(steps == 1):
            raise ValueError("block studentisation requires circular-block indices of length l")
    w = index_counts(indices, n)
    theta = d.mean(axis=0)
    theta_star = w @ d / n
    constant = np.ptp(d, axis=0) == 0
    if studentize == "bootstrap_se":
        se = theta_star.std(axis=0, ddof=1)
        se_star = np.broadcast_to(se, theta_star.shape)
    elif studentize == "iid":
        se = d.std(axis=0, ddof=1) / math.sqrt(n)
        second = w @ (d * d) / n
        var_star = np.maximum(second - theta_star**2, 0.0) * n / (n - 1)
        se_star = np.sqrt(var_star / n)
    elif studentize in BLOCK_STUDENTIZE:
        batch, overlap, se_star = _block_ses(d, indices, block)
        se = batch if studentize == "block_batch" else overlap
    else:
        se = np.ones(k)
        se_star = np.ones_like(theta_star)
    with np.errstate(divide="ignore", invalid="ignore"):
        degenerate = constant | ~np.isfinite(se) | (se <= 0)
        t = np.where(degenerate, np.nan, theta / np.where(degenerate, 1.0, se))
        num = theta_star - theta if centre else theta_star
        tstar = num / se_star
        tstar = np.where(np.isfinite(tstar), tstar, np.nan)
    tstar[:, degenerate] = np.nan
    return BootstrapStatistics(theta, np.asarray(se, float), t, tstar, degenerate)


# ------------------------------------------------------------------------------------------
# p-values (NaN for degenerate hypotheses)
# ------------------------------------------------------------------------------------------
def _active(t: np.ndarray) -> np.ndarray:
    return np.flatnonzero(np.isfinite(t))


def _max_over(tstar: np.ndarray, cols) -> np.ndarray:
    sub = tstar[:, cols]
    # A draw with a non-finite value in an active column counts as +inf (against rejection).
    return np.where(np.isfinite(sub), sub, np.inf).max(axis=1)


def marginal_pvalues(t, tstar) -> np.ndarray:
    t, tstar = np.asarray(t, float), np.asarray(tstar, float)
    b = tstar.shape[0]
    out = np.full(t.shape, np.nan)
    for j in _active(t):
        col = np.where(np.isfinite(tstar[:, j]), tstar[:, j], np.inf)
        out[j] = (1 + np.sum(col >= t[j])) / (b + 1)
    return out


def maxt_single_step_pvalues(t, tstar) -> np.ndarray:
    t, tstar = np.asarray(t, float), np.asarray(tstar, float)
    b = tstar.shape[0]
    act = _active(t)
    out = np.full(t.shape, np.nan)
    if act.size:
        mx = _max_over(tstar, act)
        for j in act:
            out[j] = (1 + np.sum(mx >= t[j])) / (b + 1)
    return out


def romano_wolf_adjusted(t, tstar) -> np.ndarray:
    """One-pass stepdown adjusted p-values (deliberately simple loop; small k)."""
    t, tstar = np.asarray(t, float), np.asarray(tstar, float)
    b = tstar.shape[0]
    act = _active(t)
    order = act[np.argsort(-t[act], kind="stable")]
    out = np.full(t.shape, np.nan)
    running = 0.0
    for s, j in enumerate(order):
        mx = _max_over(tstar, order[s:])
        running = max(running, (1 + np.sum(mx >= t[j])) / (b + 1))
        out[j] = running
    return out


def romano_wolf_reject(t, tstar, alpha: float) -> np.ndarray:
    """Stepdown decisions run literally: reject, shrink the active set, repeat."""
    t, tstar = np.asarray(t, float), np.asarray(tstar, float)
    b = tstar.shape[0]
    active = list(_active(t))
    reject = np.zeros(t.shape, bool)
    while active:
        mx = _max_over(tstar, active)
        new = [j for j in active if (1 + np.sum(mx >= t[j])) <= alpha * (b + 1)]
        if not new:
            break
        reject[new] = True
        active = [j for j in active if j not in new]
    return reject


def closed_maxt_adjusted(t, tstar) -> np.ndarray:
    t, tstar = np.asarray(t, float), np.asarray(tstar, float)
    b = tstar.shape[0]
    act = list(_active(t))
    if len(act) > 12:
        raise ValueError("brute-force closed testing is limited to k <= 12")
    out = np.full(t.shape, np.nan)
    out[act] = 0.0
    for size in range(1, len(act) + 1):
        for subset in itertools.combinations(act, size):
            local = (1 + np.sum(_max_over(tstar, list(subset)) >= t[list(subset)].max())) / (b + 1)
            for i in subset:
                out[i] = max(out[i], local)
    return out


def upper_quantile(x: np.ndarray, level: float) -> float:
    """The ceil(level (B+1))-th smallest draw (+inf if beyond B): matches the p-value rule."""
    x = np.sort(np.where(np.isfinite(x), x, np.inf))
    r = math.ceil(level * (x.size + 1))
    return float(x[r - 1]) if r <= x.size else math.inf


def simultaneous_lower_bounds(stats: BootstrapStatistics, alpha: float) -> np.ndarray:
    """One-sided simultaneous (1 - alpha) lower confidence bounds theta_j >= L_j (max-T)."""
    act = _active(stats.t)
    out = np.full(stats.t.shape, np.nan)
    if act.size:
        c = upper_quantile(_max_over(stats.tstar, act), 1 - alpha)
        out[act] = stats.theta[act] - c * stats.se[act]
    return out


def marginal_lower_bounds(stats: BootstrapStatistics, alpha: float) -> np.ndarray:
    out = np.full(stats.t.shape, np.nan)
    for j in _active(stats.t):
        out[j] = stats.theta[j] - upper_quantile(stats.tstar[:, j], 1 - alpha) * stats.se[j]
    return out


# ------------------------------------------------------------------------------------------
# Classical (non-bootstrap) per-hypothesis statistics used by arms A–C
# ------------------------------------------------------------------------------------------
def newey_west_lags(n: int) -> int:
    """Newey & West (1994) rule of thumb floor(4 (n / 100)^(2/9))."""
    return math.floor(4 * (n / 100) ** (2 / 9))


def newey_west_se(x, lags: int | None = None) -> float:
    x = np.asarray(x, float)
    n = x.size
    lags = newey_west_lags(n) if lags is None else lags
    e = x - x.mean()
    s = float(e @ e) / n
    for j in range(1, min(lags, n - 1) + 1):
        s += 2 * (1 - j / (lags + 1)) * float(e[:-j] @ e[j:]) / n
    return math.sqrt(max(s, 0.0) / n)


def iid_se(x) -> float:
    x = np.asarray(x, float)
    return float(np.std(x, ddof=1)) / math.sqrt(x.size)
