"""Plain-Python statistics used as independent references."""

from __future__ import annotations

import math


def pearson(x, y) -> float:
    n = len(x)
    if n != len(y) or n < 2:
        raise ValueError("paired samples of length >= 2 required")
    mx, my = math.fsum(x) / n, math.fsum(y) / n
    sxy = math.fsum((a - mx) * (b - my) for a, b in zip(x, y, strict=True))
    sxx = math.fsum((a - mx) ** 2 for a in x)
    syy = math.fsum((b - my) ** 2 for b in y)
    return sxy / math.sqrt(sxx * syy)


def ar1_predictive_ic(rho: float, phi: float, horizon_offset: int) -> float:
    """Population IC of s_t for r_{t+1+k} in the planted DGP r_{t+1} = c*s_t + e (unit scaling).

    With s an AR(1) with coefficient phi and the planted correlation rho between s_t and
    r_{t+1}, corr(s_t, r_{t+1+k}) = rho * phi**k. Executing one period later (delay 1)
    earns r_{t+2}, so its population IC is rho*phi.
    """
    return rho * phi**horizon_offset
