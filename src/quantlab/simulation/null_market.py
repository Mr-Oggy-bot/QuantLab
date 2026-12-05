"""Null market: returns are unpredictable from every signal and from their own past.

Data-generating process (see MATHEMATICAL_SPECIFICATION.md §2):

    r_{t,i} = mu + sigma * eps_{t,i}
    eps_t   i.i.d. over t, E[eps]=0, Var(eps_i)=1, Corr(eps_i, eps_j)=c
    s_{t,i,k} stationary Gaussian AR(1), independent of {eps} entirely

Null hypothesis H0 (exact, by construction):
    For every t, the vector r_{t+1} is independent of the sigma-field
    F_t = sigma(r_u, s_u : u <= t). Hence E[r_{t+1} | F_t] = mu, and for any
    F_t-measurable position vector w_t, E[w_t' (r_{t+1} - mu)] = 0.

With mu = 0 (the default), no trading rule that uses only information available
at t has positive expected return. With mu != 0, a long-biased rule earns mu * E[sum w]
-- that is exposure to the mean (a "beta"), not predictability.
"""

from __future__ import annotations

import numpy as np

from quantlab.reproducibility.config import NullMarketConfig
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

GENERATOR_NAME = "null_market"
GENERATOR_VERSION = "0.1.0"  # bump on ANY change that alters output for a given (config, seed)

NULL_HYPOTHESIS = (
    "For all t, r_{t+1} is independent of F_t = sigma(r_u, s_u: u <= t); "
    "E[r_{t+1,i} | F_t] = mu for every asset i."
)


def excess_kurtosis(cfg: NullMarketConfig) -> float:
    if cfg.innovation == "gaussian":
        return 0.0
    nu = float(cfg.student_t_df)  # type: ignore[arg-type]
    return 6.0 / (nu - 4.0)


def generate_null_market(cfg: NullMarketConfig, seed: int) -> SyntheticMarket:
    rngs = spawn_generators(seed)
    signals, _ = draw_ar1_signals(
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
    returns = cfg.mean_return + cfg.volatility * eps

    mu, sigma = cfg.mean_return, cfg.volatility
    ground_truth = {
        "null_hypothesis": NULL_HYPOTHESIS,
        "has_predictive_signal": False,
        "predictive_ic_pearson": [0.0] * cfg.n_signals,
        "return_mean": mu,
        "return_std": sigma,
        "return_excess_kurtosis": excess_kurtosis(cfg),
        "pairwise_return_correlation": cfg.cross_correlation if cfg.n_assets > 1 else None,
        "return_autocorrelation_all_lags": 0.0,
        "signal_autocorrelation_lag1": cfg.signal_persistence,
        "marginal_distribution": (
            "normal" if cfg.innovation == "gaussian" else f"scaled_student_t(df={cfg.student_t_df})"
        ),
        # Linear cross-sectional rule w_{t,i} = s_{t,i,k}/N, pnl_{t+1} = sum_i w_{t,i} r_{t+1,i}
        "linear_rule_expected_pnl": 0.0,
        "linear_rule_pnl_std": float(np.sqrt((mu * mu + sigma * sigma) / cfg.n_assets)),
    }
    return SyntheticMarket(
        generator=GENERATOR_NAME,
        generator_version=GENERATOR_VERSION,
        seed=seed,
        returns=returns,
        signals=signals,
        ground_truth=ground_truth,
    )
