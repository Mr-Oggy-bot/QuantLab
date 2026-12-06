"""Power, sample-size and gate operating characteristics for the False Alpha Challenge.

Usage: python -m calibration_lab.design OUTFILE

All probabilities are exact binomial sums or one-dimensional numerical integrals, not
simulations. Where an approximation is used, it is named.

Gate. An arm passes the error-control gate on a null family if the Wilson 95% upper bound of
its replication-level FWER estimate is <= ``bound`` (candidate 0.08). This is an empirical
tolerance, **not** a proof that FWER <= 0.05.

Power approximation (A1-type alternatives). The frozen-direction pooled score of a signal
with information coefficient rho over N independent instruments has a mean of sigma rho and
a variance of about sigma^2 (1 + rho^2) / N. The one-sided test on n_a assessment periods
therefore has noncentrality lambda = rho sqrt(N n_a / (1 + rho^2)).

End-to-end detection requires both:
1. **selection with the correct sign**: the signal ranks in the top m of K by abs(t) on n_d
   discovery periods, with t > 0. The K - 1 null t's are taken as independent N(0, 1). This
   is an approximation: the nulls share the return series.
2. **assessment rejection** at the multiplicity-adjusted level. The Bonferroni level alpha/m
   gives a lower bound for Romano–Wolf and Holm; the unadjusted level alpha gives an upper
   bound (arm B).
"""

from __future__ import annotations

import math
import sys

import numpy as np
from scipy import integrate
from scipy.stats import binom, norm

from .metrics import wilson


def wilson_upper(x: int, n: int) -> float:
    return wilson(x, n)[1]


def max_passing_count(n: int, bound: float) -> int:
    """Largest x with Wilson upper(x, n) <= bound (-1 if none)."""
    lo, hi = -1, n
    while lo < hi:  # Wilson upper is increasing in x
        mid = (lo + hi + 1) // 2
        if wilson_upper(mid, n) <= bound:
            lo = mid
        else:
            hi = mid - 1
    return lo


def gate_pass_probability(true_rate: float, n: int, bound: float = 0.08) -> float:
    x = max_passing_count(n, bound)
    return float(binom.cdf(x, n, true_rate)) if x >= 0 else 0.0


def joint_pass(probabilities) -> dict:
    p = np.asarray(probabilities, float)
    return {
        "independent": float(np.prod(p)),
        "frechet_lower": float(max(0.0, 1 - np.sum(1 - p))),
        "frechet_upper": float(p.min()),
    }


def noncentrality(ic: float, instruments: int, periods: int) -> float:
    return ic * math.sqrt(instruments * periods / (1 + ic * ic))


def selection_probability(
    ic: float, instruments: int, discovery: int, pool: int, frozen: int
) -> float:
    """P(signal in top ``frozen`` of ``pool`` by abs(t) on discovery, with t > 0)."""
    lam = noncentrality(ic, instruments, discovery)

    def integrand(x):
        q = 2 * norm.sf(abs(x))  # P(a null |t| exceeds |x|)
        return norm.pdf(x - lam) * binom.cdf(frozen - 1, pool - 1, q)

    val, _ = integrate.quad(integrand, 0, lam + 12, limit=200)
    return float(val)


def assessment_power(ic: float, instruments: int, assessment: int, level: float) -> float:
    return float(norm.sf(norm.isf(level) - noncentrality(ic, instruments, assessment)))


def end_to_end_power(ic, instruments, discovery, assessment, pool, frozen, alpha=0.05) -> dict:
    sel = selection_probability(ic, instruments, discovery, pool, frozen)
    return {
        "selection": sel,
        "lower_bonferroni": sel * assessment_power(ic, instruments, assessment, alpha / frozen),
        "upper_unadjusted": sel * assessment_power(ic, instruments, assessment, alpha),
    }


def replications_for_halfwidth(p: float, halfwidth: float, z: float = 1.959963984540054) -> int:
    """Smallest R with Wilson half-width <= halfwidth at proportion p (search)."""
    r = 10
    while True:
        lo, hi = wilson(round(p * r), r)
        if (hi - lo) / 2 <= halfwidth:
            return r
        r += 10


