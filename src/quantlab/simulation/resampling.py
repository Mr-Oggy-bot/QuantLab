"""Joint-index moving-block and stationary bootstrap interfaces; no file access."""

import math
import operator

import numpy as np


def moving_block_indices(n_source, n_output, block_length, rng):
    n_source, n_output, block_length = map(operator.index, (n_source, n_output, block_length))
    if n_source < 1 or n_output < 1 or not 1 <= block_length <= n_source:
        raise ValueError("invalid moving-block dimensions")
    indices = np.empty(n_output, dtype=np.int64)
    for t in range(0, n_output, block_length):
        start = rng.integers(0, n_source - block_length + 1)
        length = min(block_length, n_output - t)
        indices[t : t + length] = start + np.arange(length)
    return indices


def stationary_indices(n_source, n_output, mean_block_length, rng):
    n_source, n_output = map(operator.index, (n_source, n_output))
    if (
        n_source < 1
        or n_output < 1
        or not math.isfinite(mean_block_length)
        or mean_block_length < 1
    ):
        raise ValueError("invalid stationary-bootstrap dimensions")
    p = 1 / mean_block_length
    indices = np.empty(n_output, dtype=np.int64)
    restart = np.zeros(n_output, dtype=bool)
    indices[0] = rng.integers(0, n_source)
    restart[0] = True
    for t in range(1, n_output):
        restart[t] = rng.random() < p
        indices[t] = rng.integers(0, n_source) if restart[t] else (indices[t - 1] + 1) % n_source
    return indices, restart


def resample_joint_returns(source, indices):
    source = np.asarray(source, dtype=float)
    indices = np.asarray(indices)
    if source.ndim != 2 or not len(source) or not np.isfinite(source).all():
        raise ValueError("source must be finite (T,N)")
    if (
        indices.ndim != 1
        or indices.dtype.kind not in "iu"
        or np.any(indices < 0)
        or np.any(indices >= len(source))
    ):
        raise ValueError("invalid joint resampling indices")
    return source[indices]


def dependence_diagnostics(values, lags):
    x = np.asarray(values)
    x = x - x.mean(axis=0)
    variance = np.mean(x * x, axis=0)
    output = {}
    for lag in lags:
        if not 0 <= lag < len(x):
            raise ValueError("lag outside data")
        cov = x.T @ x / len(x) if lag == 0 else x[:-lag].T @ x[lag:] / (len(x) - lag)
        output[str(lag)] = {
            "covariance": cov.tolist(),
            "autocorrelation": [
                float(cov[j, j] / variance[j]) if variance[j] > 0 else None
                for j in range(x.shape[1])
            ],
        }
    return output
