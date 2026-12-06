"""Reference multiple-testing adjustments for m p-values.

Two independent derivations of every procedure:

1. **Closed form** (``*_adjusted``): the textbook adjusted p-value formulas over the sorted
   p-values p_(1) <= ... <= p_(m).
   * Bonferroni: min(1, m p_i).
   * Holm (1979): p~_(i) = max_{j<=i} min(1, (m - j + 1) p_(j)).
   * Benjamini & Hochberg (1995): p~_(i) = min_{j>=i} min(1, m p_(j) / j).
   * Benjamini & Yekutieli (2001): BH times c(m) = sum_{k=1}^m 1/k, capped at 1.
2. **Decision oracle** (``*_reject``): the step procedure run literally at a level alpha.
   ``adjusted_from_decisions`` turns it into an adjusted p-value: the smallest alpha in a
   finite candidate grid at which the hypothesis is rejected. For Holm and Bonferroni there
   is a third oracle, brute-force closed testing (``closed_bonferroni_adjusted``, m <= 14).

Conventions (H0/H1 for each hypothesis are the caller's; these functions only combine valid
marginal p-values):
* FWER control: Bonferroni and Holm under arbitrary dependence.
* FDR control: BH under independence or PRDS; BY under arbitrary dependence.
* Ties: adjusted values depend on p-values only. Equal p-values get equal adjusted values,
  whatever the input order.
* Degenerate input: NaN, infinite or out-of-range p-values raise ``ValueError``. Hypotheses
  must never be silently dropped. An abstaining hypothesis is removed by the caller, who
  reports it as an abstention. An empty family returns an empty array.
"""

from __future__ import annotations

import itertools
from fractions import Fraction

import numpy as np


def _validate(p) -> np.ndarray:
    p = np.asarray(p, dtype=float)
    if p.ndim != 1:
        raise ValueError("p-values must be a 1-D array")
    if not np.all(np.isfinite(p)):
        raise ValueError(
            "p-values must be finite; abstentions are removed and reported by the caller"
        )
    if np.any((p < 0) | (p > 1)):
        raise ValueError("p-values must lie in [0, 1]")
    return p


def bonferroni_adjusted(p) -> np.ndarray:
    p = _validate(p)
    return np.minimum(1.0, p * p.size)


def holm_adjusted(p) -> np.ndarray:
    p = _validate(p)
    m = p.size
    order = np.argsort(p, kind="stable")
    out = np.empty(m)
    running = 0.0
    for rank, idx in enumerate(order):  # rank = j - 1
        running = max(running, min(1.0, (m - rank) * p[idx]))
        out[idx] = running
    return out


def bh_adjusted(p) -> np.ndarray:
    p = _validate(p)
    m = p.size
    order = np.argsort(p, kind="stable")
    out = np.empty(m)
    running = 1.0
    for rank in range(m - 1, -1, -1):
        idx = order[rank]
        running = min(running, min(1.0, m * p[idx] / (rank + 1)))
        out[idx] = running
    return out


def harmonic(m: int) -> float:
    return float(sum(Fraction(1, k) for k in range(1, m + 1))) if m else 0.0


def by_adjusted(p) -> np.ndarray:
    p = _validate(p)
    return np.minimum(1.0, bh_adjusted(p) * harmonic(p.size))


# ------------------------------------------------------------------------------------------
# Decision oracles: the procedures run literally at a level alpha.
# ------------------------------------------------------------------------------------------
def bonferroni_reject(p, alpha: float) -> np.ndarray:
    p = _validate(p)
    return p <= alpha / p.size if p.size else np.zeros(0, bool)


def holm_reject(p, alpha: float) -> np.ndarray:
    """Holm: walk up the sorted p-values; stop at the first p_(j) > alpha / (m - j + 1)."""
    p = _validate(p)
    m = p.size
    reject = np.zeros(m, bool)
    for j, idx in enumerate(sorted(range(m), key=lambda i: p[i]), start=1):
        if p[idx] <= alpha / (m - j + 1):
            reject[idx] = True
        else:
            break
    # Ties: a hypothesis tied with a rejected one is rejected too (same evidence).
    if reject.any():
        reject |= p <= p[reject].max()
    return reject


def bh_reject(p, alpha: float, *, scale: float = 1.0) -> np.ndarray:
    """BH: k = max{i : p_(i) <= i alpha / (m scale)}; reject every p <= p_(k)."""
    p = _validate(p)
    m = p.size
    srt = sorted(p)
    k = 0
    for i in range(1, m + 1):
        if srt[i - 1] <= i * alpha / (m * scale):
            k = i
    return p <= srt[k - 1] if k else np.zeros(m, bool)


def by_reject(p, alpha: float) -> np.ndarray:
    p = _validate(p)
    return bh_reject(p, alpha, scale=harmonic(p.size))


def adjusted_from_decisions(p, reject_rule, candidates=None) -> np.ndarray:
    """Smallest alpha in a candidate grid at which ``reject_rule`` rejects each hypothesis.

    Every adjusted p-value of the procedures above is one of {min(1, c p_j)} for the
    multipliers below. That grid therefore contains the exact answer, and 1.0 is always
    included.
    """
    p = _validate(p)
    m = p.size
    if candidates is None:
        mults = set()
        for j in range(1, m + 1):
            for num in (m, m - j + 1):
                mults.add(Fraction(num, 1))
            mults.add(Fraction(m, j))
            mults.add(Fraction(m, j) * Fraction(harmonic(m)).limit_denominator(10**12))
        # Nudge up by a relative 1e-12 so that floating rounding in the decision comparison
        # cannot skip the exact candidate. Tests compare at a relative tolerance of 1e-9.
        candidates = sorted(
            {min(1.0, float(c) * x * (1 + 1e-12)) for c in mults for x in p} | {1.0}
        )
    out = np.ones(m)
    found = np.zeros(m, bool)
    for a in sorted(candidates):
        rej = reject_rule(p, a)
        newly = rej & ~found
        out[newly] = a
        found |= rej
        if found.all():
            break
    return out


def closed_bonferroni_adjusted(p) -> np.ndarray:
    """Closed testing with Bonferroni local tests, by brute force over all intersections.

    H_i is rejected at alpha iff every intersection S containing i has
    min_{j in S} p_j <= alpha / |S|. So adjusted p_i = max_{S containing i} min(1, |S| min_S p).
    Exponential in m; used only for m <= 14.
    """
    p = _validate(p)
    m = p.size
    if m > 14:
        raise ValueError("brute-force closed testing is limited to m <= 14")
    out = np.zeros(m)
    for size in range(1, m + 1):
        for subset in itertools.combinations(range(m), size):
            local = min(1.0, size * min(p[j] for j in subset))
            for i in subset:
                out[i] = max(out[i], local)
    return out
