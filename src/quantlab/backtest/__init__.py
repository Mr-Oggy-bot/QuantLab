"""M3 portfolio accounting, execution simulation and event-driven backtesting.

Spec: docs/M3_EXECUTION_SPECIFICATION.md. Contract: docs/contracts/EXECUTION_CONTRACT_V1.md.
"""

from quantlab.backtest.accounting import AccountingError, reconcile
from quantlab.backtest.contracts import (
    ENGINE_VERSION,
    BacktestResult,
    ExecutionConditions,
    ExecutionConfig,
    InfeasibleAllocation,
    MarketPanel,
    StrategyView,
)
from quantlab.backtest.engine import BacktestEngine

__all__ = [
    "ENGINE_VERSION",
    "AccountingError",
    "BacktestEngine",
    "BacktestResult",
    "ExecutionConditions",
    "ExecutionConfig",
    "InfeasibleAllocation",
    "MarketPanel",
    "StrategyView",
    "reconcile",
]
