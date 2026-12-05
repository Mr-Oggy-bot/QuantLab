"""Shared test helpers.

Statistical-test policy (see docs/ACCEPTANCE_CRITERIA.md §M0):
* Every stochastic assertion uses a fixed seed, so the suite is deterministic.
* Tolerances are set from the known sampling distribution at >= 4.5 standard errors
  (two-sided per-assertion false-alarm probability < 1e-5 under a correct generator),
  or, for calibration tests, at binomial bounds stated in the test.
* Oracles are independent of generator code: scipy.stats, closed-form results
  derived in MATHEMATICAL_SPECIFICATION.md, or direct algebra on the arrays.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from quantlab.reproducibility.config import NullMarketConfig, PlantedSignalConfig

REPO_ROOT = Path(__file__).resolve().parents[1]


def null_cfg(**kw) -> NullMarketConfig:
    base = dict(
        n_periods=500,
        n_assets=5,
        n_signals=3,
        mean_return=0.0,
        volatility=0.01,
        cross_correlation=0.0,
        signal_persistence=0.0,
    )
    base.update(kw)
    return NullMarketConfig(**base)


def planted_cfg(**kw) -> PlantedSignalConfig:
    base = dict(
        n_periods=500,
        n_assets=5,
        n_signals=3,
        mean_return=0.0,
        volatility=0.01,
        cross_correlation=0.0,
        signal_persistence=0.0,
        signal_ic=0.1,
        planted_signal_index=0,
    )
    base.update(kw)
    return PlantedSignalConfig(**base)


@pytest.fixture
def repo_root() -> Path:
    return REPO_ROOT
