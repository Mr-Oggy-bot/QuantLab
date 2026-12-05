"""Property tests for purged / embargoed splits (ACCEPTANCE M3; RESEARCH_PROTOCOL §3)."""

import numpy as np
import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from quantlab.backtest.splits import purged_kfold_splits, purged_walk_forward_splits

params = st.tuples(st.integers(10, 200), st.integers(2, 8), st.integers(0, 10), st.integers(0, 10))


def label_span(idx, h):
    return idx.min(), idx.max() + h


@settings(max_examples=300, deadline=None)
@given(params)
def test_kfold_purging_embargo_and_partition(p):
    n, k, h, e = p
    k = min(k, n)
    splits = purged_kfold_splits(n, k, h, e)
    tests = np.concatenate([te for _, te in splits])
    np.testing.assert_array_equal(np.sort(tests), np.arange(n))  # test folds partition 0..n-1
    for train, test in splits:
        a, last = label_span(test, h)
        assert not np.intersect1d(train, test).size
        # no training label interval [j, j+h] touches the test label span [a, last]
        assert not np.any((train <= last) & (train + h >= a))
        b = test.max() + 1
        assert not np.any((train >= b) & (train < b + e))
        # nothing outside purge/embargo zones was dropped
        j = np.arange(n)
        kept = ~((j <= last) & (j + h >= a)) & ~((j >= b) & (j < b + e))
        np.testing.assert_array_equal(train, np.flatnonzero(kept))


@settings(max_examples=300, deadline=None)
@given(params, st.integers(1, 30))
def test_walk_forward_is_strictly_past_and_purged(p, size):
    n, _, h, e = p
    for train, test in purged_walk_forward_splits(n, size, h, e):
        assert train.max() + h < test.min()  # labels resolve before the test block starts
        assert np.all(np.diff(test) == 1)


def test_purging_example_by_hand():
    # n=10, folds of 5, horizon 2: test [5,9] has label span [5,11]; training j needs
    # j+2 < 5 -> j <= 2, so samples 3 and 4 are purged. For test [0,4] (span [0,6]),
    # embargo 2 removes 5 and 6; 5, 6 are already purged (j <= 6), leaving 7, 8, 9.
    (tr0, _te0), (tr1, _te1) = purged_kfold_splits(10, 2, 2, 2)
    np.testing.assert_array_equal(tr1, [0, 1, 2])
    np.testing.assert_array_equal(tr0, [7, 8, 9])


def test_invalid_arguments():
    with pytest.raises(ValueError):
        purged_kfold_splits(10, 1, 0, 0)
    with pytest.raises(ValueError):
        purged_walk_forward_splits(10, 0, 0, 0)
