"""Long-only mathematical target allocations, expressed in covariance horizon units."""

from dataclasses import dataclass
from math import isfinite, sqrt

import numpy as np
from scipy.optimize import minimize

from quantlab.observations import immutable_array


def _covariance(values, *, definite=False):
    matrix = np.asarray(values, dtype=float)
    if matrix.ndim != 2 or not matrix.size or matrix.shape[0] != matrix.shape[1]:
        raise ValueError("covariance must be a nonempty square matrix")
    if not np.isfinite(matrix).all():
        raise ValueError("covariance must be finite")
    scale = float(np.max(np.abs(matrix)))
    tolerance = np.finfo(float).eps * max(1, len(matrix)) * scale * 8
    if np.max(np.abs(matrix - matrix.T)) > tolerance:
        raise ValueError("covariance must be symmetric")
    matrix = (matrix + matrix.T) / 2
    eigen, vectors = np.linalg.eigh(matrix)
    if eigen[0] < -tolerance or (definite and eigen[0] <= tolerance):
        raise ValueError("covariance fails the positive semidefinite/definite requirement")
    if eigen[0] < 0:
        matrix = (vectors * np.maximum(eigen, 0)) @ vectors.T
    return matrix


def shrink_covariance(observations, intensity: float) -> np.ndarray:
    panel = np.asarray(observations, dtype=float)
    if panel.ndim != 2 or len(panel) < 2 or panel.shape[1] == 0 or not np.isfinite(panel).all():
        raise ValueError("covariance estimation needs a finite panel with at least two rows")
    if not 0 <= intensity <= 1:
        raise ValueError("shrinkage intensity must lie in [0, 1]")
    centered = panel - panel.mean(axis=0)
    sample = centered.T @ centered / (len(panel) - 1)
    result = (1 - intensity) * sample + intensity * np.diag(np.diag(sample))
    return immutable_array(_covariance(result))


def _bounds(n, lower, upper, budget):
    lo = np.broadcast_to(np.asarray(lower, dtype=float), (n,))
    hi = np.broadcast_to(np.asarray(upper, dtype=float), (n,))
    if (
        not np.isfinite(lo).all()
        or not np.isfinite(hi).all()
        or (lo < 0).any()
        or (lo > hi).any()
        or lo.sum() > budget + 1e-12
        or hi.sum() < budget - 1e-12
    ):
        raise ValueError("portfolio bounds or full-investment budget are infeasible")
    return lo, hi


@dataclass(frozen=True, slots=True)
class TargetWeights:
    weights: np.ndarray
    cash: float
    variance: float
    bound_residual: float
    budget_residual: float
    optimality_residual: float | None


def _checked(weights, matrix, lower, upper, budget, optimality=None):
    constraint = max(0.0, float(np.max(lower - weights)), float(np.max(weights - upper)))
    equality = abs(float(weights.sum()) - budget)
    variance = float(weights @ matrix @ weights)
    if (
        constraint > 1e-9
        or equality > 1e-9
        or not all(isfinite(v) for v in (variance, constraint, equality))
    ):
        raise ValueError("target failed independent portfolio feasibility checks")
    return TargetWeights(
        immutable_array(weights), 1 - budget, max(0.0, variance), constraint, equality, optimality
    )


def equal_weight(covariance, *, lower=0.0, upper=1.0) -> TargetWeights:
    matrix = _covariance(covariance)
    lo, hi = _bounds(len(matrix), lower, upper, 1.0)
    return _checked(np.full(len(matrix), 1 / len(matrix)), matrix, lo, hi, 1.0)


