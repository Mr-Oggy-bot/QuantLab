"""Hypothetical cash-flow valuation and continuous spot curves."""

from dataclasses import dataclass
from datetime import date
from math import isfinite

import numpy as np
from scipy.optimize import brentq, minimize_scalar
from scipy.special import logsumexp


def act_365f(start: date, end: date) -> float:
    if end < start:
        raise ValueError("discounting date precedes valuation")
    return (end - start).days / 365


def _ordered_grid(values):
    grid = np.asarray(tuple(values), dtype=float)
    if grid.ndim != 1 or not grid.size or not np.isfinite(grid).all() or grid[0] <= 0:
        raise ValueError("maturities must be positive, finite and increasing")
    if (np.diff(grid) <= 0).any():
        raise ValueError("maturities must be positive, finite and increasing")
    return grid


@dataclass(frozen=True, slots=True)
class CashFlows:
    times: tuple[float, ...]
    amounts: tuple[float, ...]
    frequency: int

    def __post_init__(self):
        time, amount = _ordered_grid(self.times), np.asarray(tuple(self.amounts), dtype=float)
        if (
            time.shape != amount.shape
            or not np.isfinite(amount).all()
            or (amount < 0).any()
            or not (amount > 0).any()
        ):
            raise ValueError(
                "cash flows must be nonnegative, finite and include a positive payment"
            )
        if type(self.frequency) is not int or self.frequency <= 0:
            raise ValueError("compounding frequency must be a positive integer")
        object.__setattr__(self, "times", tuple(float(t) for t in time))
        object.__setattr__(self, "amounts", tuple(float(c) for c in amount))

    @classmethod
    def bullet(cls, face: float, annual_coupon: float, periods: int, frequency: int):
        if (
            type(periods) is not int
            or periods < 1
            or type(frequency) is not int
            or frequency < 1
            or not isfinite(face)
            or face <= 0
            or not isfinite(annual_coupon)
            or annual_coupon < 0
        ):
            raise ValueError("invalid bullet-bond terms")
        coupon = face * annual_coupon / frequency
        return cls(
            tuple(i / frequency for i in range(1, periods + 1)),
            (coupon,) * (periods - 1) + (face + coupon,),
            frequency,
        )


@dataclass(frozen=True, slots=True)
class BondAnalytics:
    price: float
    macaulay: float
    modified: float
    convexity: float
    dv01: float


def _positive_flows(flows):
    values = np.asarray(flows.amounts)
    keep = values > 0
    return np.asarray(flows.times)[keep], np.log(values[keep])


def bond_analytics(flows: CashFlows, nominal_yield: float) -> BondAnalytics:
    m = flows.frequency
    if not isfinite(nominal_yield) or nominal_yield <= -m:
        raise ValueError("nominal yield is outside the compounding domain")
    t, log_c = _positive_flows(flows)
    base = 1 + nominal_yield / m
    discounted = log_c - m * t * np.log1p(nominal_yield / m)
    log_price = logsumexp(discounted)
    price = float(np.exp(log_price))
    w = np.exp(discounted - log_price)
    macaulay = float(w @ t)
    modified = macaulay / base
    convexity = float(w @ (t * (t + 1 / m))) / base**2
    dv01 = price * modified * 1e-4
    if price <= 0 or not all(isfinite(x) for x in (price, modified, convexity, dv01)):
        raise ValueError("bond valuation exceeds the float64 range")
    return BondAnalytics(price, macaulay, modified, convexity, dv01)


def yield_to_maturity(flows: CashFlows, price: float) -> float:
    if not isfinite(price) or price <= 0:
        raise ValueError("yield inversion requires a positive finite price")
    t, log_c = _positive_flows(flows)
    periods = t * flows.frequency
    observed = np.log(price)

    def objective(rate):
        return float(logsumexp(log_c - periods * rate) - observed)

    # Bracket the root in log growth factors with pointwise cash-flow bounds.
    lower = float(np.max((log_c - observed) / periods)) - 1
    upper = float(np.max((log_c + np.log(len(t)) - observed) / periods)) + 1
    log_growth = brentq(objective, lower, upper, xtol=1e-14)
    result = float(flows.frequency * np.expm1(log_growth))
    if not isfinite(result) or result <= -flows.frequency:
        raise ValueError("nominal yield has no representable float64 solution")
    return result


