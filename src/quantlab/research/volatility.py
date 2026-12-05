"""One-step conditional variance forecasts and matched forecast diagnostics."""

from dataclasses import dataclass
from math import exp, isfinite, log, pi, sqrt
from time import perf_counter

import numpy as np
from scipy.optimize import minimize, nnls
from scipy.special import ndtr

from quantlab.observations import Observations, immutable_array
from quantlab.research.features import feature_target

MODELS = ("historical", "ewma", "garch", "egarch", "gjr", "har", "ridge")


class VariancePathError(ValueError):
    def __init__(self, message: str, prefix: np.ndarray):
        super().__init__(message)
        self.prefix = prefix.copy()


def variance_path(kind: str, returns, parameters, initial: float) -> np.ndarray:
    """h[0] is preset and h[t+1] uses return[t], including the final one-step forecast."""
    values = np.asarray(returns, dtype=float)
    p = np.asarray(parameters, dtype=float)
    if values.ndim != 1 or not np.isfinite(values).all() or not isfinite(initial) or initial <= 0:
        raise ValueError("variance recursion needs finite returns and positive initial variance")
    expected = {"garch": 3, "gjr": 4, "egarch": 4, "ewma": 1}
    if kind not in expected or p.shape != (expected[kind],) or not np.isfinite(p).all():
        raise ValueError("invalid variance model or parameter vector")
    if kind == "ewma":
        if not 0 < p[0] < 1:
            raise ValueError("EWMA decay must be strictly between zero and one")
        intercept, alpha, leverage, beta = 0.0, 1 - p[0], 0.0, p[0]
    elif kind == "garch":
        intercept, alpha, beta = p
        leverage = 0.0
    else:
        intercept, alpha, leverage, beta = p
    if kind in {"garch", "gjr"} and (
        intercept <= 0
        or alpha < 0
        or alpha + leverage < 0
        or beta < 0
        or alpha + 0.5 * leverage + beta >= 1
    ):
        raise ValueError("linear variance recursion violates positivity or stationarity")
    if kind == "egarch" and abs(beta) >= 1:
        raise ValueError("EGARCH log persistence must have magnitude below one")
    path = np.empty(len(values) + 1)
    path[0] = initial
    for i, residual in enumerate(values):
        last = path[i]
        if kind == "egarch":
            z = residual / sqrt(last)
            level = intercept + alpha * (abs(z) - sqrt(2 / pi)) + leverage * z + beta * log(last)
            if not -700 < level < 700:
                raise VariancePathError(
                    "EGARCH variance exceeded the supported floating-point range", path[: i + 1]
                )
            path[i + 1] = exp(level)
        else:
            response = alpha + leverage * (residual < 0)
            path[i + 1] = intercept + response * residual**2 + beta * last
        if not isfinite(path[i + 1]) or path[i + 1] <= 0:
            raise VariancePathError(
                "variance recursion requires positive finite forecasts", path[: i + 1]
            )
    return path


def _fit_arch(kind, data, initial):
    # Normalize by the training RMS to keep the intercept and objective well scaled.
    scaled = data / sqrt(initial)
    values = scaled**2
    if kind == "egarch":
        start = (0.0, 0.10, 0.0, 0.80)
        bounds = ((-8, 8), (-3, 3), (-3, 3), (-0.995, 0.995))
        constraints = ()
    elif kind == "garch":
        start = (0.05, 0.08, 0.87)
        bounds = ((1e-8, 20), (0, 0.999), (0, 0.999))
        constraints = ({"type": "ineq", "fun": lambda p: 0.999 - p[1] - p[2]},)
    else:
        start = (0.05, 0.08, 0.08, 0.87)
        bounds = ((1e-8, 20), (0, 1.998), (0, 1.998), (0, 0.999))
        constraints = ({"type": "ineq", "fun": lambda p: 0.999 - 0.5 * (p[1] + p[2]) - p[3]},)

    def recursion_parameters(p):
        if kind == "gjr":
            return (p[0], p[1], p[2] - p[1], p[3])
        return p

    def objective(p):
        try:
            variance = variance_path(kind, scaled, recursion_parameters(p), 1.0)[:-1]
        except ValueError:
            return 1e12
        return float(np.mean(np.log(variance) + values / variance))

    solver = "L-BFGS-B" if kind == "egarch" else "SLSQP"
    fit = minimize(
        objective,
        start,
        method=solver,
        bounds=bounds,
        constraints=constraints,
        options={"ftol": 1e-9, "maxiter": 250},
    )
    if not fit.success or not np.isfinite(fit.fun) or fit.fun >= 1e12:
        raise ValueError(f"{kind} likelihood fit failed: {fit.message}")
    parameters = np.array(recursion_parameters(fit.x), copy=True)
    if kind == "egarch":
        parameters[0] += (1 - parameters[-1]) * log(initial)
    else:
        parameters[0] *= initial
    return parameters


