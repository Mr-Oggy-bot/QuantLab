"""Mean-return tests used to *study* backtest significance (not certified procedures).

H0: E[x_t] = 0 for a per-period return series x; H1: E[x_t] != 0 (two-sided).

* ``naive_mean_test``: t = mean / (s / sqrt(n)), Student-t(n-1) reference. Assumes
  i.i.d. (or at least uncorrelated, homoskedastic) returns. Known failure mode:
  serially dependent P&L (persistent signals, overlapping positions) mis-sizes it;
  compare the retained M1.6 stress failure.
* ``newey_west_mean_test``: Bartlett-kernel HAC long-run variance
  S = g0 + 2 sum_{j=1}^{L} (1 - j/(L+1)) g_j, g_j = (1/n) sum_t (x_t - m)(x_{t-j} - m),
  SE = sqrt(S / n), N(0,1) reference, default L = floor(4 (n/100)^(2/9)).
  Assumes weak stationarity, mixing and finite 4th moments; asymptotic only. Failure
  modes: small n, strong persistence relative to L, heavy tails, structural breaks.

Neither is labelled calibrated: empirical size on correct-engine null markets and
power on planted markets are measured in the Phantom Alpha campaign and reported
there. Agreement of the HAC SE with statsmodels is an oracle test (tests/backtest).
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np
from scipy import stats


@dataclass(frozen=True)
class MeanTest:
    mean: float
    standard_error: float
    statistic: float
    p_value: float
    lags: int | None


def default_bandwidth(n: int) -> int:
    return math.floor(4.0 * (n / 100.0) ** (2.0 / 9.0))


def naive_mean_test(x) -> MeanTest:
    x = np.asarray(x, dtype=np.float64)
    n = len(x)
    if n < 3 or not np.isfinite(x).all():
        raise ValueError("need >= 3 finite observations")
    se = x.std(ddof=1) / math.sqrt(n)
    if se == 0:
        return MeanTest(float(x.mean()), 0.0, math.nan, math.nan, None)
    t = x.mean() / se
    return MeanTest(
        float(x.mean()), float(se), float(t), float(2 * stats.t.sf(abs(t), n - 1)), None
    )


def newey_west_long_run_variance(x, lags: int) -> float:
    x = np.asarray(x, dtype=np.float64)
    n = len(x)
    if lags < 0 or lags >= n:
        raise ValueError("0 <= lags < n required")
    e = x - x.mean()
    s = float(e @ e) / n
    for j in range(1, lags + 1):
        s += 2.0 * (1.0 - j / (lags + 1.0)) * float(e[j:] @ e[:-j]) / n
    return s


def newey_west_mean_test(x, lags: int | None = None) -> MeanTest:
    x = np.asarray(x, dtype=np.float64)
    n = len(x)
    if n < 3 or not np.isfinite(x).all():
        raise ValueError("need >= 3 finite observations")
    L = default_bandwidth(n) if lags is None else int(lags)
    lrv = newey_west_long_run_variance(x, L)
    if lrv <= 0:
        return MeanTest(float(x.mean()), 0.0, math.nan, math.nan, L)
    se = math.sqrt(lrv / n)
    z = x.mean() / se
    return MeanTest(float(x.mean()), se, float(z), float(2 * stats.norm.sf(abs(z))), L)