def contains_nominal_probability(true_rate: float, n: int, nominal: float = 0.05) -> float:
    """P(the Wilson 95% interval of X ~ Bin(n, true_rate) contains ``nominal``): the M6
    acceptance wording 'empirical size within MC error of nominal', per family."""
    xs = [x for x in range(n + 1) if wilson(x, n)[0] <= nominal <= wilson(x, n)[1]]
    return float(sum(binom.pmf(x, n, true_rate) for x in xs))


def at_least(k: int, families: int, p: float) -> float:
    """P(at least k of ``families`` independent families pass), each passing w.p. p."""
    return float(binom.sf(k - 1, families, p))


def report() -> str:
    lines = []
    w = lines.append
    w("# Design calculations (calibration_lab.design)")
    w("")
    w("## 1. Error-control gate: P(pass) = P(Wilson95 upper <= bound), exact binomial")
    for bound in (0.07, 0.08):
        w(f"bound = {bound}")
        w(
            "R      x_max  "
            + "  ".join(f"p={p:.3f}" for p in (0.03, 0.04, 0.05, 0.06, 0.07, 0.08, 0.10))
        )
        for n in (100, 200, 500, 1000, 2000):
            x = max_passing_count(n, bound)
            probs = "  ".join(
                f"{gate_pass_probability(p, n, bound):7.3f}"
                for p in (0.03, 0.04, 0.05, 0.06, 0.07, 0.08, 0.10)
            )
            w(f"{n:<6} {x:<6} {probs}")
        w("")
    w("## 2. Joint acceptance over the gating null families (true FWER 0.05 in each)")
    for n in (200, 500, 1000, 2000):
        p = gate_pass_probability(0.05, n, 0.08)
        for fam in (5, 7):
            j = joint_pass([p] * fam)
            w(
                f"R={n:<5} families={fam}  per-family {p:.3f}  independent {j['independent']:.3f}  "
                f"Frechet lower {j['frechet_lower']:.3f}  upper {j['frechet_upper']:.3f}"
            )
    w("")
    w("## 3. Wilson half-width of a proportion at R replications")
    for p in (0.05, 0.5, 0.8):
        w(
            f"p={p}: "
            + "  ".join(
                f"R={n}: {(wilson(round(p * n), n)[1] - wilson(round(p * n), n)[0]) / 2:.4f}"
                for n in (200, 500, 1000, 2000)
            )
        )
    w(f"R needed for half-width 0.01 at p = 0.05: {replications_for_halfwidth(0.05, 0.01)}")
    w(f"R needed for half-width 0.03 at p = 0.80: {replications_for_halfwidth(0.80, 0.03)}")
    w("")
    w("## 4. End-to-end power (selection with correct sign x assessment rejection)")
    w("Approximation: independent null t's in discovery; Bonferroni lower / unadjusted upper bound")
    w("ic     N   n_d   n_a   K   m   lambda_a  P(select)  power_lower  power_upper")
    for ic in (0.02, 0.05, 0.10):
        for instruments in (1, 10, 50):
            for nd, na in ((500, 500), (1000, 1000)):
                for pool, m in ((50, 5), (50, 20), (200, 20)):
                    e = end_to_end_power(ic, instruments, nd, na, pool, m)
                    w(
                        f"{ic:<6} {instruments:<3} {nd:<5} {na:<5} {pool:<3} {m:<3} "
                        f"{noncentrality(ic, instruments, na):8.2f}  {e['selection']:9.3f}  "
                        f"{e['lower_bonferroni']:11.3f}  {e['upper_unadjusted']:11.3f}"
                    )
    w("")
    w("## 5. Sensitivity of assessment power to family size m (selection ignored), N=10, n_a=500")
    for ic in (0.02, 0.05, 0.10):
        w(
            f"ic={ic}: "
            + "  ".join(
                f"m={m}: {assessment_power(ic, 10, 500, 0.05 / m):.3f}" for m in (1, 5, 20, 50, 100)
            )
        )
    w("")
    w("## 6. Pooled gate over F = 7 gating families (all at the same true FWER p)")
    w("P(pass) = P(Wilson95 upper of the pooled count <= bound), n = 7 R")
    rates = (0.04, 0.05, 0.055, 0.06, 0.065, 0.07)
    w("R     bound   " + "  ".join(f"p={p:.3f}" for p in rates))
    for n in (500, 1000, 2000):
        for bound in (0.06, 0.065, 0.07):
            w(
                f"{n:<5} {bound:<6}  "
                + "  ".join(f"{gate_pass_probability(p, 7 * n, bound):7.3f}" for p in rates)
            )
    w("")
    w("## 7. 'Size within MC error' (Wilson 95% contains 0.05), per family and >= 3 of 7")
    w("R     " + "  ".join(f"p={p:.3f}" for p in rates))
    for n in (500, 1000, 2000):
        per = [contains_nominal_probability(p, n) for p in rates]
        w(f"{n:<5} per-family " + "  ".join(f"{q:7.3f}" for q in per))
        w(f"{n:<5} >=3 of 7   " + "  ".join(f"{at_least(3, 7, q):7.3f}" for q in per))
        w(f"{n:<5} all 7      " + "  ".join(f"{at_least(7, 7, q):7.3f}" for q in per))
    w("")
    lines.extend(c2_section())
    return "\n".join(lines) + "\n"


