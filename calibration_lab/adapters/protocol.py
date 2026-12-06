"""Engine protocol: the minimal surface the calibration lab compares against."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Protocol, runtime_checkable

import numpy as np


@dataclass(frozen=True)
class EngineResult:
    """One family test. Arrays are length k (frozen hypotheses, oriented scores)."""

    theta: np.ndarray
    t: np.ndarray  # NaN where abstained
    marginal_p: np.ndarray  # NaN where abstained
    adjusted_p: np.ndarray  # family-wise adjusted (stepdown) p-values, NaN where abstained
    rejected: np.ndarray  # bool
    abstained: np.ndarray  # bool
    tstar: np.ndarray | None = None  # (B, k) centred draws if the engine exposes them
    lower_bounds: np.ndarray | None = None
    reasons: dict = field(default_factory=dict)  # abstention / failure reasons by index


@runtime_checkable
class Engine(Protocol):
    name: str
    supports_external_indices: bool
    studentize_modes: tuple[str, ...]

    def run(
        self,
        oriented: np.ndarray,
        *,
        alpha: float,
        studentize: str,
        indices: np.ndarray | None = None,
        draws: int | None = None,
        block: float | None = None,
        seed: int | None = None,
    ) -> EngineResult:
        """Test H0_j: E[oriented[:, j]] <= 0 for every column, controlling FWER at alpha."""
        ...
