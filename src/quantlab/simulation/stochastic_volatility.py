"""Latent stationary log-volatility with causal next-period leverage."""

import math

import numpy as np
from scipy.special import gammaln

from quantlab.reproducibility.config import StochasticVolatilityConfig
from quantlab.simulation.base import SyntheticMarket, draw_ar1_signals

GENERATOR_VERSION = "1.0.0"


def generate_stochastic_volatility(cfg: StochasticVolatilityConfig, seed: int) -> SyntheticMarket:
    rng = [np.random.Generator(np.random.PCG64(c)) for c in np.random.SeedSequence(seed).spawn(6)]
    shape = (cfg.n_periods, cfg.n_assets)
    v = cfg.volatility_of_volatility**2 / (1 - cfg.persistence**2)
    initial = cfg.mean_log_variance + np.sqrt(v) * rng[0].standard_normal(cfg.n_assets)
    u = rng[1].standard_normal(shape)
    g = rng[2].standard_normal(shape)
    z = g.copy()
    mean_scale = 1.0
    if cfg.innovation == "student_t":
        df = cfg.student_t_df
        z *= np.sqrt((df - 2) / rng[3].chisquare(df, cfg.n_periods))[:, None]
        mean_scale = math.exp(
            0.5 * math.log((df - 2) / 2) + gammaln((df - 1) / 2) - gammaln(df / 2)
        )
    signals, _ = draw_ar1_signals(
        rng[4], rng[5], cfg.n_periods, cfg.n_assets, cfg.n_signals, cfg.signal_persistence
    )
    x = np.empty(shape)
    x[0] = initial
    for t in range(1, cfg.n_periods):
        eta = cfg.leverage * g[t - 1] + np.sqrt(1 - cfg.leverage**2) * u[t]
        x[t] = (
            cfg.mean_log_variance
            + cfg.persistence * (x[t - 1] - cfg.mean_log_variance)
            + cfg.volatility_of_volatility * eta
        )
    with np.errstate(over="raise", invalid="raise"):
        returns = cfg.mean_return + np.exp(x / 2) * z
        returns[1:] += cfg.signal_coefficient * signals[:-1, :, 0]
        oracle_variance = np.exp(
            cfg.mean_log_variance
            + cfg.persistence * (x - cfg.mean_log_variance)
            + cfg.volatility_of_volatility * cfg.leverage * g
            + 0.5 * cfg.volatility_of_volatility**2 * (1 - cfg.leverage**2)
        )
    m2 = math.exp(cfg.mean_log_variance + 0.5 * v)
    kappa = (
        3 if cfg.innovation == "gaussian" else 3 * (cfg.student_t_df - 2) / (cfg.student_t_df - 4)
    )
    return SyntheticMarket(
        "stochastic_volatility",
        GENERATOR_VERSION,
        seed,
        returns,
        signals,
        ground_truth={
            "stationary_log_variance_mean": cfg.mean_log_variance,
            "stationary_log_variance_variance": v,
            "unconditional_residual_variance": m2,
            "unconditional_residual_fourth_moment": kappa
            * math.exp(2 * cfg.mean_log_variance + 2 * v),
            "conditional_mean": "mu+c*signals[t,:,0]",
            "observable_conditional_variance": (
                "E[exp(x_next)|observable F_t]; generally requires unresolved filtering"
            ),
            "oracle_conditional_variance": (
                "exp(mu_x+phi*(x_t-mu_x)+sigma_v*lambda*g_t+sigma_v^2*(1-lambda^2)/2)"
            ),
            "leverage_gaussian_driver_correlation": cfg.leverage,
            "leverage_standardized_return_correlation": cfg.leverage * mean_scale,
            "squared_residual_acf1_no_leverage": (math.exp(v * cfg.persistence) - 1)
            / (kappa * math.exp(v) - 1)
            if cfg.leverage == 0
            else None,
            "rng_implementation": (
                "numpy.random.Generator(PCG64); SeedSequence.spawn(6); "
                "roles in stochastic_volatility.py"
            ),
        },
        oracle_state={
            "log_variance": x,
            "gaussian_return_driver": g,
            "oracle_conditional_variance": oracle_variance,
        },
    )
