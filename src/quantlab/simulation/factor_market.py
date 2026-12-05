"""Heterogeneous factor generator; parameters and realized factors are oracle-only."""

import numpy as np

from quantlab.reproducibility.config import FactorMarketConfig
from quantlab.simulation.base import SyntheticMarket, draw_ar1_signals, spawn_generators

GENERATOR_VERSION = "1.0.0"


def generate_factor_market(cfg: FactorMarketConfig, seed: int) -> SyntheticMarket:
    rng = spawn_generators(seed)
    signals, pre = draw_ar1_signals(
        rng[0], rng[1], cfg.n_periods, cfg.n_assets, cfg.n_signals, cfg.signal_persistence
    )
    b = np.asarray(cfg.loadings)
    q = np.asarray(cfg.factor_covariance)
    d, c = np.asarray(cfg.idiosyncratic_volatility), np.asarray(cfg.signal_coefficients)
    z = rng[2].standard_normal((cfg.n_periods, b.shape[1] + cfg.n_assets))
    factors = z[:, : b.shape[1]] @ np.linalg.cholesky(q).T
    idio = z[:, b.shape[1] :] * d
    if cfg.innovation == "student_t":
        scale = np.sqrt((cfg.student_t_df - 2) / rng[3].chisquare(cfg.student_t_df, cfg.n_periods))
        factors *= scale[:, None]
        idio *= scale[:, None]
    lagged = np.empty((cfg.n_periods, cfg.n_assets))
    lagged[0] = pre[:, 0]
    lagged[1:] = signals[:-1, :, 0]
    returns = np.asarray(cfg.means) + factors @ b.T + idio + lagged * c
    residual_cov = b @ q @ b.T + np.diag(d * d)
    return SyntheticMarket(
        generator="factor_market",
        generator_version=GENERATOR_VERSION,
        seed=seed,
        returns=returns,
        signals=signals,
        ground_truth={
            "conditional_covariance": residual_cov.tolist(),
            "unconditional_covariance": (residual_cov + np.diag(c * c)).tolist(),
            "conditional_mean": "means + signal_coefficients * signals[t,:,0]",
            "mean": list(cfg.means),
            "signal_coefficients": c.tolist(),
            "signal_ic": (c / np.sqrt(np.diag(residual_cov) + c * c)).tolist(),
            "null_mean_under_F_t": bool(np.all(c == 0) and np.all(np.asarray(cfg.means) == 0)),
            "truth_registry_version": "1.0.0",
        },
        oracle_state={"factors": factors},
    )