def _trailing(values, windows):
    output = np.full((len(values), len(windows)), np.nan)
    for column, width in enumerate(windows):
        rolling = np.lib.stride_tricks.sliding_window_view(values, width).mean(axis=-1)
        output[width - 1 :, column] = rolling
    return output


def _filter(kind, values, parameters, initial):
    try:
        return variance_path(kind, values, parameters, initial)[1:], None
    except VariancePathError as exc:
        forecasts = np.full(len(values), np.nan)
        forecasts[: len(exc.prefix) - 1] = exc.prefix[1:]
        return forecasts, str(exc)


@dataclass(frozen=True, slots=True)
class VarianceForecast:
    method: str
    origins: np.ndarray
    target_times: np.ndarray
    forecast: np.ndarray | None
    proxy: np.ndarray
    parameters: tuple[float, ...]
    fit_seconds: float
    forecast_seconds: float
    floored: int
    fit_cutoff: int
    failure: str | None = None


def forecast_variances(
    data: Observations,
    *,
    asset: int,
    fit_cutoff: int,
    windows=(1, 5, 22),
    decay: float = 0.94,
    ridge: float = 0.01,
    floor: float = 1e-12,
    models=MODELS,
) -> dict[str, VarianceForecast]:
    origin_values, target_returns = feature_target(data, 0)
    if not 0 <= asset < data.returns.shape[1]:
        raise IndexError("asset outside observable schema")
    if (
        tuple(sorted(set(windows))) != tuple(windows)
        or not windows
        or any(type(w) is not int or w < 1 for w in windows)
        or not all(isfinite(v) and v > 0 for v in (ridge, floor))
    ):
        raise ValueError("invalid trailing windows, ridge penalty or variance floor")
    if (
        not 0 < decay < 1
        or not models
        or len(set(models)) != len(models)
        or set(models) - set(MODELS)
    ):
        raise ValueError("invalid EWMA decay or model selection")
    values = data.returns[:, asset]
    if np.max(np.abs(values)) >= sqrt(np.finfo(float).max):
        raise ValueError("squared return exceeds float64 bounds")
    origin = data.signal_available[: len(origin_values)]
    target_time = data.return_available[np.searchsorted(data.return_available, origin + 1)]
    proxy = target_returns[:, asset] ** 2
    training = values[data.return_available <= fit_cutoff]
    regressors = _trailing(values**2, windows)[: len(origin)]
    ready = np.isfinite(regressors).all(axis=1)
    train, test = ready & (target_time <= fit_cutoff), ready & (origin >= fit_cutoff)
    if len(training) < max(windows) or train.sum() <= len(windows) or not test.any():
        raise ValueError("insufficient chronological history or evaluation origins")
    initial = max(float(np.mean(training**2)), floor)
    origins, targets, actual = map(immutable_array, (origin[test], target_time[test], proxy[test]))
    results = {}
    for method in models:
        start = perf_counter()
        fitted = start
        params = ()
        error, predicted, floored = None, None, 0
        try:
            if method in {"egarch", "garch", "gjr"}:
                params = tuple(float(p) for p in _fit_arch(method, training, initial))
                fitted = perf_counter()
                prepared, error = _filter(method, values[: len(origin)], params, initial)
                h = prepared[test]
            elif method == "ewma":
                params = (decay,)
                fitted = perf_counter()
                prepared, error = _filter(method, values[: len(origin)], params, initial)
                h = prepared[test]
            elif method == "historical":
                fitted = perf_counter()
                h = regressors[test, -1]
            elif method == "har":
                design = np.column_stack((np.ones(len(origin)), regressors / initial))
                p, _ = nnls(design[train], proxy[train] / initial)
                params = tuple(float(value) for value in p)
                fitted = perf_counter()
                h = initial * (design[test] @ p)
            else:
                fit_rows = regressors[train] / initial
                center, scale = fit_rows.mean(axis=0), fit_rows.std(axis=0)
                scale = np.where(scale > 0, scale, 1)
                design = (fit_rows - center) / scale
                response = proxy[train] / initial
                p = np.linalg.solve(
                    design.T @ design + ridge * len(design) * np.eye(len(windows)),
                    design.T @ (response - response.mean()),
                )
                params = (float(response.mean()), *(float(val) for val in p))
                fitted = perf_counter()
                h = initial * (
                    response.mean() + ((regressors[test] / initial - center) / scale) @ p
                )
            if error is None and not np.isfinite(h).all():
                raise ValueError("nonfinite variance forecast")
            floored = int(np.count_nonzero(h < floor))
            predicted = immutable_array(np.maximum(h, floor))
        except (ValueError, RuntimeError, np.linalg.LinAlgError) as exc:
            error = str(exc)
            if fitted == start:
                fitted = perf_counter()
        results[method] = VarianceForecast(
            method,
            origins,
            targets,
            predicted,
            actual,
            params,
            fitted - start,
            perf_counter() - fitted,
            floored,
            fit_cutoff,
            error,
        )
    return results


