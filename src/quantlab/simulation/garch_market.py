"""GARCH(1,1) with deterministic h0 and observable mean predictors."""

import numpy as np

from quantlab.reproducibility.config import GarchMarketConfig
from quantlab.simulation.base import (
    SyntheticMarket,
    draw_ar1_signals,
    draw_unit_variance_innovations,
    spawn_generators,
)

GENERATOR_VERSION = "1.0.0"


def generate_garch_market(cfg: GarchMarketConfig, seed: int) -> SyntheticMarket:
    rng = spawn_generators(seed)
    signals, _ = draw_ar1_signals(
        rng[0], rng[1], cfg.n_periods, cfg.n_assets, cfg.n_signals, cfg.signal_persistence
    )
    z = draw_unit_variance_innovations(
        rng[2],
        rng[3],
        cfg.n_periods,
        cfg.n_assets,
        cfg.cross_correlation,
        cfg.innovation,
        cfg.student_t_df,
    )
    unconditional = cfg.omega / (1 - cfg.alpha - cfg.beta)
    h = np.empty_like(z)
    eps = np.empty_like(z)
    h[0] = unconditional
    eps[0] = np.sqrt(h[0]) * z[0]
    for t in range(1, cfg.n_periods):
        h[t] = cfg.omega + cfg.alpha * eps[t - 1] ** 2 + cfg.beta * h[t - 1]
        eps[t] = np.sqrt(h[t]) * z[t]
    returns = cfg.mean_return + eps
    # r0 has no planted component: epsilon0 and hence h1 are identified from F0.
    returns[1:] += cfg.signal_coefficient * signals[:-1, :, 0]
    kurt = (
        3.0 if cfg.innovation == "gaussian" else 3 * (cfg.student_t_df - 2) / (cfg.student_t_df - 4)
    )
    q = kurt * cfg.alpha**2 + 2 * cfg.alpha * cfg.beta + cfg.beta**2
    fourth = None
    rho1 = None
    if q < 1:
        eh2 = unconditional**2 * (1 - (cfg.alpha + cfg.beta) ** 2) / (1 - q)
        fourth = kurt * eh2
        rho1 = ((cfg.alpha * kurt + cfg.beta) * eh2 - (cfg.alpha + cfg.beta) * unconditional**2) / (
            fourth - unconditional**2
        )
    return SyntheticMarket(
        "garch_market",
        GENERATOR_VERSION,
        seed,
        returns,
        signals,
        ground_truth={
            "unconditional_residual_variance": unconditional,
            "initial_variance": unconditional,
            "initialization": "deterministic h0; not strict-stationary law; second moment constant",
            "conditional_mean": "mu+signal_coefficient*signals[t,:,0]",
            "conditional_variance": "omega+alpha*epsilon[t]^2+beta*h[t]",
            "finite_fourth_moment": q < 1,
            "fourth_moment_stationary_limit": fourth,
            "squared_return_acf1_stationary_limit": rho1,
            "squared_acf_decay": cfg.alpha + cfg.beta,
            "signal_coefficient": cfg.signal_coefficient,
        },
        oracle_state={"conditional_variance": h, "residuals": eps},
    )
