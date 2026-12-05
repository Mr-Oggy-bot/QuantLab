"""Hidden Markov return regimes; state and regime age remain oracle-only."""

import numpy as np

from quantlab.reproducibility.config import RegimeMarketConfig
from quantlab.simulation.base import SyntheticMarket, draw_ar1_signals, spawn_generators

GENERATOR_VERSION = "1.0.0"


def generate_regime_market(cfg: RegimeMarketConfig, seed: int) -> SyntheticMarket:
    rng = spawn_generators(seed)
    p = np.array(cfg.transition)
    p = p / p.sum(axis=1, keepdims=True)
    initial = np.array(cfg.initial_probabilities)
    initial = initial / initial.sum()
    k = len(p)
    states = np.empty(cfg.n_periods, dtype=np.int64)
    age = np.zeros(cfg.n_periods, dtype=np.int64)
    uniform = rng[3].random(cfg.n_periods)
    states[0] = min(k - 1, int(np.searchsorted(np.cumsum(initial), uniform[0], side="right")))
    for t in range(1, cfg.n_periods):
        states[t] = min(
            k - 1, int(np.searchsorted(np.cumsum(p[states[t - 1]]), uniform[t], side="right"))
        )
        age[t] = age[t - 1] + 1 if states[t] == states[t - 1] else 0
    signals, _ = draw_ar1_signals(
        rng[0], rng[1], cfg.n_periods, cfg.n_assets, cfg.n_signals, cfg.signal_persistence
    )
    z = rng[2].standard_normal((cfg.n_periods, cfg.n_assets))
    returns = np.empty_like(z)
    covariance = np.asarray(cfg.regime_covariances)
    means = np.asarray(cfg.regime_means)
    coeff = np.asarray(cfg.signal_coefficients)
    for j in range(k):
        mask = states == j
        returns[mask] = means[j] + np.einsum(
            "ti,ji->tj", z[mask], np.linalg.cholesky(covariance[j]), optimize=False
        )
    effective = coeff[states] * cfg.signal_decay ** age[:, None]
    returns[1:] += effective[1:] * signals[:-1, :, 0]
    if not np.isfinite(returns).all():
        raise FloatingPointError("nonfinite regime returns")
    system = np.vstack([p.T - np.eye(k), np.ones((1, k))])
    target = np.r_[np.zeros(k), 1.0]
    stationary = None
    slope = None
    if np.linalg.matrix_rank(system) == k:
        pi = np.linalg.lstsq(system, target, rcond=None)[0]
        if np.max(np.abs(pi @ p - pi)) < 1e-12 and np.min(pi) >= -1e-12:
            pi = np.maximum(pi, 0)
            pi /= pi.sum()
            stationary = pi.tolist()
            attenuation = (
                np.ones(k)
                if cfg.signal_decay == 1
                else (1 - np.diag(p)) / (1 - cfg.signal_decay * np.diag(p))
            )
            slope = (pi @ (coeff * attenuation[:, None])).tolist()
    return SyntheticMarket(
        "regime_market",
        GENERATOR_VERSION,
        seed,
        returns,
        signals,
        ground_truth={
            "effective_transition_matrix": p.tolist(),
            "stationary_distribution": stationary,
            "stationary_distribution_status": "unique_analytical"
            if stationary is not None
            else "unresolved_nonunique",
            "expected_regime_duration": [
                float(1 / (1 - p[j, j])) if p[j, j] < 1 else None for j in range(k)
            ],
            "stationary_limit_marginal_signal_slope": slope,
            "expected_duration_status": [
                "finite_analytical" if p[j, j] < 1 else "infinite_analytical" for j in range(k)
            ],
            "signal_decay": cfg.signal_decay,
            "oracle_conditional_mean": "sum_j P[state_t,j]*(mu_j+C_j*decay^next_age*s_t)",
            "observable_conditional_mean": (
                "posterior-weighted state/age expectation; "
                "forward filter implemented for decay=1 only"
            ),
            "observable_conditional_variance": (
                "mixture variance under filtered state/age probabilities"
            ),
            "initial_age": 0,
            "signal_coefficients": coeff.tolist(),
        },
        oracle_state={"regimes": states, "regime_age": age, "effective_coefficients": effective},
    )
