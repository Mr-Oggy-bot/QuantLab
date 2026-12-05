"""A narrow, timestamp-checked feature boundary; no simulator imports."""

import numpy as np

from quantlab.observations import Observations


def feature_target(data: Observations, signal_index: int):
    if type(data) is not Observations:
        raise TypeError("research requires exact observable-only contract")
    # Revalidate stamps: even a forged object must not bypass availability checks.
    expected = np.arange(len(data.returns))
    if not (
        np.array_equal(data.signal_available, expected)
        and np.array_equal(data.return_available, expected)
    ):
        raise ValueError("misaligned availability timestamps")
    return data.predictive_pairs(signal_index)
