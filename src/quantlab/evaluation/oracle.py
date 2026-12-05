"""One-way export of market observations; oracle state stays evaluation-only."""

import numpy as np

from quantlab.observations import Observations


def export_observations(market):
    times = np.arange(market.n_periods)
    return Observations(market.returns, market.signals, times, times)
