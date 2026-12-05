"""Portfolio performance mathematics. Conventions: docs/M3_PERFORMANCE_METRICS.md.

All functions take per-period simple returns (or a NAV path) as float arrays and return
floats. Undefined cases return ``nan``, never a silently substituted number. Annualisation
uses an explicit ``periods_per_year``; sqrt-time volatility scaling assumes serially
uncorrelated returns and is a convention, not an estimate of multi-period risk.
"""

from __future__ import annotations

import math
from fractions import Fraction

import numpy as np


def _r(x) -> np.ndarray:
    a = np.asarray(x, dtype=np.float64)
    if a.ndim != 1 or not np.isfinite(a).all():
        raise ValueError("returns must be a finite 1-D array")
    return a


def simple_returns(nav, initial_value: float) -> np.ndarray:
    v = np.concatenate([[initial_value], np.asarray(nav, dtype=np.float64)])
    if np.any(v <= 0):
        raise ValueError("NAV path must stay positive for simple returns")
    return v[1:] / v[:-1] - 1.0


def log_returns(r) -> np.ndarray:
    r = _r(r)
    return np.log1p(r) if np.all(r > -1) else np.full_like(r, np.nan)


def cumulative_return(r) -> float:
    return float(np.prod(1.0 + _r(r)) - 1.0)


def geometric_mean_return(r) -> float:
    r = _r(r)
    if len(r) == 0 or np.any(r <= -1):
        return math.nan
    return float(math.expm1(np.log1p(r).mean()))


def annualized_return(r, periods_per_year: float) -> float:
    """Compound annual growth: (1 + cumulative)^(P/n) - 1."""
    r = _r(r)
    if len(r) == 0 or np.any(r <= -1):
        return math.nan
    return float(math.expm1(np.log1p(r).sum() * periods_per_year / len(r)))


def annualized_arithmetic_mean(r, periods_per_year: float) -> float:
    r = _r(r)
    return float(periods_per_year * r.mean()) if len(r) else math.nan


def annualized_volatility(r, periods_per_year: float) -> float:
    r = _r(r)
    if len(r) < 2:
        return math.nan
    if np.ptp(r) == 0:  # exactly constant: float std can be ~1e-18 instead of 0
        return 0.0
    return float(math.sqrt(periods_per_year) * r.std(ddof=1))


def sharpe_ratio(r, periods_per_year: float, risk_free=0.0) -> float:
    """sqrt(P) * mean(r - rf) / sd(r - rf), sample sd (ddof=1); rf per period, scalar or array."""
    x = _r(r) - np.asarray(risk_free, dtype=np.float64)
    if len(x) < 2 or np.ptp(x) == 0:  # constant excess return: Sharpe undefined
        return math.nan
    sd = x.std(ddof=1)
    return float(math.sqrt(periods_per_year) * x.mean() / sd) if sd > 0 else math.nan


def sortino_ratio(r, periods_per_year: float, target=0.0) -> float:
    """sqrt(P) * mean(r - target) / DD, DD = sqrt(mean(min(r - target, 0)^2)) over all n."""
    x = _r(r) - target
    if len(x) == 0:
        return math.nan
    dd = math.sqrt(float(np.mean(np.minimum(x, 0.0) ** 2)))
    return float(math.sqrt(periods_per_year) * x.mean() / dd) if dd > 0 else math.nan


def drawdown_path(nav, initial_value: float) -> np.ndarray:
    """1 - V_t / max_{s<=t} V_s, with the initial value included in the running peak."""
    v = np.concatenate([[initial_value], np.asarray(nav, dtype=np.float64)])
    if np.any(v <= 0):
        raise ValueError("NAV must be positive")
    return (1.0 - v / np.maximum.accumulate(v))[1:]


def max_drawdown(nav, initial_value: float) -> float:
    d = drawdown_path(nav, initial_value)
    return float(d.max()) if len(d) else 0.0


def average_turnover(turnover) -> float:
    t = _r(turnover)
    return float(t.mean()) if len(t) else math.nan


def tracking_error(r, benchmark, periods_per_year: float) -> float:
    return annualized_volatility(_r(r) - _r(benchmark), periods_per_year)


def information_ratio(r, benchmark, periods_per_year: float) -> float:
    a = _r(r) - _r(benchmark)
    te = annualized_volatility(a, periods_per_year)
    if not te > 0:
        return math.nan
    return float(periods_per_year * a.mean() / te)


def _n_alpha(n: int, alpha: float) -> Fraction:
    if not 0 < alpha < 1:
        raise ValueError("alpha must lie in (0, 1)")
    return Fraction(str(alpha)) * n  # decimal alpha exactly: 0.05 * 100 == 5, not 5.0000001


def historical_var(r, alpha: float = 0.05) -> float:
    """VaR_a = -x_(ceil(n a)): minus the lower empirical a-quantile (inverted CDF)."""
    x = np.sort(_r(r))
    if len(x) == 0:
        return math.nan
    k = math.ceil(_n_alpha(len(x), alpha))
    return float(-x[k - 1])


def expected_shortfall(r, alpha: float = 0.05) -> float:
    """Acerbi-Tasche: -(1/(n a)) [sum_{i<=floor(na)} x_(i) + (na - floor(na)) x_(floor(na)+1)]."""
    x = np.sort(_r(r))
    n = len(x)
    if n == 0:
        return math.nan
    na = _n_alpha(n, alpha)
    m = math.floor(na)
    tail = float(x[:m].sum()) + (float(na - m) * float(x[m]) if na > m else 0.0)
    return -tail / float(na)
