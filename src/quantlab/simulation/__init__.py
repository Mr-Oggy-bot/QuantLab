"""Synthetic market generators (M0: null market and planted-signal market)."""

from quantlab.reproducibility.config import NullMarketConfig, PlantedSignalConfig
from quantlab.simulation.base import SyntheticMarket
from quantlab.simulation.null_market import generate_null_market
from quantlab.simulation.planted_signal import generate_planted_signal_market

REGISTRY = {
    "null_market": generate_null_market,
    "planted_signal": generate_planted_signal_market,
}


def generate(cfg: NullMarketConfig | PlantedSignalConfig, seed: int) -> SyntheticMarket:
    """Dispatch on ``cfg.generator`` through the registry."""
    return REGISTRY[cfg.generator](cfg, seed)  # type: ignore[operator]


__all__ = [
    "REGISTRY",
    "SyntheticMarket",
    "generate",
    "generate_null_market",
    "generate_planted_signal_market",
]
