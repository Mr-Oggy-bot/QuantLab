"""Benchmark strategies. Each maps a StrategyView (F_t only) to long-only target weights."""

from __future__ import annotations

import numpy as np

from quantlab.backtest.contracts import StrategyView


def normalize_long_only(raw: np.ndarray) -> np.ndarray:
    """Clip at zero and scale to sum one; all-nonpositive input means all cash."""
    x = np.clip(np.asarray(raw, dtype=np.float64), 0.0, None)
    total = x.sum()
    return np.zeros_like(x) if total <= 0 else x / total


class CashOnly:
    name = "cash_only"

    def target_weights(self, view: StrategyView) -> np.ndarray:
        return np.zeros(view.close.shape[1])


class BuyAndHold:
    """Buy the given weights at the first decision, then never trade again."""

    name = "buy_and_hold"

    def __init__(self, weights) -> None:
        self.weights = np.asarray(weights, dtype=np.float64)
        self._done = False

    def target_weights(self, view: StrategyView) -> np.ndarray | None:
        if self._done:
            return None
        self._done = True
        return self.weights


class ConstantWeights:
    """Rebalance to fixed weights at every decision."""

    name = "constant_weights"

    def __init__(self, weights) -> None:
        self.weights = np.asarray(weights, dtype=np.float64)

    def target_weights(self, view: StrategyView) -> np.ndarray:
        return self.weights


class EqualWeight:
    name = "equal_weight"

    def target_weights(self, view: StrategyView) -> np.ndarray:
        return normalize_long_only(view.tradable[-1].astype(float))


class SignalTilt:
    """Weights proportional to the positive part of one feature at the decision close."""

    name = "signal_tilt"

    def __init__(self, feature_index: int = 0) -> None:
        self.k = feature_index

    def target_weights(self, view: StrategyView) -> np.ndarray:
        return normalize_long_only(view.features[-1, :, self.k] * view.tradable[-1])


class ReturnMomentum:
    """Weights proportional to the positive part of the latest total return."""

    name = "return_momentum"

    def target_weights(self, view: StrategyView) -> np.ndarray:
        r = view.total_returns[-1]
        return normalize_long_only(np.where(np.isfinite(r), r, 0.0) * view.tradable[-1])


class ScheduleStrategy:
    """Exogenous target schedule (T,N); a NaN row means 'no order' at that decision."""

    name = "schedule"

    def __init__(self, schedule) -> None:
        self.schedule = np.asarray(schedule, dtype=np.float64)

    def target_weights(self, view: StrategyView) -> np.ndarray | None:
        row = self.schedule[view.t]
        return None if np.isnan(row).any() else row
