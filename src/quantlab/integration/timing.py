"""Close-to-close prediction and execution interval contract."""

from dataclasses import dataclass
from datetime import datetime

from quantlab.backtest.contracts import ExecutionConfig


@dataclass(frozen=True, slots=True)
class PredictionWindow:
    decision: datetime
    label_start: datetime | None
    label_end: datetime | None
    execution: datetime | None
    classification: str


def require_execution_horizon(horizon: int, config: ExecutionConfig) -> str:
    """The label is a single close-to-close interval ending h sessions after origin."""
    if config.timing != "close" or horizon != config.delay + 1:
        raise ValueError("forecast interval does not match the configured execution horizon")
    return "idealized_same_close" if config.delay == 0 else "delayed_close_simulation"


def prediction_window(sessions, period, horizon, config):
    classification = require_execution_horizon(horizon, config)
    fill = config.fill_period(period)
    start = sessions[fill].closes if fill < len(sessions) else None
    end = sessions[fill + 1].closes if fill + 1 < len(sessions) else None
    return PredictionWindow(sessions[period].closes, start, end, start, classification)
