"""Controlled synthetic AR source with independent regenerated predictor processes."""

import numpy as np

from quantlab.reproducibility.config import BootstrapMarketConfig
from quantlab.simulation.base import (
    SyntheticMarket,
    array_sha256,
    constant_correlation_cholesky,
    draw_ar1_signals,
)
from quantlab.simulation.resampling import (
    moving_block_indices,
    resample_joint_returns,
    stationary_indices,
)

GENERATOR_VERSION = "1.0.0"


def generate_bootstrap_market(cfg: BootstrapMarketConfig, seed: int) -> SyntheticMarket:
    rng = [np.random.Generator(np.random.PCG64(c)) for c in np.random.SeedSequence(seed).spawn(5)]
    signals, pre = draw_ar1_signals(
        rng[0], rng[1], cfg.n_periods, cfg.n_assets, cfg.n_signals, cfg.signal_persistence
    )
    L = constant_correlation_cholesky(cfg.n_assets, cfg.cross_correlation)
    previous = cfg.source_volatility * (L @ rng[4].standard_normal(cfg.n_assets))
    shocks = rng[2].standard_normal((cfg.source_n_periods, cfg.n_assets))
    source = np.empty_like(shocks)
    for t in range(len(source)):
        previous = cfg.source_persistence * previous + cfg.source_volatility * np.sqrt(
            1 - cfg.source_persistence**2
        ) * (L @ shocks[t])
        source[t] = previous
    source -= source.mean(axis=0)
    if cfg.method == "moving_block":
        indices = moving_block_indices(len(source), cfg.n_periods, int(cfg.block_length), rng[3])
        restart = None
    else:
        indices, restart = stationary_indices(len(source), cfg.n_periods, cfg.block_length, rng[3])
    returns = resample_joint_returns(source, indices)
    lagged = np.empty_like(returns)
    lagged[0] = pre[:, 0]
    lagged[1:] = signals[:-1, :, 0]
    returns = returns + cfg.signal_coefficient * lagged
    state = {"source": source, "indices": indices}
    if restart is not None:
        state["restart_flags"] = restart
    return SyntheticMarket(
        "bootstrap_market",
        GENERATOR_VERSION,
        seed,
        returns,
        signals,
        ground_truth={
            "source_dataset_sha256": array_sha256(source),
            "source_kind": "controlled stationary Gaussian AR, sample-centered",
            "source_ar_persistence": cfg.source_persistence,
            "signal_only_marginal_slope": cfg.signal_coefficient,
            "conditional_mean": (
                "beta*s_t + conditional resampled-return mea"
                "n; return-history predictability may remain"
            ),
            "conditional_variance": (
                "conditional finite-source resampling mixture; not universal market null"
            ),
            "removed_relationships": (
                "source/predictor coupling removed by independent predictor streams"
            ),
            "retained_relationships": (
                "joint cross-asset structure and some source return-lag dependence"
            ),
            "rng_implementation": (
                "numpy.random.Generator(PCG64); SeedSequence.spawn(5); bootstrap_market.py roles"
            ),
        },
        oracle_state=state,
    )
