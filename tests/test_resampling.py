"""Deterministic analytical resampling tests complement independent-path MC."""

import numpy as np
import pytest

from quantlab.evaluation.resampling_oracles import (
    moving_expected_lag_product,
    stationary_expected_covariance,
)
from quantlab.reproducibility.config import BootstrapMarketConfig
from quantlab.simulation import generate
from quantlab.simulation.resampling import (
    dependence_diagnostics,
    moving_block_indices,
    resample_joint_returns,
    stationary_indices,
)


class StubRNG:
    def __init__(self, integers, uniforms=()):
        self.values = iter(integers)
        self.uniforms = iter(uniforms)

    def integers(self, low, high):
        value = next(self.values)
        assert low <= value < high
        return value

    def random(self):
        return next(self.uniforms)


def test_moving_exact_blocks_and_boundaries():
    out = moving_block_indices(5, 8, 3, StubRNG([1, 0, 2]))
    np.testing.assert_array_equal(out, [1, 2, 3, 0, 1, 2, 2, 3])
    full = moving_block_indices(5, 12, 5, StubRNG([0, 0, 0]))
    np.testing.assert_array_equal(full, [0, 1, 2, 3, 4, 0, 1, 2, 3, 4, 0, 1])


def test_stationary_exact_restart_probability_and_circular_wrap():
    idx, flags = stationary_indices(5, 6, 8, StubRNG([4], [0.9] * 5))
    np.testing.assert_array_equal(idx, [4, 0, 1, 2, 3, 4])
    np.testing.assert_array_equal(flags, [True, False, False, False, False, False])
    idx, flags = stationary_indices(5, 3, 8, StubRNG([4, 2], [0.124, 0.126]))
    np.testing.assert_array_equal(idx, [4, 2, 3])
    np.testing.assert_array_equal(flags, [True, True, False])


def test_L1_large_L_and_constant_sources():
    idx, flags = stationary_indices(5, 4, 1, StubRNG([0, 4, 2, 1], [0.9] * 3))
    np.testing.assert_array_equal(idx, [0, 4, 2, 1])
    assert flags.all()
    idx, _ = stationary_indices(5, 8, 1e9, StubRNG([3], [0.5] * 7))
    np.testing.assert_array_equal(idx, [3, 4, 0, 1, 2, 3, 4, 0])
    source = np.full((5, 2), 7.0)
    np.testing.assert_array_equal(resample_joint_returns(source, idx), np.full((8, 2), 7.0))
    assert dependence_diagnostics(source, [0, 1])["1"]["autocorrelation"] == [None, None]
    np.testing.assert_array_equal(stationary_expected_covariance(source, 9, 8), np.zeros((2, 2)))


def test_joint_assets_preserve_exact_relation():
    x = np.array([0.0, 1.0, 4.0, 9.0, 16.0])
    source = np.column_stack([x, 2 * x])
    result = resample_joint_returns(source, np.array([4, 0, 2, 1, 3]))
    np.testing.assert_array_equal(result[:, 1], 2 * result[:, 0])


def test_hand_computed_oracles_separate_moving_and_stationary():
    x = np.array([[-1.0], [1.0]])
    np.testing.assert_allclose(stationary_expected_covariance(x, 1, 2), [[-0.5]])
    # Nonzero at h=L: directly refutes the replaced generic cutoff criterion.
    np.testing.assert_allclose(stationary_expected_covariance(x, 2, 2), [[0.25]])
    x = np.array([[1.0], [2.0], [4.0]])
    np.testing.assert_allclose(moving_expected_lag_product(x, 4, 2, 0), [[6.25]])
    np.testing.assert_allclose(moving_expected_lag_product(x, 4, 2, 1), [[14.5 / 3]])
    np.testing.assert_allclose(moving_expected_lag_product(x, 4, 2, 2), [[5.625]])


@pytest.mark.parametrize("method", ["moving_block", "stationary"])
def test_bootstrap_market_determinism_prefix_independent_predictors(method):
    cfg = BootstrapMarketConfig(
        n_periods=500,
        n_assets=2,
        n_signals=2,
        source_n_periods=257,
        method=method,
        block_length=8.0,
    )
    a = generate(cfg, 7131)
    b = generate(cfg, 7131)
    short = generate(cfg.model_copy(update={"n_periods": 300}), 7131)
    assert a.content_hashes() == b.content_hashes()
    np.testing.assert_array_equal(a.returns[:300], short.returns)
    np.testing.assert_array_equal(a.signals[:300], short.signals)
    np.testing.assert_array_equal(a.returns, a.oracle_state["source"][a.oracle_state["indices"]])
    assert np.all(a.oracle_state["indices"] < cfg.source_n_periods)


@pytest.mark.parametrize("length", [0, 2.5, 258])
def test_invalid_moving_length(length):
    with pytest.raises(ValueError):
        BootstrapMarketConfig(
            n_periods=100,
            n_assets=1,
            n_signals=1,
            source_n_periods=257,
            method="moving_block",
            block_length=length,
        )


def test_stationary_finite_markov_kernel_exact_expectation():
    source = np.array([[1.0, -1.0], [2.0, 3.0], [4.0, 2.0]])
    source -= source.mean(axis=0)
    n = len(source)
    L = 8
    kernel = np.full((n, n), 1 / (L * n))
    for i in range(n):
        kernel[i, (i + 1) % n] += 1 - 1 / L
    for lag in (0, 1, 2, 3, 8, 17):
        exact = source.T @ np.linalg.matrix_power(kernel, lag) @ source / n
        np.testing.assert_allclose(
            stationary_expected_covariance(source, lag, L), exact, rtol=1e-13, atol=1e-14
        )
