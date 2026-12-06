"""Calibration metrics. The **replication** (one simulated market) is the unit of analysis.

Per replication r and arm, over the frozen family F_r (abstentions included and reported):
* V_r = # rejected hypotheses whose oriented truth theta_j * dir_j <= 0 (false discoveries);
* S_r = # rejected hypotheses with oriented truth > 0;
* R_r = V_r + S_r;
* FDP_r = V_r / max(R_r, 1). This is a within-experiment proportion: a random variable,
  not an error rate.

Across R replications:
* FWER = P(V >= 1), estimated by the fraction of replications with V_r >= 1 (Wilson CI);
* FDR = E[FDP], estimated by the mean of FDP_r. Its Monte Carlo SE is sd(FDP_r) / sqrt(R),
  with a normal interval truncated to [0, 1];
* empirical type-I error per hypothesis = sum_r V_r / sum_r #(true nulls in F_r). This is
  reported but **not** given a binomial CI, because hypotheses within a market are dependent;
  a cluster (replication-level) bootstrap gives its interval;
* any-true-discovery power = P(S >= 1 | F contains >= 1 false null);
* average power = mean over replications of S_r / #(false nulls in F_r) (defined where the
  denominator is positive);
* mechanism recovery = mean over replications of (# distinct representable mechanisms with a
  true rejection) / (# representable mechanisms);
* duplicate discovery rate = mean of (S_r - distinct mechanisms among true rejections) /
  max(R_r, 1);
* abstention rate = mean fraction of the frozen family that abstained, plus the fraction of
  replications in which the arm abstained entirely (ineligible);
* simultaneous coverage = P(L_j <= oriented theta_j for all non-abstaining j in F); marginal
  coverage = mean over hypotheses (cluster-bootstrap CI);
* cost = mean CPU seconds per replication.

Conditional performance: FWER is also reported conditional on k0 = # true nulls in the
frozen family (strata k0 = 0, 1..m), because selection makes the family random.
"""

from __future__ import annotations

import math
from collections import defaultdict

import numpy as np

Z95 = 1.959963984540054


def wilson(successes: int, n: int, z: float = Z95) -> tuple[float, float]:
    if n == 0:
        return (math.nan, math.nan)
    p = successes / n
    denom = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / denom
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / denom
    return (max(0.0, centre - half), min(1.0, centre + half))


def score_outcome(outcome, theta: np.ndarray, candidates, representable=None) -> dict:
    """One replication, one arm -> a flat record (JSON-serialisable).

    ``representable``: when given, only these mechanism labels count as recovered. A composite
    label such as A4's 'M1+M2' is a true discovery (theta > 0) but not the recovery of a
    distinct mechanism (pilot v1 defect: recovery 1.311 > 1 in A4_incremental)."""
    sel = outcome.selected
    oriented = theta[sel] * outcome.direction
    false_null = oriented > 0
    rej = outcome.rejected
    abst = outcome.abstained
    v = int(np.sum(rej & ~false_null))
    s = int(np.sum(rej & false_null))
    mech = [candidates[j].mechanism for j in sel]
    allowed = None if representable is None else set(representable)
    true_mechs = sorted(
        {
            mech[i]
            for i in range(sel.size)
            if rej[i] and false_null[i] and mech[i] and (allowed is None or mech[i] in allowed)
        }
    )
    live = ~abst
    lb = outcome.lower_bound
    covered = (lb <= oriented) | ~np.isfinite(lb)
    return {
        "arm": outcome.arm,
        "status": outcome.status,
        "family": int(sel.size),
        "abstained": int(abst.sum()),
        "true_nulls": int(np.sum(~false_null)),
        "false_nulls": int(np.sum(false_null)),
        "V": v,
        "S": s,
        "R": v + s,
        "mechanisms_recovered": true_mechs,
        "covered_all": bool(np.all(covered[live])) if live.any() else None,
        "covered_count": int(np.sum(covered[live])),
        "covered_eligible": int(live.sum()),
        "simultaneous": bool(outcome.simultaneous),
        "seconds": float(outcome.seconds),
        "selected": [candidates[j].name for j in sel],
        "direction": [int(x) for x in outcome.direction],
        "rejected": [bool(x) for x in rej],
    }


def summarize(records: list[dict], representable: int) -> dict:
    """Aggregate replication records of one (environment, arm)."""
    n = len(records)
    if n == 0:
        return {"replications": 0}
    fw = sum(r["V"] >= 1 for r in records)
    fdp = np.array([r["V"] / max(r["R"], 1) for r in records])
    with_false = [r for r in records if r["false_nulls"] > 0]
    any_true = sum(r["S"] >= 1 for r in with_false)
    avg_power = [r["S"] / r["false_nulls"] for r in with_false]
    recov = (
        [len(r["mechanisms_recovered"]) / representable for r in records] if representable else []
    )
    dup = [(r["S"] - len(r["mechanisms_recovered"])) / max(r["R"], 1) for r in records]
    cov = [r for r in records if r["covered_all"] is not None]
    by_k0 = defaultdict(lambda: [0, 0])
    for r in records:
        by_k0[r["true_nulls"]][0] += r["V"] >= 1
        by_k0[r["true_nulls"]][1] += 1
    fdr_se = float(fdp.std(ddof=1) / math.sqrt(n)) if n > 1 else math.nan
    out = {
        "replications": n,
        "fwer": fw / n,
        "fwer_wilson95": wilson(fw, n),
        "fdr": float(fdp.mean()),
        "fdr_mc_se": fdr_se,
        "fdr_normal95": (max(0.0, fdp.mean() - Z95 * fdr_se), min(1.0, fdp.mean() + Z95 * fdr_se)),
        "fdp_quantiles": [float(q) for q in np.quantile(fdp, [0.5, 0.9, 0.99])],
        "per_hypothesis_type1": (
            sum(r["V"] for r in records) / max(1, sum(r["true_nulls"] for r in records))
        ),
        "power_any": any_true / len(with_false) if with_false else None,
        "power_any_wilson95": wilson(any_true, len(with_false)) if with_false else None,
        "power_average": float(np.mean(avg_power)) if avg_power else None,
        "replications_with_false_null_frozen": len(with_false),
        "mechanism_recovery": float(np.mean(recov)) if recov else None,
        "duplicate_rate": float(np.mean(dup)),
        "abstention_rate": float(
            np.mean([r["abstained"] / r["family"] if r["family"] else 0.0 for r in records])
        ),
        "ineligible_rate": sum(r["status"] != "ok" for r in records) / n,
        "simultaneous_coverage": (sum(r["covered_all"] for r in cov) / len(cov)) if cov else None,
        "simultaneous_coverage_wilson95": wilson(sum(r["covered_all"] for r in cov), len(cov))
        if cov
        else None,
        "marginal_coverage": (
            sum(r["covered_count"] for r in cov) / max(1, sum(r["covered_eligible"] for r in cov))
        )
        if cov
        else None,
        "fwer_by_true_nulls_in_family": {
            str(k): {"fwer": a / b, "n": b} for k, (a, b) in sorted(by_k0.items())
        },
        "seconds_mean": float(np.mean([r["seconds"] for r in records])),
    }
    return out
