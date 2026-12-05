"""Typed, validated experiment configuration.

Configurations are written as TOML files under ``configs/`` and parsed into frozen
pydantic models. Unknown keys are rejected (``extra="forbid"``) so that a typo can
never silently fall back to a default value.

The canonical JSON form of a configuration (sorted keys, no whitespace) is hashed
with SHA-256; that hash identifies the configuration in every manifest.
"""

from __future__ import annotations

import hashlib
import json
import tomllib
from pathlib import Path
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

MAX_SEED = 2**63 - 1


class _Frozen(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class _MarketBase(_Frozen):
    """Parameters shared by all M0 synthetic markets (homogeneous assets)."""

    n_periods: int = Field(ge=10, le=1_000_000, description="T: number of periods")
    n_assets: int = Field(ge=1, le=5_000, description="N: number of assets")
    n_signals: int = Field(ge=1, le=1_000, description="K: number of candidate signals")
    mean_return: float = Field(default=0.0, description="mu: per-period mean return")
    volatility: float = Field(gt=0.0, le=1.0, description="sigma: per-period return std")
    cross_correlation: float = Field(
        default=0.0, ge=0.0, lt=1.0, description="c: constant pairwise innovation correlation"
    )
    signal_persistence: float = Field(
        default=0.0, ge=0.0, lt=1.0, description="phi: AR(1) coefficient of every signal"
    )
    innovation: Literal["gaussian", "student_t"] = "gaussian"
    student_t_df: float | None = Field(
        default=None, description="nu: degrees of freedom; required (>4) iff innovation=student_t"
    )

    @model_validator(mode="after")
    def _check_innovation(self) -> _MarketBase:
        if self.innovation == "student_t":
            if self.student_t_df is None or not self.student_t_df > 4.0:
                raise ValueError("student_t innovations require student_t_df > 4 (finite kurtosis)")
        elif self.student_t_df is not None:
            raise ValueError("student_t_df must be omitted for gaussian innovations")
        # Memory guard: the signal tensor is T*N*K float64 values.
        if self.n_periods * self.n_assets * self.n_signals > 250_000_000:
            raise ValueError("T*N*K exceeds 2.5e8 (~2 GB of float64); refuse on a 16 GB machine")
        return self


class NullMarketConfig(_MarketBase):
    generator: Literal["null_market"] = "null_market"


class PlantedSignalConfig(_MarketBase):
    generator: Literal["planted_signal"] = "planted_signal"
    signal_ic: float = Field(
        gt=-1.0, lt=1.0, description="rho: population Corr(s_{t,i,k*}, r_{t+1,i})"
    )
    planted_signal_index: int = Field(default=0, ge=0, description="k*: index of planted signal")

    @model_validator(mode="after")
    def _check_index(self) -> PlantedSignalConfig:
        if self.planted_signal_index >= self.n_signals:
            raise ValueError("planted_signal_index must be < n_signals")
        return self


class FactorMarketConfig(_Frozen):
    generator: Literal["factor_market"] = "factor_market"
    n_periods: int = Field(ge=10, le=1_000_000)
    n_assets: int = Field(ge=1, le=5_000)
    n_signals: int = Field(ge=1, le=1_000)
    loadings: tuple[tuple[float, ...], ...]
    factor_covariance: tuple[tuple[float, ...], ...]
    idiosyncratic_volatility: tuple[float, ...]
    means: tuple[float, ...]
    signal_coefficients: tuple[float, ...]
    signal_persistence: float = Field(default=0, ge=0, lt=1)
    innovation: Literal["gaussian", "student_t"] = "gaussian"
    student_t_df: float | None = None

    @model_validator(mode="after")
    def validate_factor(self):
        import numpy as np

        b = np.asarray(self.loadings)
        q = np.asarray(self.factor_covariance)
        if b.ndim != 2 or b.shape[0] != self.n_assets or not 1 <= b.shape[1] <= 32:
            raise ValueError("loadings must be N by q, 1<=q<=32")
        if q.shape != (b.shape[1], b.shape[1]) or not np.isfinite(q).all():
            raise ValueError("factor covariance shape/values invalid")
        if not np.array_equal(q, q.T) or np.linalg.eigvalsh(q).min() <= 0:
            raise ValueError("factor covariance must be symmetric positive definite")
        for v in (self.idiosyncratic_volatility, self.means, self.signal_coefficients):
            if len(v) != self.n_assets or not np.isfinite(v).all():
                raise ValueError("asset parameter dimensions/values invalid")
        if not np.isfinite(b).all() or min(self.idiosyncratic_volatility) <= 0:
            raise ValueError("loadings finite and idiosyncratic volatility positive required")
        if self.innovation == "student_t":
            if (
                self.student_t_df is None
                or not np.isfinite(self.student_t_df)
                or self.student_t_df <= 4
            ):
                raise ValueError("Student innovations require finite df>4")
        elif self.student_t_df is not None:
            raise ValueError("df must be omitted for Gaussian innovations")
        estimated = (
            self.n_periods
            * (4 * self.n_assets * self.n_signals + 6 * self.n_assets + 2 * b.shape[1])
            * 8
        )
        if estimated > 2_000_000_000:
            raise ValueError("estimated working arrays exceed 2GB memory guard")
        return self


class GarchMarketConfig(_Frozen):
    generator: Literal["garch_market"] = "garch_market"
    n_periods: int = Field(ge=10, le=1_000_000)
    n_assets: int = Field(ge=1, le=5000)
    n_signals: int = Field(ge=1, le=1000)
    omega: float = Field(gt=0, allow_inf_nan=False)
    alpha: float = Field(ge=0, lt=1, allow_inf_nan=False)
    beta: float = Field(ge=0, lt=1, allow_inf_nan=False)
    mean_return: float = Field(default=0, allow_inf_nan=False)
    signal_coefficient: float = Field(default=0, allow_inf_nan=False)
    signal_persistence: float = Field(default=0, ge=0, lt=1)
    cross_correlation: float = Field(default=0, ge=0, lt=1)
    innovation: Literal["gaussian", "student_t"] = "gaussian"
    student_t_df: float | None = None

    @model_validator(mode="after")
    def validate_garch(self):
        if self.alpha + self.beta >= 1:
            raise ValueError("GARCH covariance stationarity requires alpha+beta<1")
        if self.innovation == "student_t":
            import math

            if (
                self.student_t_df is None
                or not math.isfinite(self.student_t_df)
                or self.student_t_df <= 4
            ):
                raise ValueError("Student innovations require finite df>4")
        elif self.student_t_df is not None:
            raise ValueError("df omitted for Gaussian")
        if self.n_periods * self.n_assets * (4 * self.n_signals + 10) * 8 > 2_000_000_000:
            raise ValueError("GARCH working arrays exceed 2GB memory guard")
        return self


class StochasticVolatilityConfig(_Frozen):
    generator: Literal["stochastic_volatility"] = "stochastic_volatility"
    n_periods: int = Field(ge=10, le=1_000_000)
    n_assets: int = Field(ge=1, le=5000)
    n_signals: int = Field(ge=1, le=1000)
    mean_log_variance: float = Field(allow_inf_nan=False)
    persistence: float = Field(ge=0, lt=1)
    volatility_of_volatility: float = Field(ge=0, allow_inf_nan=False)
    leverage: float = Field(default=0, ge=-1, le=1)
    mean_return: float = Field(default=0, allow_inf_nan=False)
    signal_coefficient: float = Field(default=0, allow_inf_nan=False)
    signal_persistence: float = Field(default=0, ge=0, lt=1)
    innovation: Literal["gaussian", "student_t"] = "gaussian"
    student_t_df: float | None = None

    @model_validator(mode="after")
    def validate_sv(self):
        import math

        v = self.volatility_of_volatility**2 / (1 - self.persistence**2)
        if not math.isfinite(v) or abs(self.mean_log_variance) + 12 * math.sqrt(v) > 600:
            raise ValueError("stationary log-variance envelope exceeds numeric guard")
        if self.innovation == "student_t":
            if (
                self.student_t_df is None
                or not math.isfinite(self.student_t_df)
                or self.student_t_df <= 4
            ):
                raise ValueError("Student innovations require finite df>4")
        elif self.student_t_df is not None:
            raise ValueError("df omitted for Gaussian")
        if self.n_periods * self.n_assets * (4 * self.n_signals + 12) * 8 > 2_000_000_000:
            raise ValueError("SV working arrays exceed 2GB memory guard")
        return self


class RegimeMarketConfig(_Frozen):
    generator: Literal["regime_market"] = "regime_market"
    n_periods: int = Field(ge=10, le=1_000_000)
    n_assets: int = Field(ge=1, le=500)
    n_signals: int = Field(ge=1, le=1000)
    transition: tuple[tuple[float, ...], ...]
    initial_probabilities: tuple[float, ...]
    regime_means: tuple[tuple[float, ...], ...]
    regime_covariances: tuple[tuple[tuple[float, ...], ...], ...]
    signal_coefficients: tuple[tuple[float, ...], ...]
    signal_decay: float = Field(default=1, ge=0, le=1)
    signal_persistence: float = Field(default=0, ge=0, lt=1)

    @model_validator(mode="after")
    def validate_regime(self):
        import numpy as np

        p = np.asarray(self.transition)
        k = len(self.transition)
        n = self.n_assets
        if p.shape != (k, k) or not 1 <= k <= 8 or not np.isfinite(p).all() or np.any(p < 0):
            raise ValueError("transition must be finite nonnegative square, 1<=states<=8")
        if not np.allclose(p.sum(axis=1), 1, rtol=0, atol=1e-12):
            raise ValueError("transition rows must sum to one")
        initial = np.asarray(self.initial_probabilities)
        if (
            initial.shape != (k,)
            or not np.isfinite(initial).all()
            or np.any(initial < 0)
            or abs(initial.sum() - 1) > 1e-12
        ):
            raise ValueError("initial probabilities invalid")
        for values in (self.regime_means, self.signal_coefficients):
            a = np.asarray(values)
            if a.shape != (k, n) or not np.isfinite(a).all():
                raise ValueError("regime mean/coefficient dimensions invalid")
        c = np.asarray(self.regime_covariances)
        if c.shape != (k, n, n) or not np.isfinite(c).all():
            raise ValueError("regime covariance dimensions invalid")
        if self.n_periods * n * (4 * self.n_signals + 10) * 8 + 4 * k * n * n * 8 > 2_000_000_000:
            raise ValueError("regime working arrays exceed 2GB guard")
        for covariance in c:
            if not np.array_equal(covariance, covariance.T):
                raise ValueError("regime covariance must be symmetric")
            try:
                np.linalg.cholesky(covariance)
            except np.linalg.LinAlgError as error:
                raise ValueError("regime covariance must be positive definite") from error
        return self


class BreakFactorParameters(_Frozen):
    loadings: tuple[tuple[float, ...], ...]
    factor_covariance: tuple[tuple[float, ...], ...]
    idiosyncratic_volatility: tuple[float, ...]
    means: tuple[float, ...]
    signal_coefficients: tuple[float, ...]
    innovation: Literal["gaussian", "student_t"] = "gaussian"
    student_t_df: float | None = None


class BreakEvent(_Frozen):
    at: int = Field(ge=1, le=1_000_000)
    transition_periods: int = Field(default=0, ge=0, le=1_000_000)
    target: BreakFactorParameters


class StructuralBreakConfig(_Frozen):
    generator: Literal["structural_break"] = "structural_break"
    n_periods: int = Field(ge=10, le=1_000_000)
    n_assets: int = Field(ge=1, le=500)
    n_signals: int = Field(ge=1, le=1000)
    signal_persistence: float = Field(default=0, ge=0, lt=1)
    initial: BreakFactorParameters
    breaks: tuple[BreakEvent, ...] = ()

    @model_validator(mode="after")
    def validate_breaks(self):
        if len(self.breaks) > 16:
            raise ValueError("at most 16 controlled break events")
        q = None
        end = 0
        for params in [self.initial, *[event.target for event in self.breaks]]:
            # Reuse only validation, never draw/reseed nested markets.
            cfg = FactorMarketConfig(
                n_periods=10,
                n_assets=self.n_assets,
                n_signals=1,
                loadings=params.loadings,
                factor_covariance=params.factor_covariance,
                idiosyncratic_volatility=params.idiosyncratic_volatility,
                means=params.means,
                signal_coefficients=params.signal_coefficients,
                innovation=params.innovation,
                student_t_df=params.student_t_df,
            )
            dimension = len(cfg.factor_covariance)
            if q is not None and q != dimension:
                raise ValueError("factor dimension cannot change across breaks")
            q = dimension
        for event in self.breaks:
            if event.at < end:
                raise ValueError("breaks must be sorted and nonoverlapping")
            end = event.at + max(1, event.transition_periods)
        unique = min(
            self.n_periods,
            1
            + len(self.breaks)
            + sum(min(e.transition_periods, max(0, self.n_periods - e.at)) for e in self.breaks),
        )
        estimated = 8 * (
            self.n_periods
            * (
                4 * self.n_assets * self.n_signals
                + 2 * self.n_assets**2
                + 4 * self.n_assets * q
                + 20 * self.n_assets
                + 32
            )
            + unique * (self.n_assets * q + q * q + 4 * self.n_assets + self.n_assets**2 + 256)
        )
        if estimated > 2_000_000_000:
            raise ValueError("break working arrays exceed 2GB guard")
        return self


class CorrelatedPredictiveConfig(_Frozen):
    generator: Literal["correlated_predictive"] = "correlated_predictive"
    n_periods: int = Field(ge=10, le=1_000_000)
    n_assets: int = Field(ge=1, le=5000)
    n_signals: int = Field(ge=1, le=1000)
    predictor_persistence: float = Field(ge=0, lt=1)
    innovation_correlation: float = Field(ge=-1, le=1)
    return_volatility: float = Field(gt=0, le=1)
    signal_coefficient: float = Field(default=0, allow_inf_nan=False)
    mean_return: float = Field(default=0, allow_inf_nan=False)
    junk_persistence: float = Field(default=0, ge=0, lt=1)

    @model_validator(mode="after")
    def validate_size(self):
        if self.n_periods * self.n_assets * (4 * self.n_signals + 12) * 8 > 2_000_000_000:
            raise ValueError("predictive-regression arrays exceed 2GB guard")
        return self


class BootstrapMarketConfig(_Frozen):
    generator: Literal["bootstrap_market"] = "bootstrap_market"
    n_periods: int = Field(ge=10, le=1_000_000)
    n_assets: int = Field(ge=1, le=500)
    n_signals: int = Field(ge=1, le=1000)
    source_n_periods: int = Field(ge=2, le=1_000_000)
    source_persistence: float = Field(default=0.8, ge=0, lt=1)
    source_volatility: float = Field(default=0.01, gt=0, le=1)
    cross_correlation: float = Field(default=0.3, ge=0, lt=1)
    method: Literal["moving_block", "stationary"]
    block_length: float = Field(ge=1, allow_inf_nan=False)
    signal_coefficient: float = Field(default=0, allow_inf_nan=False)
    signal_persistence: float = Field(default=0, ge=0, lt=1)

    @model_validator(mode="after")
    def validate_bootstrap(self):
        if self.method == "moving_block" and (
            not self.block_length.is_integer() or self.block_length > self.source_n_periods
        ):
            raise ValueError("moving blocks require integer length <=source length")
        estimated = (
            self.n_periods * self.n_assets * (4 * self.n_signals + 8)
            + 4 * self.source_n_periods * self.n_assets
            + 4 * self.n_assets**2
        ) * 8
        if estimated > 2_000_000_000:
            raise ValueError("bootstrap working arrays exceed 2GB guard")
        return self


class CostLiquidityConfig(_Frozen):
    generator: Literal["cost_liquidity"] = "cost_liquidity"
    underlying: PlantedSignalConfig
    fixed_fee_currency: float = Field(default=0, ge=0, allow_inf_nan=False)
    proportional_rate: float = Field(default=0, ge=0, allow_inf_nan=False)
    full_spread_mean: float = Field(default=0, ge=0, allow_inf_nan=False)
    spread_persistence: float = Field(default=0.8, ge=0, lt=1)
    spread_innovation_std: float = Field(default=0, ge=0, allow_inf_nan=False)
    volatility_cost_coefficient: float = Field(default=0, ge=0, allow_inf_nan=False)
    execution_delay: int = Field(default=0, ge=0, le=10000)
    liquidity_change_at: int | None = Field(default=None, ge=1)
    post_change_multiplier: float = Field(default=1, gt=0, allow_inf_nan=False)

    @property
    def n_periods(self):
        return self.underlying.n_periods

    @property
    def n_assets(self):
        return self.underlying.n_assets

    @property
    def n_signals(self):
        return self.underlying.n_signals

    @model_validator(mode="after")
    def validate_cost_size(self):
        import math

        v = self.spread_innovation_std**2 / (1 - self.spread_persistence**2)
        if not math.isfinite(v) or 12 * math.sqrt(v) + v / 2 > 600:
            raise ValueError("liquidity lognormal envelope exceeds numerical guard")
        if self.n_periods * self.n_assets * (4 * self.n_signals + 24) * 8 > 2_000_000_000:
            raise ValueError("liquidity arrays exceed 2GB guard")
        return self


MarketConfig = Annotated[
    NullMarketConfig
    | PlantedSignalConfig
    | FactorMarketConfig
    | GarchMarketConfig
    | StochasticVolatilityConfig
    | RegimeMarketConfig
    | StructuralBreakConfig
    | CorrelatedPredictiveConfig
    | BootstrapMarketConfig
    | CostLiquidityConfig,
    Field(discriminator="generator"),
]


class ExperimentConfig(_Frozen):
    """A complete, self-describing experiment specification."""

    name: str = Field(min_length=1, max_length=120, pattern=r"^[A-Za-z0-9_\-]+$")
    description: str = Field(min_length=1)
    seed: int = Field(ge=0, le=MAX_SEED)
    data_partition: Literal["synthetic_ground_truth"] = Field(
        default="synthetic_ground_truth",
        description="M0 permits only synthetic data. Real-data partitions arrive in M2.",
    )
    market: MarketConfig

    def canonical_json(self) -> str:
        return canonical_json(self.model_dump(mode="json"))

    def sha256(self) -> str:
        return hashlib.sha256(self.canonical_json().encode("utf-8")).hexdigest()


def canonical_json(obj: Any) -> str:
    """Deterministic JSON: sorted keys, compact separators, no NaN/Infinity."""
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False)


def load_config(path: str | Path) -> ExperimentConfig:
    with Path(path).open("rb") as fh:
        raw = tomllib.load(fh)
    return ExperimentConfig.model_validate(raw)
