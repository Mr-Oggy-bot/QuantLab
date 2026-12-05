"""Controlled fees/spreads/delays over an unchanged M0 planted market."""

import numpy as np

from quantlab.reproducibility.config import CostLiquidityConfig
from quantlab.simulation.base import SyntheticMarket
from quantlab.simulation.planted_signal import generate_planted_signal_market

GENERATOR_VERSION = "1.0.0"


def generate_cost_liquidity(cfg: CostLiquidityConfig, seed: int) -> SyntheticMarket:
    base = generate_planted_signal_market(cfg.underlying, seed)
    rng = [np.random.Generator(np.random.PCG64(c)) for c in np.random.SeedSequence(seed).spawn(6)]
    v = cfg.spread_innovation_std**2 / (1 - cfg.spread_persistence**2)
    previous = np.sqrt(v) * rng[4].standard_normal(cfg.n_assets)
    noise = rng[5].standard_normal((cfg.n_periods, cfg.n_assets))
    logdeviation = np.empty_like(noise)
    for t in range(cfg.n_periods):
        previous = cfg.spread_persistence * previous + cfg.spread_innovation_std * noise[t]
        logdeviation[t] = previous
    multiplier = np.ones(cfg.n_periods)
    if cfg.liquidity_change_at is not None:
        multiplier[np.arange(cfg.n_periods) >= cfg.liquidity_change_at] = cfg.post_change_multiplier
    with np.errstate(over="raise", invalid="raise"):
        spread = cfg.full_spread_mean * multiplier[:, None] * np.exp(logdeviation - v / 2)
        volatility_rate = cfg.volatility_cost_coefficient * np.abs(base.returns)
    shape = base.returns.shape
    return SyntheticMarket(
        "cost_liquidity",
        GENERATOR_VERSION,
        seed,
        base.returns,
        base.signals,
        ground_truth={
            "underlying_generator": "planted_signal@0.1.0",
            "underlying_ground_truth": base.ground_truth,
            "execution_delay": cfg.execution_delay,
            "cost_units": (
                "currency for notional changes; spread/proportional/volatility rates dimensionless"
            ),
            "spread_population_mean": (
                "full_spread_mean * current deterministic liquidity multiplier"
            ),
            "volatility_rate": "coefficient * abs(return available at fill close)",
            "liquidity_change_at": cfg.liquidity_change_at,
            "model_status": "controlled assumptions; not empirically calibrated price impact",
            "rng_implementation": (
                "PCG64; SeedSequence.spawn(6); underlying roles 0..3, liquidity init=4, noise=5"
            ),
        },
        oracle_state={
            "fixed_fee_currency": np.full(shape, cfg.fixed_fee_currency),
            "proportional_rate": np.full(shape, cfg.proportional_rate),
            "full_spread": spread,
            "volatility_rate": volatility_rate,
            "log_liquidity_deviation": logdeviation,
        },
    )