@dataclass(frozen=True, slots=True)
class DiscountCurve:
    times: tuple[float, ...]
    spot_rates: tuple[float, ...]

    def __post_init__(self):
        grid = _ordered_grid(self.times)
        rates = np.asarray(tuple(self.spot_rates), dtype=float)
        if (
            grid.shape != rates.shape
            or not np.isfinite(rates).all()
            or not np.isfinite(grid * rates).all()
        ):
            raise ValueError("spot rates must be finite and match the maturity grid")
        object.__setattr__(self, "times", tuple(float(t) for t in grid))
        object.__setattr__(self, "spot_rates", tuple(float(r) for r in rates))

    def log_discount(self, maturity):
        t = np.asarray(maturity, dtype=float)
        if not np.isfinite(t).all() or (t < 0).any() or (t > self.times[-1]).any():
            raise ValueError("requested maturity lies outside the curve support")
        return np.interp(t, (0.0, *self.times), np.r_[0.0, -np.array(self.times) * self.spot_rates])

    def discount(self, maturity):
        result = np.exp(self.log_discount(maturity))
        if not np.isfinite(result).all() or (result <= 0).any():
            raise ValueError("discount factor exceeds the float64 range")
        return result

    def spot(self, maturity: float) -> float:
        if maturity <= 0:
            raise ValueError("spot rate requires positive maturity")
        return float(-self.log_discount(maturity) / maturity)

    def forward(self, start: float, end: float) -> float:
        if start >= end:
            raise ValueError("forward end must follow start")
        a, b = self.log_discount([start, end])
        return float((a - b) / (end - start))

    def shocked(self, shifts):
        delta = np.asarray(shifts, dtype=float)
        if delta.ndim != 0 and delta.shape != (len(self.times),):
            raise ValueError("provide a parallel shock or one spot shift per node")
        return DiscountCurve(self.times, tuple(np.asarray(self.spot_rates) + delta))

    def value(self, flows: CashFlows) -> float:
        result = float(self.discount(flows.times) @ np.asarray(flows.amounts))
        if not isfinite(result) or result <= 0:
            raise ValueError("unable to represent the curve-discounted price")
        return result


def _loadings(times, decay):
    x = times / decay
    first = np.divide(-np.expm1(-x), x, out=np.ones_like(x), where=x != 0)
    small = x < 1e-4
    curvature = first - np.exp(-x)
    curvature[small] = x[small] * (0.5 + x[small] * (-1 / 3 + x[small] * (1 / 8 - x[small] / 30)))
    return np.column_stack((np.ones(len(x)), first, curvature))


@dataclass(frozen=True, slots=True)
class NelsonSiegel:
    beta: tuple[float, float, float]
    decay: float
    rmse: float
    condition: float
    at_boundary: bool

    def predict(self, maturities):
        t = np.asarray(maturities, dtype=float)
        if t.ndim != 1 or not np.isfinite(t).all() or (t < 0).any():
            raise ValueError("maturities must be a finite nonnegative vector")
        return _loadings(t, self.decay) @ self.beta


def fit_nelson_siegel(maturities, rates, *, decay_bounds=(0.05, 30.0)) -> NelsonSiegel:
    t, y = _ordered_grid(maturities), np.asarray(rates, dtype=float)
    lo, hi = decay_bounds
    if (
        t.shape != y.shape
        or t.size < 5
        or not np.isfinite(y).all()
        or not isfinite(lo)
        or not isfinite(hi)
        or not 0 < lo < hi
    ):
        raise ValueError(
            "fit requires finite yields, at least five tenors and positive decay bounds"
        )
    if np.ptp(y) <= np.finfo(float).eps * np.max(np.abs(y)):
        raise ValueError("flat curve does not identify Nelson–Siegel decay")

    def profile(z):
        design = _loadings(t, np.exp(z))
        beta, _, rank, singular = np.linalg.lstsq(design, y, rcond=None)
        if rank != 3:
            return np.inf, beta, np.inf
        return float(np.mean((design @ beta - y) ** 2)), beta, float(singular[0] / singular[-1])

    grid = np.linspace(np.log(lo), np.log(hi), 65)
    loss = [profile(point)[0] for point in grid]
    candidates = [(loss[0], grid[0]), (loss[-1], grid[-1])]
    for i, value in enumerate(loss):
        left, right = max(0, i - 1), min(i + 1, len(grid) - 1)
        if value <= min(loss[left], loss[right]) and isfinite(value):
            fit = minimize_scalar(
                lambda z: profile(z)[0],
                bounds=(grid[left], grid[right]),
                method="bounded",
                options={"xatol": 1e-12},
            )
            if fit.success:
                candidates.append((fit.fun, fit.x))
    mse, location = min(candidates)
    if not isfinite(mse):
        raise ValueError("Nelson–Siegel fit has no finite full-rank candidate")
    _, beta, condition = profile(location)
    return NelsonSiegel(
        tuple(float(coef) for coef in beta),
        float(np.exp(location)),
        float(np.sqrt(mse)),
        condition,
        bool(location in (grid[0], grid[-1])),
    )
