"""Synthetic market generators (M0: null market and planted-signal market)."""

from quantlab.reproducibility.config import (
    BootstrapMarketConfig,
    CorrelatedPredictiveConfig,
    CostLiquidityConfig,
    FactorMarketConfig,
    GarchMarketConfig,
    NullMarketConfig,
    PlantedSignalConfig,
    RegimeMarketConfig,
    StochasticVolatilityConfig,
    StructuralBreakConfig,
)
from quantlab.simulation.base import SyntheticMarket
from quantlab.simulation.bootstrap_market import generate_bootstrap_market
from quantlab.simulation.correlated_predictive import generate_correlated_predictive
from quantlab.simulation.cost_liquidity import generate_cost_liquidity
from quantlab.simulation.factor_market import generate_factor_market
from quantlab.simulation.garch_market import generate_garch_market
from quantlab.simulation.null_market import generate_null_market
from quantlab.simulation.planted_signal import generate_planted_signal_market
from quantlab.simulation.regime_market import generate_regime_market
from quantlab.simulation.stochastic_volatility import generate_stochastic_volatility
from quantlab.simulation.structural_break import generate_structural_break

REGISTRY_VERSION = "1.7.0"
GENERATOR_VERSIONS = {
    "cost_liquidity": "1.0.0",
    "bootstrap_market": "1.0.0",
    "correlated_predictive": "1.0.0",
    "structural_break": "1.0.0",
    "regime_market": "1.0.0",
    "stochastic_volatility": "1.0.0",
    "garch_market": "1.0.0",
    "null_market": "0.1.0",
    "planted_signal": "0.1.0",
    "factor_market": "1.0.0",
}

REGISTRY = {
    "cost_liquidity": generate_cost_liquidity,
    "bootstrap_market": generate_bootstrap_market,
    "correlated_predictive": generate_correlated_predictive,
    "structural_break": generate_structural_break,
    "regime_market": generate_regime_market,
    "stochastic_volatility": generate_stochastic_volatility,
    "garch_market": generate_garch_market,
    "factor_market": generate_factor_market,
    "null_market": generate_null_market,
    "planted_signal": generate_planted_signal_market,
}


def generate(
    cfg: NullMarketConfig
    | PlantedSignalConfig
    | FactorMarketConfig
    | GarchMarketConfig
    | StochasticVolatilityConfig
    | RegimeMarketConfig
    | StructuralBreakConfig
    | CorrelatedPredictiveConfig
    | BootstrapMarketConfig
    | CostLiquidityConfig,
    seed: int,
) -> SyntheticMarket:
    """Dispatch on ``cfg.generator`` through the registry."""
    return REGISTRY[cfg.generator](cfg, seed)  # type: ignore[operator]


__all__ = [
    "REGISTRY",
    "SyntheticMarket",
    "generate",
    "generate_null_market",
    "generate_planted_signal_market",
]
