"""Persistent predictive regressor with contemporaneously correlated innovations."""

import numpy as np

from quantlab.reproducibility.config import CorrelatedPredictiveConfig
from quantlab.simulation.base import SyntheticMarket, draw_ar1_signals, spawn_generators

GENERATOR_VERSION = "1.0.0"


def generate_correlated_predictive(cfg: CorrelatedPredictiveConfig, seed: int) -> SyntheticMarket:
    rng = spawn_generators(seed)
    signals, pre = draw_ar1_signals(
        rng[0], rng[1], cfg.n_periods, cfg.n_assets, cfg.n_signals, cfg.junk_persistence
    )
    g = rng[2].standard_normal((cfg.n_periods, cfg.n_assets, 2))
    sv = np.sqrt(1 - cfg.predictor_persistence**2)
    v = sv * g[:, :, 0]
    u = cfg.return_volatility * (
        cfg.innovation_correlation * g[:, :, 0]
        + np.sqrt(1 - cfg.innovation_correlation**2) * g[:, :, 1]
    )
    returns = np.empty((cfg.n_periods, cfg.n_assets))
    previous = pre[:, 0]
    for t in range(cfg.n_periods):
        returns[t] = cfg.mean_return + cfg.signal_coefficient * previous + u[t]
        current = cfg.predictor_persistence * previous + v[t]
        signals[t, :, 0] = current
        previous = current
    return SyntheticMarket(
        "correlated_predictive",
        GENERATOR_VERSION,
        seed,
        returns,
        signals,
        ground_truth={
            "conditional_mean": "mu+beta*signals[t,:,0]",
            "conditional_variance": cfg.return_volatility**2,
            "true_predictive_coefficient": cfg.signal_coefficient,
            "predictive_ic": cfg.signal_coefficient
            / np.sqrt(cfg.signal_coefficient**2 + cfg.return_volatility**2),
            "predictor_innovation_std": float(sv),
            "innovation_correlation": cfg.innovation_correlation,
            "bias_link_lambda": float(cfg.innovation_correlation * cfg.return_volatility / sv),
            "null_mean_under_F_t": cfg.mean_return == 0 and cfg.signal_coefficient == 0,
            "bias_truth": (
                "E(beta_hat-beta)=lambda*E(phi_hat-phi) for intercept OLS; not a predictive effect"
            ),
        },
        oracle_state={"predictor_innovations": v, "return_innovations": u},
    )
