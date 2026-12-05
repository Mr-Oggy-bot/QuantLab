"""Causal alpha signals and observable-only predictive regressions."""

from dataclasses import dataclass
from datetime import datetime

import numpy as np
from scipy.stats import rankdata

from quantlab.data.features import FeatureCompiler, FeatureValue, Freshness, Input, Window, Witness
from quantlab.data.records import TotalReturn, utc
from quantlab.data.temporal import TemporalIndex, Unavailable
from quantlab.observations import Observations, immutable_array
from quantlab.research.features import feature_target


def _derived(name, value, observation, decision, children, units):
    if not np.isfinite(value):
        raise ValueError("nonfinite signal")
    witness = Witness(name, decision, max(child.available for child in children), children)
    witness.verify()
    return FeatureValue(float(value), observation, witness, units)


def return_signal(
    index: TemporalIndex,
    decision: datetime,
    instrument: str,
    lookback: int,
    *,
    mean_reversion: bool = False,
    risk_adjusted: bool = False,
    freshness: Freshness | None = None,
) -> FeatureValue:
    compiler = FeatureCompiler(index)
    source = Input("return", freshness=freshness)
    trailing = compiler.evaluate(Window(source, "rolling_return", lookback), decision, instrument)
    value = -trailing.value if mean_reversion else trailing.value
    witnesses = (trailing.witness,)
    units = trailing.units
    if risk_adjusted:
        risk = compiler.evaluate(Window(source, "volatility", lookback), decision, instrument)
        if risk.value <= 0:
            raise Unavailable("volatility-adjusted signal requires positive trailing risk")
        value /= risk.value
        witnesses += (risk.witness,)
        units = "return_over_volatility"
    name = "mean_reversion" if mean_reversion else "momentum"
    return _derived(name, value, trailing.observation, trailing.witness.decision, witnesses, units)


def cross_sectional_momentum(
    index: TemporalIndex,
    decision: datetime,
    universe: str,
    lookback: int,
    *,
    risk_adjusted=False,
    freshness: Freshness | None = None,
) -> dict[str, FeatureValue]:
    view = index.at(decision)
    membership = view.universe(universe)
    values = {
        row.instrument: return_signal(
            index,
            view.decision,
            row.instrument,
            lookback,
            risk_adjusted=risk_adjusted,
            freshness=freshness,
        )
        for row in membership
        if row.member
    }
    scores = [item.value for item in values.values()]
    if len(scores) < 2 or min(scores) == max(scores):
        raise Unavailable("cross-sectional ranking requires a varying comparison group")
    if len({item.observation for item in values.values()}) != 1:
        raise Unavailable("cross-sectional ranking requires matched reference times")
    witness = (
        *(
            Witness(row.kind, view.decision, row.clock.availability, provenance=row.provenance)
            for row in membership
        ),
        *(item.witness for item in values.values()),
    )
    ranks = (rankdata(scores) - 1) / (len(scores) - 1)
    return {
        name: _derived(
            "cross_sectional_momentum",
            rank,
            value.observation,
            view.decision,
            witness,
            "fractional_rank",
        )
        for (name, value), rank in zip(values.items(), ranks, strict=True)
    }


def synthetic_momentum(data: Observations, lookback: int) -> np.ndarray:
    """Legacy values-only entry point. Use indexed momentum when joining to labels."""
    return synthetic_momentum_indexed(data, lookback).values


@dataclass(frozen=True, slots=True)
class IndexedMomentum:
    origins: np.ndarray
    values: np.ndarray


def synthetic_momentum_indexed(data: Observations, lookback: int) -> IndexedMomentum:
    """Arithmetic excess-return accumulation bound to eligible decision origins."""
    signal, _ = feature_target(data, 0)
    if type(lookback) is not int or not 1 <= lookback <= len(signal):
        raise ValueError("lookback must fit the decision history")
    known = data.returns[data.return_available <= data.signal_available[len(signal) - 1]]
    windows = np.lib.stride_tricks.sliding_window_view(known, lookback, axis=0)
    origins = data.signal_available[lookback - 1 : len(signal)]
    return IndexedMomentum(immutable_array(origins), immutable_array(windows.sum(axis=-1)))