def variance_losses(proxy, forecast) -> dict[str, np.ndarray]:
    q, h = np.asarray(proxy, dtype=float), np.asarray(forecast, dtype=float)
    if (
        q.ndim != 1
        or q.size == 0
        or q.shape != h.shape
        or not np.isfinite(q).all()
        or not np.isfinite(h).all()
        or (q < 0).any()
        or (h <= 0).any()
    ):
        raise ValueError("losses require aligned nonnegative proxies and positive finite forecasts")
    error = h - q
    losses = {"qlike": np.log(h) + q / h, "mse": error**2, "mae": np.abs(error), "bias": error}
    if not all(np.isfinite(loss).all() for loss in losses.values()):
        raise ValueError("variance losses exceed float64 range")
    return losses


def variance_diagnostics(proxy, forecast) -> dict[str, float | int | None]:
    losses = variance_losses(proxy, forecast)
    q, h = np.asarray(proxy, dtype=float), np.asarray(forecast, dtype=float)
    centered = h - h.mean()
    spread = float(centered @ centered)
    slope = float(centered @ (q - q.mean()) / spread) if spread > 0 else None
    return {
        **{name: float(values.mean()) for name, values in losses.items()},
        "count": len(q),
        "calibration_slope": slope,
        "calibration_intercept": float(q.mean() - slope * h.mean()) if slope is not None else None,
    }


@dataclass(frozen=True, slots=True)
class ForecastComparison:
    count: int
    bandwidth: int
    mean_difference: float
    long_run_variance: float
    statistic: float | None
    pvalue: float | None


def diebold_mariano(loss_a, loss_b, bandwidth: int) -> ForecastComparison:
    a, b = np.asarray(loss_a, dtype=float), np.asarray(loss_b, dtype=float)
    if (
        a.ndim != 1
        or a.shape != b.shape
        or not np.isfinite(a).all()
        or not np.isfinite(b).all()
        or type(bandwidth) is not int
        or not 0 <= bandwidth < len(a) - 1
    ):
        raise ValueError(
            "HAC comparison requires aligned finite losses and an admissible bandwidth"
        )
    d = a - b
    if not np.isfinite(d).all():
        raise ValueError("loss differences exceed float64 range")
    mean = float(d.mean())
    centered = d - mean
    n = len(d)
    lrv = float(centered @ centered / n)
    for lag in range(1, bandwidth + 1):
        lrv += 2 * (1 - lag / (bandwidth + 1)) * float(centered[lag:] @ centered[:-lag] / n)
    stat = mean * sqrt(n / lrv) if isfinite(lrv) and lrv > 0 else None
    return ForecastComparison(
        n, bandwidth, mean, lrv, stat, float(2 * ndtr(-abs(stat))) if stat is not None else None
    )
