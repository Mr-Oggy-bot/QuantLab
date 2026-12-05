"""Design calculations for the M6 / False Alpha Challenge refinement (no simulation).

Usage: python audit_lab/design_calcs.py OUTFILE

1. Power of a one-sided IC test against weak alternatives, normal approximation:
   power = Phi(rho * sqrt(n_eff) - z_{alpha/k}), Bonferroni-style per-hypothesis level as a
   conservative stand-in for Romano-Wolf with k frozen candidates (Romano-Wolf is at least
   as powerful). n_eff = validation periods x effective independent instruments.
2. Exact operating characteristic of the preregistration rule
   "pass if the Wilson 95% upper bound of the empirical FWER <= 0.08":
   P(pass | true p, R) = sum_x Binom(x; R, p) 1{WilsonUpper(x, R) <= 0.08}.
3. Wilson half-widths for the Monte Carlo error of rate estimates.
Pure Python (math only); exact binomial sums.
"""

import math
import sys
from pathlib import Path

Z95 = 1.959963984540054


def phi(x):
    return 0.5 * (1 + math.erf(x / math.sqrt(2)))


def z_upper(alpha):
    lo, hi = -10.0, 10.0
    for _ in range(200):
        mid = (lo + hi) / 2
        if 1 - phi(mid) > alpha:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def wilson_upper(x, n, z=Z95):
    p = x / n
    centre = p + z * z / (2 * n)
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return (centre + half) / (1 + z * z / n)


def binom_pmf(x, n, p):
    return math.exp(
        math.lgamma(n + 1)
        - math.lgamma(x + 1)
        - math.lgamma(n - x + 1)
        + x * math.log(p)
        + (n - x) * math.log1p(-p)
    )


def p_pass(p, n, bound=0.08):
    return sum(binom_pmf(x, n, p) for x in range(n + 1) if wilson_upper(x, n) <= bound)


def main(outfile):
    out = ["# 1. Power, one-sided alpha = 0.05 family-wise, Bonferroni over k (conservative)"]
    out.append("rho  periods  instruments  n_eff  k=1  k=5  k=20")
    for rho in (0.02, 0.05, 0.10):
        for periods in (252, 504, 1260):
            for inst in (1, 10):
                n = periods * inst
                cells = [phi(rho * math.sqrt(n) - z_upper(0.05 / k)) for k in (1, 5, 20)]
                out.append(
                    f"{rho:.2f} {periods:5d} {inst:3d} {n:6d}  "
                    + "  ".join(f"{c:.3f}" for c in cells)
                )
    out.append("")
    out.append("# 2. P(pass 'Wilson upper <= 0.08') by true FWER p and replications R")
    ps = (0.02, 0.03, 0.04, 0.05, 0.06, 0.07, 0.08, 0.10)
    out.append("R     " + "  ".join(f"p={p:.2f}" for p in ps))
    for n in (200, 300, 500, 800, 1000, 2000):
        out.append(f"{n:5d} " + "  ".join(f"{p_pass(p, n):6.3f}" for p in ps))
    out.append("")
    out.append("# 3. Wilson 95% half-width at observed rate p_hat")
    for n in (200, 500, 1000, 2000):
        row = []
        for p in (0.01, 0.05, 0.10, 0.50):
            x = round(p * n)
            lo_p = x / n
            centre = (lo_p + Z95**2 / (2 * n)) / (1 + Z95**2 / n)
            row.append(f"p={p:.2f}:{wilson_upper(x, n) - centre:.4f}")
        out.append(f"R={n:5d}  " + "  ".join(row))
    text = "\n".join(out) + "\n"
    with Path(outfile).open("x", encoding="utf-8") as fh:
        fh.write(text)
    print(text)


if __name__ == "__main__":
    main(sys.argv[1])