@dataclass(frozen=True, slots=True)
class InformationCoefficients:
    count: int
    pearson: float | None
    spearman: float | None


def information_coefficients(signal, target) -> InformationCoefficients:
    x, y = np.asarray(signal, dtype=float), np.asarray(target, dtype=float)
    if x.ndim != 1 or x.shape != y.shape or not np.isfinite(x).all() or not np.isfinite(y).all():
        raise ValueError("IC requires paired finite one-dimensional observations")
    if len(x) < 2 or np.ptp(x) == 0 or np.ptp(y) == 0:
        return InformationCoefficients(len(x), None, None)
    return InformationCoefficients(
        len(x), _correlation(x, y), _correlation(rankdata(x), rankdata(y))
    )


def _correlation(x, y):
    # Scale before centering to keep the dot products well within float64 range.
    x, y = x / np.max(np.abs(x)), y / np.max(np.abs(y))
    x, y = x - x.mean(), y - y.mean()
    return float(np.clip((x / np.linalg.norm(x)) @ (y / np.linalg.norm(y)), -1, 1))


def signal_decay(
    data: Observations, signal: int, asset: int, horizons
) -> dict[int, InformationCoefficients]:
    feature_target(data, signal)
    requested = tuple(horizons)
    if not requested or any(type(h) is not int or h < 1 for h in requested):
        raise ValueError("forecast horizons must be positive integers")
    if max(requested) >= len(data.return_available):
        raise ValueError("horizon exceeds the observed sample")
    if not 0 <= asset < data.returns.shape[1]:
        raise IndexError("asset outside observable schema")
    common = data.signal_available + max(requested) <= data.return_available[-1]
    origin = data.signal_available[common]
    x = data.signals[common, asset, signal]
    return {
        h: information_coefficients(
            x, data.returns[np.searchsorted(data.return_available, origin + h), asset]
        )
        for h in requested
    }


def conditional_information(
    data: Observations, signal: int, control: int, *, asset: int, cutpoints: tuple[float, ...]
) -> tuple[InformationCoefficients, ...]:
    """Descriptive horizon-one ICs in strata of a predeclared, observable control."""
    predictor, target = feature_target(data, signal)
    state, _ = feature_target(data, control)
    if not 0 <= asset < data.returns.shape[1]:
        raise IndexError("asset outside observable schema")
    if not np.isfinite(cutpoints).all() or tuple(sorted(set(cutpoints))) != cutpoints:
        raise ValueError("conditional cutpoints must be unique, finite and increasing")
    group = np.searchsorted(cutpoints, state[:, asset], side="right")
    return tuple(
        information_coefficients(predictor[group == i, asset], target[group == i, asset])
        for i in range(len(cutpoints) + 1)
    )


@dataclass(frozen=True, slots=True)
class Predictability:
    origin: np.ndarray
    baseline_forecast: np.ndarray
    augmented_forecast: np.ndarray
    target: np.ndarray
    coefficients: np.ndarray
    marginal_ic: InformationCoefficients
    partial_ic: InformationCoefficients
    baseline_mse: float
    augmented_mse: float
    fit_cutoff: int | datetime
    fit_count: int


def _projection(design, target):
    if len(design) <= design.shape[1]:
        raise ValueError("insufficient eligible fit rows")
    coefficients, _, rank, _ = np.linalg.lstsq(design, target, rcond=None)
    if rank != design.shape[1]:
        raise ValueError("predictive regression design is rank deficient")
    return coefficients


def fit_predictive_line(signal, target) -> np.ndarray:
    """Fit one intercept and slope on an already matched, eligible cohort."""
    signal, target = np.asarray(signal, dtype=float), np.asarray(target, dtype=float)
    if (
        signal.ndim != 1
        or signal.shape != target.shape
        or not (np.isfinite(signal).all() and np.isfinite(target).all())
    ):
        raise ValueError("predictive regression needs aligned finite signal and target vectors")
    return immutable_array(_projection(np.column_stack((np.ones(len(signal)), signal)), target))


