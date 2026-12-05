"""Compatibility adapters: M1 synthetic markets → MarketPanel + ExecutionConditions.

The strategy-visible panel is built only from the M1 observable export
(``export_observations``), never from ``ground_truth`` or ``oracle_state``. Execution
conditions are environment-side; for ``cost_liquidity`` they are the M1.8 quote paths,
which are ex-post execution inputs, not research features (D-042).
M1 generators are not modified.
"""

from __future__ import annotations

import math

import numpy as np

from quantlab.backtest.contracts import ExecutionConditions, MarketPanel
from quantlab.evaluation.oracle import export_observations
from quantlab.simulation.base import SyntheticMarket


def panel_from_synthetic(market: SyntheticMarket, initial_price: float = 100.0) -> MarketPanel:
    """Total-return prices P_t = P_{-1} prod_{u<=t}(1+r_u); cash earns exactly zero."""
    if not (math.isfinite(initial_price) and initial_price > 0):
        raise ValueError("initial_price must be finite and positive")
    obs = export_observations(market)
    r = np.asarray(obs.returns, dtype=np.float64)
    if np.any(r <= -1.0):
        raise ValueError("synthetic return <= -1 would make a price nonpositive")
    close = initial_price * np.cumprod(1.0 + r, axis=0)
    n = r.shape[1]
    return MarketPanel(
        close=close,
        features=np.asarray(obs.signals),
        reference_close=np.full(n, initial_price),
        open=None,
        instrument_ids=tuple(f"syn_{i}" for i in range(n)),
        feature_names=tuple(f"signal_{k}" for k in range(obs.signals.shape[2])),
        provenance={
            "source": f"{market.generator}@{market.generator_version}",
            "seed": str(market.seed),
            "returns_sha256": market.content_hashes()["returns"],
            "signals_sha256": market.content_hashes()["signals"],
            "price_construction": "total-return index from M1 excess returns; cash rate 0",
            "vintage_policy": "synthetic",
        },
    )


def conditions_from_cost_liquidity(market: SyntheticMarket) -> ExecutionConditions:
    """Map M1.8 quote paths: full_spread/2 → half_spread_rate (applied in the fill price)."""
    if market.generator != "cost_liquidity":
        raise ValueError("cost_liquidity market required")
    s = market.oracle_state
    shape = s["full_spread"].shape
    return ExecutionConditions(
        fixed_fee=s["fixed_fee_currency"],
        proportional_rate=s["proportional_rate"],
        half_spread_rate=s["full_spread"] / 2.0,
        volatility_rate=s["volatility_rate"],
        impact_coefficient=np.zeros(shape),
        liquidity_notional=np.full(shape, math.inf),
        provenance={
            "source": f"cost_liquidity@{market.generator_version} quote paths",
            "status": "controlled synthetic assumption; not empirical impact",
        },
    )