def _quadratic(matrix, expected, risk_aversion, lower, upper):
    lo, hi = _bounds(len(matrix), lower, upper, 1.0)
    capacity = (hi - lo).sum()
    start = lo + (hi - lo) * ((1 - lo.sum()) / capacity) if capacity > 0 else lo.copy()
    scaled_cov = risk_aversion * matrix
    factor = max(np.max(np.abs(scaled_cov)), np.max(np.abs(expected)), np.finfo(float).tiny)
    scaled_cov, reward = scaled_cov / factor, expected / factor

    def gradient(w):
        return scaled_cov @ w - reward

    if abs(lo.sum() - 1) <= 1e-12 or abs(hi.sum() - 1) <= 1e-12:
        return _checked(start, matrix, lo, hi, 1.0, 0.0)
    fit = minimize(
        lambda w: 0.5 * w @ scaled_cov @ w - reward @ w,
        start,
        jac=gradient,
        method="SLSQP",
        bounds=list(zip(lo, hi, strict=True)),
        constraints=(
            {"type": "eq", "fun": lambda w: w.sum() - 1, "jac": lambda w: np.ones_like(w)},
        ),
        options={"ftol": 1e-13, "maxiter": 500},
    )
    if not fit.success or not np.isfinite(fit.x).all():
        raise ValueError(f"portfolio optimization failed: {fit.message}")
    g = gradient(fit.x)
    increase = g[fit.x < hi - 1e-8]
    decrease = g[fit.x > lo + 1e-8]
    kkt = (
        max(0.0, float(np.max(decrease) - np.min(increase)))
        if increase.size and decrease.size
        else 0.0
    )
    if kkt > 2e-6:
        raise ValueError("portfolio failed normalized KKT exchange conditions")
    return _checked(fit.x, matrix, lo, hi, 1.0, kkt)


def minimum_variance(covariance, *, lower=0.0, upper=1.0) -> TargetWeights:
    matrix = _covariance(covariance)
    return _quadratic(matrix, np.zeros(len(matrix)), 1.0, lower, upper)


def mean_variance(
    covariance, expected_returns, risk_aversion: float, *, lower=0.0, upper=1.0
) -> TargetWeights:
    matrix = _covariance(covariance)
    mu = np.asarray(expected_returns, dtype=float)
    if (
        mu.shape != (len(matrix),)
        or not np.isfinite(mu).all()
        or not isfinite(risk_aversion)
        or risk_aversion <= 0
    ):
        raise ValueError(
            "mean-variance needs a finite expected-return vector and positive risk aversion"
        )
    return _quadratic(matrix, mu, risk_aversion, lower, upper)


def risk_parity(covariance, *, budgets=None, lower=0.0, upper=1.0) -> TargetWeights:
    matrix = _covariance(covariance, definite=True)
    lo, hi = _bounds(len(matrix), lower, upper, 1.0)
    b = (
        np.full(len(matrix), 1 / len(matrix))
        if budgets is None
        else np.asarray(budgets, dtype=float)
    )
    if (
        b.shape != (len(matrix),)
        or not np.isfinite(b).all()
        or (b <= 0).any()
        or abs(b.sum() - 1) > 1e-12
    ):
        raise ValueError("risk budgets must be positive and sum to one")
    scaled = matrix / np.max(np.diag(matrix))
    start = np.sqrt(b / np.diag(scaled))
    fit = minimize(
        lambda x: 0.5 * x @ scaled @ x - b @ np.log(x),
        start,
        jac=lambda x: scaled @ x - b / x,
        method="L-BFGS-B",
        bounds=[(np.finfo(float).tiny, None)] * len(matrix),
        options={"gtol": 1e-10, "ftol": 1e-14, "maxiter": 1000},
    )
    if not fit.success or not np.isfinite(fit.x).all() or (fit.x <= 0).any():
        raise ValueError(f"risk budgeting failed: {fit.message}")
    w = fit.x / fit.x.sum()
    contribution = w * (scaled @ w)
    residual = float(np.max(np.abs(contribution / contribution.sum() - b)))
    if not isfinite(residual) or residual > 2e-7:
        raise ValueError("risk-budget residual exceeds the numerical guard")
    return _checked(w, matrix, lo, hi, 1.0, residual)


def volatility_target(
    covariance, risky_weights, target: float, *, max_gross: float = 1.0, lower=0.0, upper=None
) -> TargetWeights:
    matrix = _covariance(covariance)
    w = np.asarray(risky_weights, dtype=float)
    if (
        w.shape != (len(matrix),)
        or not np.isfinite(w).all()
        or (w < 0).any()
        or abs(w.sum() - 1) > 1e-12
        or not isfinite(target)
        or target < 0
        or not isfinite(max_gross)
        or max_gross < 0
    ):
        raise ValueError(
            "volatility targeting needs a normalized long-only sleeve and valid limits"
        )
    variance = float(w @ matrix @ w)
    if not isfinite(variance) or variance <= 0:
        raise ValueError("risky sleeve must have positive finite variance")
    gross = min(target / sqrt(variance), max_gross)
    lo, hi = _bounds(len(matrix), lower, max_gross if upper is None else upper, gross)
    return _checked(w * gross, matrix, lo, hi, gross)
