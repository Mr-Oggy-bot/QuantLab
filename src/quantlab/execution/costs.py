"""Currency-valued costs for explicit notional-change orders and fill timestamps."""

from dataclasses import dataclass

import numpy as np

from quantlab.observations import immutable_array


@dataclass(frozen=True, slots=True)
class CostConditions:
    available_times: np.ndarray
    fixed_fee_currency: np.ndarray
    proportional_rate: np.ndarray
    full_spread: np.ndarray
    volatility_rate: np.ndarray
    delay: int = 0

    def __post_init__(self):
        shape = np.asarray(self.full_spread).shape
        if (
            len(shape) != 2
            or not np.array_equal(self.available_times, np.arange(shape[0]))
            or self.delay < 0
        ):
            raise ValueError("cost availability/dimensions invalid")
        for name in ("fixed_fee_currency", "proportional_rate", "full_spread", "volatility_rate"):
            a = np.asarray(getattr(self, name))
            if a.shape != shape or not np.isfinite(a).all() or np.any(a < 0):
                raise ValueError("cost inputs must be finite nonnegative (T,N)")
            object.__setattr__(self, name, immutable_array(a))
        object.__setattr__(
            self, "available_times", immutable_array(np.asarray(self.available_times))
        )

    def quote_at(self, timestamp, *, as_of):
        if timestamp > as_of:
            raise ValueError("future execution quote unavailable at decision timestamp")
        index = np.searchsorted(self.available_times, timestamp)
        if index == len(self.available_times) or self.available_times[index] != timestamp:
            raise ValueError("quote timestamp outside conditions")
        return {
            name: getattr(self, name)[index]
            for name in (
                "fixed_fee_currency",
                "proportional_rate",
                "full_spread",
                "volatility_rate",
            )
        }


@dataclass(frozen=True, slots=True)
class CostReceipt:
    fill_times: np.ndarray
    first_return_available_at: np.ndarray
    fixed_currency: np.ndarray
    proportional_currency: np.ndarray
    spread_currency: np.ndarray
    volatility_currency: np.ndarray
    total_currency: np.ndarray


def cost_for_orders(conditions: CostConditions, decision_times, notional_changes):
    if type(conditions) is not CostConditions:
        raise TypeError("explicit cost contract required")
    decisions = np.asarray(decision_times)
    changes = np.asarray(notional_changes, dtype=float)
    if (
        decisions.ndim != 1
        or decisions.dtype.kind not in "iu"
        or changes.shape != (len(decisions), conditions.full_spread.shape[1])
        or not np.isfinite(changes).all()
        or np.any(decisions < 0)
        or np.any(decisions >= len(conditions.available_times))
    ):
        raise ValueError("invalid order batch")
    fill = decisions + conditions.delay
    index = np.searchsorted(conditions.available_times, fill)
    if np.any(index >= len(conditions.available_times)) or not np.array_equal(
        conditions.available_times[index], fill
    ):
        raise ValueError("fill outside available execution conditions")
    absolute = np.abs(changes)
    fixed = conditions.fixed_fee_currency[index] * (absolute > 0)
    proportional = absolute * conditions.proportional_rate[index]
    spread = absolute * conditions.full_spread[index] / 2
    volatility = absolute * conditions.volatility_rate[index]
    total = fixed + proportional + spread + volatility
    if not np.isfinite(total).all() or np.any(total < 0):
        raise ValueError("nonnegative finite currency accounting violated")
    return CostReceipt(
        immutable_array(fill),
        immutable_array(fill + 1),
        *[immutable_array(a) for a in (fixed, proportional, spread, volatility, total)],
    )
