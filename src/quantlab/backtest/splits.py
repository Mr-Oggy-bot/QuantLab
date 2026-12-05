"""Purged and embargoed evaluation splits (RESEARCH_PROTOCOL §3).

Sample j has label interval [j, j + h]. For a test block of samples [a, b) the test
label span is [a, b - 1 + h]. A training sample is *purged* if its label interval
intersects that span. An *embargo* of e periods removes samples j in [b, b + e) after
each test block. Walk-forward splits additionally train only on samples before the
test block (expanding window).
"""

from __future__ import annotations

import itertools

import numpy as np


def _check(n: int, horizon: int, embargo: int) -> None:
    if n < 2 or horizon < 0 or embargo < 0:
        raise ValueError("n >= 2, horizon >= 0, embargo >= 0 required")


def _train_mask(n: int, a: int, b: int, horizon: int, embargo: int) -> np.ndarray:
    j = np.arange(n)
    overlaps = (j <= b - 1 + horizon) & (j + horizon >= a)  # [j,j+h] ∩ [a,b-1+h] ≠ ∅
    embargoed = (j >= b) & (j < b + embargo)
    return ~overlaps & ~embargoed


def purged_kfold_splits(n: int, n_folds: int, horizon: int, embargo: int):
    """Contiguous test folds; training uses both sides after purging and embargo."""
    _check(n, horizon, embargo)
    if not 2 <= n_folds <= n:
        raise ValueError("2 <= n_folds <= n required")
    edges = np.linspace(0, n, n_folds + 1).astype(int)
    out = []
    for a, b in itertools.pairwise(edges):
        out.append((np.flatnonzero(_train_mask(n, a, b, horizon, embargo)), np.arange(a, b)))
    return out


def purged_walk_forward_splits(
    n: int, test_size: int, horizon: int, embargo: int, min_train: int = 1
):
    """Expanding window: train on purged samples strictly before each test block."""
    _check(n, horizon, embargo)
    if test_size < 1:
        raise ValueError("test_size >= 1 required")
    out = []
    a = min_train + horizon
    while a < n:
        b = min(a + test_size, n)
        mask = _train_mask(n, a, b, horizon, embargo) & (np.arange(n) < a)
        train = np.flatnonzero(mask)
        if len(train) >= min_train:
            out.append((train, np.arange(a, b)))
        a = b
    return out
