"""Observable-only transport. The research boundary accepts this exact schema."""

from dataclasses import dataclass

import numpy as np


def immutable_array(a):
    a = np.ascontiguousarray(a)
    return np.frombuffer(a.tobytes(), dtype=a.dtype).reshape(a.shape)


@dataclass(frozen=True, slots=True)
class Observations:
    returns: np.ndarray
    signals: np.ndarray
    return_available: np.ndarray
    signal_available: np.ndarray

    def __post_init__(self):
        r, s = np.asarray(self.returns), np.asarray(self.signals)
        if r.ndim != 2 or s.ndim != 3 or r.shape != s.shape[:2]:
            raise ValueError("observable dimensions must be (T,N) and (T,N,K)")
        expected = np.arange(len(r))
        if not np.array_equal(self.return_available, expected):
            raise ValueError("return availability must equal realization timestamp")
        if not np.array_equal(self.signal_available, expected):
            raise ValueError("signal availability must equal decision timestamp")
        if not np.isfinite(r).all() or not np.isfinite(s).all():
            raise ValueError("observables must be finite")
        for name in self.__slots__:
            object.__setattr__(self, name, immutable_array(getattr(self, name)))

    def predictive_pairs(self, k):
        if not 0 <= k < self.signals.shape[2]:
            raise IndexError("signal index outside observable schema")
        return self.signals[:-1, :, k], self.returns[1:]

    def signal_successors(self, k):
        """Availability-aligned (signal_t,signal_(t+1)) for oracle AR diagnostics."""
        if not 0 <= k < self.signals.shape[2]:
            raise IndexError("signal index outside schema")
        return self.signals[:-1, :, k], self.signals[1:, :, k]
