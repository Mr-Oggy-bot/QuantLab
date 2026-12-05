"""Independent scalar OLS diagnostics; no simulator parameters enter the estimator."""

from dataclasses import dataclass

import numpy as np
from scipy import stats


@dataclass(frozen=True)
class Estimate:
    slope: float
    standard_error: float
    p_value: float
    lower: float
    upper: float


def estimate_slope(x, y, level=0.95):
    x, y = np.asarray(x), np.asarray(y)
    if x.ndim != 1 or x.shape != y.shape or len(x) < 4:
        raise ValueError("estimator requires matched univariate observations")
    if not np.isfinite(x).all() or not np.isfinite(y).all():
        raise ValueError("nonfinite regression data")
    xc, yc = x - x.mean(), y - y.mean()
    xx = float(xc @ xc)
    if xx <= 0:
        raise ValueError("constant predictor")
    slope = float(xc @ yc / xx)
    residual = yc - slope * xc
    se = float(np.sqrt(residual @ residual / (len(x) - 2) / xx))
    if se <= 0:
        raise ValueError("degenerate residual variance")
    critical = stats.t.ppf((1 + level) / 2, len(x) - 2)
    return Estimate(
        slope,
        se,
        float(2 * stats.t.sf(abs(slope / se), len(x) - 2)),
        slope - critical * se,
        slope + critical * se,
    )


def wilson_interval(successes, n, level=0.95):
    if n <= 0 or not 0 <= successes <= n:
        raise ValueError("invalid binomial counts")
    z = stats.norm.ppf((1 + level) / 2)
    p = successes / n
    denominator = 1 + z * z / n
    center = (p + z * z / (2 * n)) / denominator
    radius = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / denominator
    return float(center - radius), float(center + radius)


def summarize(estimates, truth, alpha=0.05):
    values = np.array([e.slope for e in estimates])
    n = len(values)
    if not n:
        raise ValueError("no replications")
    reject = sum(e.p_value < alpha for e in estimates)
    covered = sum(e.lower <= truth <= e.upper for e in estimates)
    return dict(
        replications=n,
        true_slope=truth,
        rejections=reject,
        rejection_rate=reject / n,
        rejection_interval=wilson_interval(reject, n),
        coverage=covered / n,
        coverage_interval=wilson_interval(covered, n),
        bias=float(np.mean(values) - truth),
        rmse=float(np.sqrt(np.mean((values - truth) ** 2))),
    )