def incremental_predictability(
    data: Observations, signal: int, *, asset: int, controls: tuple[int, ...], fit_cutoff: int
) -> Predictability:
    x, target = feature_target(data, signal)
    if not 0 <= asset < data.returns.shape[1]:
        raise IndexError("asset outside observable schema")
    if signal in controls or len(controls) != len(set(controls)):
        raise ValueError("baseline controls must be distinct from the evaluated signal")
    x, y = x[:, asset], target[:, asset]
    origin = data.signal_available[: len(x)]
    realization = data.return_available[np.searchsorted(data.return_available, origin + 1)]
    train, test = realization <= fit_cutoff, origin >= fit_cutoff
    baseline = np.column_stack(
        (np.ones(len(x)), *(feature_target(data, c)[0][:, asset] for c in controls))
    )
    return _compare(x, y, baseline, train, test, origin, fit_cutoff)


@dataclass(frozen=True, slots=True)
class TemporalPredictor:
    signal: FeatureValue
    controls: tuple[FeatureValue, ...]
    label: TotalReturn


def temporal_predictability(
    rows: tuple[TemporalPredictor, ...], fit_cutoff: datetime
) -> Predictability:
    """Fit nested models from a witnessed single-instrument calendar sample."""
    if not rows or len({(row.label.series, row.label.basis) for row in rows}) != 1:
        raise ValueError("temporal regression needs one instrument and return basis")
    fit_cutoff = utc(fit_cutoff)
    units = (rows[0].signal.units, *(item.units for item in rows[0].controls))
    decisions = []
    design = []
    for row in rows:
        decision = utc(row.signal.witness.decision)
        if row.label.start != decision:
            raise ValueError("each target interval must begin at its matched decision")
        inputs = (row.signal, *row.controls)
        if tuple(item.units for item in inputs) != units:
            raise ValueError("temporal regression units or control columns changed")
        for item in inputs:
            item.witness.verify()
            if item.witness.decision != decision or item.observation > decision:
                raise Unavailable("control reference or decision lies outside the matched decision")
        decisions.append(decision)
        design.append([item.value for item in inputs])
    if tuple(sorted(set(decisions))) != tuple(decisions):
        raise ValueError("temporal regression decisions must be unique and increasing")
    observed = np.asarray(design, dtype=float)
    if not np.isfinite(observed).all():
        raise ValueError("regression inputs must be finite")
    train = np.array([row.label.clock.availability <= fit_cutoff for row in rows])
    test = np.array([decision >= fit_cutoff for decision in decisions])
    origin = np.array(
        [decision.replace(tzinfo=None) for decision in decisions], dtype="datetime64[us]"
    )
    baseline = np.column_stack((np.ones(len(rows)), observed[:, 1:]))
    return _compare(
        observed[:, 0],
        np.array([row.label.value for row in rows]),
        baseline,
        train,
        test,
        origin,
        fit_cutoff,
    )


def _compare(x, y, baseline, train, test, origin, fit_cutoff):
    if not test.any():
        raise ValueError("no eligible evaluation origins")
    augmented = np.column_stack((baseline, x))
    base_coef = _projection(baseline[train], y[train])
    coefficients = _projection(augmented[train], y[train])
    signal_coef = _projection(baseline[train], x[train])
    pred0, pred1 = baseline[test] @ base_coef, augmented[test] @ coefficients
    actual = y[test]
    return Predictability(
        immutable_array(origin[test]),
        immutable_array(pred0),
        immutable_array(pred1),
        immutable_array(actual),
        immutable_array(coefficients),
        information_coefficients(x[test], actual),
        information_coefficients(x[test] - baseline[test] @ signal_coef, actual - pred0),
        float(np.mean((actual - pred0) ** 2)),
        float(np.mean((actual - pred1) ** 2)),
        fit_cutoff,
        int(np.count_nonzero(train)),
    )