def joint_e1_e2(rates, n: int, e1: float = 0.08, e2: float = 0.065) -> float:
    """Exact P(every family passes E1 AND the pooled count passes E2), independent families
    with true FWERs ``rates`` and n replications each (convolution of truncated binomials)."""
    xmax, pooled_max = max_passing_count(n, e1), max_passing_count(len(rates) * n, e2)
    dist = np.array([1.0])
    for p in rates:
        pmf = binom.pmf(np.arange(xmax + 1), n, p)  # E1 pass region of this family
        dist = np.convolve(dist, pmf)
    return float(dist[: pooled_max + 1].sum())


def c2_section() -> list[str]:
    """Section 8 (lab 0.5.0): the revised C2 design with F = 8 gating families (N1-N8)."""
    out = ["## 8. C2: F = 8 gating families, E1 per family (0.08) and E2 pooled (0.065)"]
    rates = (0.04, 0.05, 0.055, 0.06, 0.065, 0.07, 0.08, 0.09, 0.10)
    out.append("R     quantity             " + "  ".join(f"p={p:.3f}" for p in rates))
    for n in (1000, 2000, 3000):
        e1 = [gate_pass_probability(p, n, 0.08) for p in rates]
        out.append(f"{n:<5} E1 one family        " + "  ".join(f"{q:7.3f}" for q in e1))
        out.append(f"{n:<5} E1 all 8 (indep.)    " + "  ".join(f"{q**8:7.3f}" for q in e1))
        e2 = [gate_pass_probability(p, 8 * n, 0.065) for p in rates]
        out.append(f"{n:<5} E2 pooled (all at p) " + "  ".join(f"{q:7.3f}" for q in e2))
        both = [joint_e1_e2([p] * 8, n) for p in rates]
        out.append(f"{n:<5} E1 and E2 (all at p) " + "  ".join(f"{q:7.3f}" for q in both))
    out.append("")
    bad = (0.06, 0.07, 0.08, 0.09, 0.10, 0.12)
    out.append("One family at the stated rate, seven at 0.05: P(accept) = P(E1 and E2), exact")
    out.append("R     " + "  ".join(f"bad={b:.2f}" for b in bad))
    for n in (1000, 2000, 3000):
        out.append(f"{n:<5} " + "  ".join(f"{joint_e1_e2([0.05] * 7 + [b], n):8.3f}" for b in bad))
    out.append("One family at the stated rate, seven at 0.04 (pooled cannot rescue it):")
    out.append("2000  " + "  ".join(f"{joint_e1_e2([0.04] * 7 + [b], 2000):8.3f}" for b in bad))
    return out


if __name__ == "__main__":
    text = report()
    with open(sys.argv[1], "x", encoding="utf-8") as fh:
        fh.write(text)
    print(text)
