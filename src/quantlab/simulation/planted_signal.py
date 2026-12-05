"""Planted-signal market: exactly one signal has known, constant predictive power.

Data-generating process (see MATHEMATICAL_SPECIFICATION.md §3):

    s_{t,i,k}  stationary Gaussian AR(1) with coefficient phi, unit variance
    r_{t+1,i} = mu + sigma * ( rho * s_{t,i,k*} + sqrt(1 - rho^2) * eps_{t+1,i} )

with eps as in the null market and independent of all signals. The pre-sample value
s_{-1} drives r_0, so the return process is strictly stationary from t = 0.

Exact ground truth (derivations in the specification):
    Corr(s_{t,i,k*}, r_{t+1,i}) = rho;   Corr(s_{t,i,k}, r_{t+1,i}) = 0 for k != k*
    Var(r_{t,i}) = sigma^2  (signal strength does not change total variance)
    Corr(r_{t,i}, r_{t,j}) = (1 - rho^2) c
    Corr(r_{t,i}, r_{t+h,i}) = rho^2 phi^h  (h >= 1): returns are slightly self-predictable
    Corr(s_{t,i,k*}, r_{t,i}) = rho phi  (contemporaneous, NOT tradeable)
    Spearman(s_{t,i,k*}, r_{t+1,i}) = (6/pi) arcsin(rho/2)  (gaussian innovations only)
    Linear rule w_{t,i} = s_{t,i,k*}/N:
        E[pnl] = sigma rho,  Var[pnl] = (mu^2 + sigma^2 (1 + rho^2)) / N

With rho = 0 the returns are bit-identical to ``generate_null_market`` for the same
seed and shared parameters (nesting property, tested).
"""

from __future__ import annotations

import math

import numpy as np

from quantlab.reproducibility.config import PlantedSignalConfig
from quantlab.simulation.base import (
    STREAM_RETURN_CHI2_MIXING,
    STREAM_RETURN_GAUSSIAN,
    STREAM_SIGNAL_INIT,
    STREAM_SIGNAL_INNOVATION,
    SyntheticMarket,
    draw_ar1_signals,
    draw_unit_variance_innovations,
    spawn_generators,
)
from quantlab.simulation.null_market import excess_kurtosis

GENERATOR_NAME = "planted_signal"
GENERATOR_VERSION = "0.1.0"  # bump on ANY change that alters output for a given (config, seed)


def generate_planted_signal_market(cfg: PlantedSignalConfig, seed: int) -> SyntheticMarket:
    rngs = spawn_generators(seed)
    signals, s_pre = draw_ar1_signals(
        rngs[STREAM_SIGNAL_INIT],
        rngs[STREAM_SIGNAL_INNOVATION],
        cfg.n_periods,
        cfg.n_assets,
        cfg.n_signals,
        cfg.signal_persistence,
    )
    eps = draw_unit_variance_innovations(
        rngs[STREAM_RETURN_GAUSSIAN],
        rngs[STREAM_RETURN_CHI2_MIXING],
        cfg.n_periods,
        cfg.n_assets,
        cfg.cross_correlation,
        cfg.innovation,
        cfg.student_t_df,
    )
    k = cfg.planted_signal_index
    rho = cfg.signal_ic
    # Lagged planted signal: row t holds s_{t-1}; row 0 holds the unobserved pre-sample value.
    lagged = np.empty((cfg.n_periods, cfg.n_assets), dtype=np.float64)
    lagged[0] = s_pre[:, k]
    lagged[1:] = signals[:-1, :, k]
    if rho == 0.0:
        returns = cfg.mean_return + cfg.volatility * eps
    else:
        returns = cfg.mean_return + cfg.volatility * (
            rho * lagged + math.sqrt(1.0 - rho * rho) * eps
        )

    mu, sigma, phi, c = (
        cfg.mean_return,
        cfg.volatility,
        cfg.signal_persistence,
        cfg.cross_correlation,
    )
    ics = [0.0] * cfg.n_signals
    ics[k] = rho
    gt = {
        "has_predictive_signal": rho != 0.0,
        "planted_signal_index": k,
        "predictive_ic_pearson": ics,
        "predictive_ic_spearman_planted": (
            (6.0 / math.pi) * math.asin(rho / 2.0) if cfg.innovation == "gaussian" else None
        ),
        "contemporaneous_corr_planted": rho * phi,
        "return_mean": mu,
        "return_std": sigma,
        "pairwise_return_correlation": (1.0 - rho * rho) * c if cfg.n_assets > 1 else None,
        "return_autocorrelation_lag1": rho * rho * phi,
        "signal_autocorrelation_lag1": phi,
        "innovation_excess_kurtosis": excess_kurtosis(cfg),
        "linear_rule_expected_pnl": sigma * rho,
        "linear_rule_pnl_std": math.sqrt(
            (mu * mu + sigma * sigma * (1.0 + rho * rho)) / cfg.n_assets
        ),
        "notes": (
            "Spearman closed form holds only for gaussian innovations. Return marginals are a "
            "convolution of a normal and the innovation law, so they are not exactly normal or t "
            "when rho != 0 and innovations are student_t."
        ),
    }
    gt["linear_rule_sharpe_per_period"] = gt["linear_rule_expected_pnl"] / gt["linear_rule_pnl_std"]
    return SyntheticMarket(
        generator=GENERATOR_NAME,
        generator_version=GENERATOR_VERSION,
        seed=seed,
        returns=returns,
        signals=signals,
        ground_truth=gt,
    )
