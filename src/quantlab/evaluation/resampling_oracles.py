"""Independent finite-source expectations, not inferred from generated paths."""

import numpy as np


def stationary_expected_covariance(source, lag, mean_block_length):
    # Politis & Romano (1994) construction. Conditional on fixed centered x:
    # no restart in h steps has probability q^h and endpoint i+h mod n;
    # at least one uniform restart makes the endpoint independent/uniform,
    # whose centered expectation is zero. Hence q^h * gamma_circular(h).
    # Unlike a fixed block cutoff this is generally nonzero for h>=L.
    x = np.asarray(source, dtype=float)
    x = x - x.mean(axis=0)
    if lag < 0 or mean_block_length < 1:
        raise ValueError("invalid stationary oracle arguments")
    gamma = x.T @ np.roll(x, -lag, axis=0) / len(x)
    return (1 - 1 / mean_block_length) ** lag * gamma


def moving_expected_lag_product(source, n_output, block_length, lag):
    # Classic noncircular blocks have offset-dependent means m_j. For a pair
    # in one block average x_(s+j)x_(s+j+h) over uniform starts s. Across two
    # independently started blocks use m_j*m_k. Weight by exact target offsets.
    x = np.asarray(source, dtype=float)
    n = len(x)
    L = block_length
    if not 1 <= L <= n or not 0 <= lag < n_output:
        raise ValueError("invalid moving oracle arguments")
    starts = n - L + 1
    means = np.array([x[j : j + starts].mean(axis=0) for j in range(L)])
    counts = np.bincount(np.arange(n_output - lag) % L, minlength=L)
    result = np.zeros((x.shape[1], x.shape[1]))
    for j in range(L):
        if j + lag < L:
            product = x[j : j + starts].T @ x[j + lag : j + lag + starts] / starts
        else:
            product = np.outer(means[j], means[(j + lag) % L])
        result += counts[j] * product
    return result / (n_output - lag)
