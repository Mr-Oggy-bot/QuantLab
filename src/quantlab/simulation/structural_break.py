"""Controlled factor-parameter breaks and causal mixtures of innovation laws."""

import numpy as np

from quantlab.reproducibility.config import StructuralBreakConfig
from quantlab.simulation.base import SyntheticMarket, draw_ar1_signals

GENERATOR_VERSION = "1.0.0"


def generate_structural_break(cfg: StructuralBreakConfig, seed: int) -> SyntheticMarket:
    rng = [np.random.Generator(np.random.PCG64(c)) for c in np.random.SeedSequence(seed).spawn(5)]
    signals, pre = draw_ar1_signals(
        rng[0], rng[1], cfg.n_periods, cfg.n_assets, cfg.n_signals, cfg.signal_persistence
    )
    phases = [cfg.initial, *[event.target for event in cfg.breaks]]
    arrays = [
        tuple(
            np.asarray(getattr(p, name))
            for name in (
                "loadings",
                "factor_covariance",
                "idiosyncratic_volatility",
                "means",
                "signal_coefficients",
            )
        )
        for p in phases
    ]
    q = len(cfg.initial.factor_covariance)
    n = cfg.n_assets
    tlen = cfg.n_periods
    z = rng[2].standard_normal((tlen, q + n))
    law_uniform = rng[4].random(tlen)
    means = np.empty((tlen, n))
    coeff = np.empty((tlen, n))
    covariance = np.empty((tlen, n, n))
    fourth_multiplier = np.empty(tlen)
    law_kind = np.zeros(tlen, dtype=np.int64)
    df_path = np.full(tlen, 6.0)
    groups = {}
    cache = {}
    current = 0
    event_index = 0
    for t in range(tlen):
        left = right = current
        weight = 0.0
        if event_index < len(cfg.breaks) and t >= cfg.breaks[event_index].at:
            event = cfg.breaks[event_index]
            right = event_index + 1
            weight = (
                1.0
                if event.transition_periods == 0
                else (t - event.at + 1) / event.transition_periods
            )
            weight = min(1.0, weight)
            if weight == 1.0:
                current = right
                event_index += 1
        key = (left, right, weight)
        if key not in cache:
            a, b = arrays[left], arrays[right]
            B, Q, d, mu, c = [(1 - weight) * x + weight * y for x, y in zip(a, b, strict=True)]
            sigma = B @ Q @ B.T + np.diag(d * d)
            cache[key] = (B, np.linalg.cholesky(Q), d, mu, c, sigma)
        B, L, d, mu, c, sigma = cache[key]
        means[t] = mu
        coeff[t] = c
        covariance[t] = sigma
        groups.setdefault(key, []).append(t)
        law_phase = right if law_uniform[t] < weight else left
        law = phases[law_phase]
        if law.innovation == "student_t":
            law_kind[t] = 1
            df_path[t] = law.student_t_df

        def kurtosis_multiplier(p):
            return (
                1.0 if p.innovation == "gaussian" else (p.student_t_df - 2) / (p.student_t_df - 4)
            )

        fourth_multiplier[t] = (1 - weight) * kurtosis_multiplier(
            phases[left]
        ) + weight * kurtosis_multiplier(phases[right])
    residual = np.empty((tlen, n))
    for key, indices in groups.items():
        B, L, d, _, _, _ = cache[key]
        selected = np.asarray(indices)
        factors = np.einsum("ti,ji->tj", z[selected, :q], L, optimize=False)
        residual[selected] = (
            np.einsum("ti,ji->tj", factors, B, optimize=False) + z[selected, q:] * d
        )
    mixing = rng[3].chisquare(df_path)
    scale = np.where(law_kind == 1, np.sqrt((df_path - 2) / mixing), 1.0)
    residual *= scale[:, None]
    lagged = np.empty((tlen, n))
    lagged[0] = pre[:, 0]
    lagged[1:] = signals[:-1, :, 0]
    returns = means + residual + coeff * lagged
    if not np.isfinite(returns).all():
        raise FloatingPointError("nonfinite break returns")
    return SyntheticMarket(
        "structural_break",
        GENERATOR_VERSION,
        seed,
        returns,
        signals,
        ground_truth={
            "conditional_mean": "mu[t+1]+C[t+1]*signals[t,:,0]",
            "conditional_covariance": "B[t+1] Q[t+1] B[t+1]' + diag(d[t+1]^2)",
            "hidden_breakpoints": [event.at for event in cfg.breaks],
            "transition_periods": [event.transition_periods for event in cfg.breaks],
            "distribution_transition": (
                "independent period-wise source/target mixture; each component unit variance"
            ),
            "parameter_interpolation": (
                "linear B,Q,d,mu,C; covariance derived, not linearly interpolated"
            ),
            "rng_implementation": (
                "numpy.random.Generator(PCG64); SeedSequence.spawn(5); structural_break.py roles"
            ),
        },
        oracle_state={
            "mean_path": means,
            "signal_coefficients": coeff,
            "conditional_covariance": covariance,
            "fourth_multiplier": fourth_multiplier,
            "innovation_family": law_kind,
        },
    )
