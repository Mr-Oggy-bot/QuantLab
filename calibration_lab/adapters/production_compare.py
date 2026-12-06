"""Exact comparison of the production engine with an independent recomputation.

Independence: indices are regenerated here from the documented law (PCG64(seed); moving
block = one ``integers(0, n - l + 1)`` start per output block, truncated last block;
stationary = ``integers(0, n)`` first, then per row ``random() < 1/l`` and on restart
``integers(0, n)``, else the circular successor; iid = ``integers(n, size=n)``) without
importing the production M1 generators, and the production SHA-256 index digest must match.
The moving-block centre is computed by brute-force enumeration over every start position
(not by production's cumulative-weight shortcut). Studentisation uses the lab oracle's
``newey_west_se``; p-values use the oracle's marginal, Romano-Wolf and Holm routines.
"""

from __future__ import annotations

import hashlib

import numpy as np

from ..oracles import multiple_testing as mt
from ..oracles import resampling as rs

RTOL = 1e-12


def regenerate_indices(n, method, block, draws, seed):
    rng = np.random.Generator(np.random.PCG64(seed))
    out = np.empty((draws, n), dtype=np.int64)
    for b in range(draws):
        if method == "moving_block":
            row = []
            for t0 in range(0, n, block):
                s = int(rng.integers(0, n - block + 1))
                row.extend(range(s, s + min(block, n - t0)))
            out[b] = row
        elif method == "stationary":
            i = int(rng.integers(0, n))
            out[b, 0] = i
            for t in range(1, n):
                i = int(rng.integers(0, n)) if rng.random() < 1 / block else (i + 1) % n
                out[b, t] = i
        else:
            out[b] = rng.integers(n, size=n, dtype=np.int64)
    return out


def digest(indices) -> str:
    h = hashlib.sha256()
    for row in indices:
        h.update(row.astype("<i8").tobytes())
    return h.hexdigest()


def moving_centre_bruteforce(x, block):
    n = x.shape[0]
    starts = n - block + 1
    total = np.zeros(x.shape[1])
    for t0 in range(0, n, block):
        length = min(block, n - t0)
        for s in range(starts):
            total += x[s : s + length].sum(axis=0)
    return total / (starts * n)


def recompute(x, method, block, lag, draws, seed, adjustment, idx=None):
    n, k = x.shape
    if idx is None:
        idx = regenerate_indices(n, method, block, draws, seed)
    draws = idx.shape[0]
    centre = moving_centre_bruteforce(x, block) if method == "moving_block" else x.mean(axis=0)
    c = x - centre
    se = np.array([rs.newey_west_se(x[:, j], lag) for j in range(k)])
    t = x.mean(axis=0) / se
    tstar = np.empty((draws, k))
    for b in range(draws):
        sample = c[idx[b]]
        tstar[b] = [sample[:, j].mean() / rs.newey_west_se(sample[:, j], lag) for j in range(k)]
    marginal = rs.marginal_pvalues(t, tstar)
    if adjustment == "romano_wolf":
        adjusted = rs.romano_wolf_adjusted(t, tstar)
    elif adjustment == "holm":
        adjusted = mt.holm_adjusted(marginal)
    else:
        raise ValueError(adjustment)
    return dict(
        digest=digest(idx),
        effect=x.mean(axis=0),
        se=se,
        t=t,
        marginal=marginal,
        adjusted=adjusted,
        tstar=tstar,
        idx=idx,
    )


def compare(engine, x, *, alpha, draws, seed):
    """Return (mismatches, details). ``engine`` is a ``ProductionEngine``."""
    res = engine.run(x, alpha=alpha, draws=draws, seed=seed)
    raw = engine.last
    ref = recompute(
        x, engine.method.value, engine.block, engine.lag, draws, seed, engine.adjustment.value
    )
    bad = []
    if raw.bootstrap_indices_sha256 != ref["digest"]:
        bad.append("index digest differs: production indices are not the documented law")
    o = raw.outcomes
    pairs = {
        "effect": ([v.effect for v in o], ref["effect"]),
        "standard_error": ([v.standard_error for v in o], ref["se"]),
        "statistic": ([v.statistic for v in o], ref["t"]),
        "marginal_p": ([v.marginal_p for v in o], ref["marginal"]),
        "adjusted_p": ([v.adjusted_p for v in o], ref["adjusted"]),
    }
    worst = {}
    for name, (a, b) in pairs.items():
        a, b = np.asarray(a, float), np.asarray(b, float)
        worst[name] = float(np.max(np.abs(a - b) / np.maximum(np.abs(b), 1e-300)))
        if not np.allclose(a, b, rtol=RTOL, atol=0):
            bad.append(f"{name}: max relative difference {worst[name]:.3e}")
    decisions = np.asarray(ref["adjusted"]) <= alpha
    if not np.array_equal(res.rejected, decisions):
        bad.append("decisions differ")
    return bad, dict(worst=worst, decision=raw.decision.value, rejected=int(res.rejected.sum()))


def compare_shared(engine, x, idx, *, alpha):
    """Production fed the lab's own joint index matrix (calibration API v1).

    Per-draw Bartlett HAC: compared with the independent recomputation on the same indices.
    Per-draw iid (experimental): additionally compared with the lab ReferenceEngine
    (``studentize="iid"``) on the same indices -- t, t*, marginal and stepdown p-values,
    decisions and simultaneous lower bounds. Production reports the supplied-index digest.
    """
    from .reference import ReferenceEngine

    res = engine.run(x, alpha=alpha, indices=idx, seed=7, retain_bootstrap=True)
    cal = engine.last_calibration
    raw = engine.last
    bad = []
    if cal.diagnostics.resampling_source != "supplied_joint_indices":
        bad.append(f"resampling source {cal.diagnostics.resampling_source!r}")
    if raw.bootstrap_indices_sha256 != digest(idx):
        bad.append("supplied-index digest differs")
    worst = {}

    def check(name, a, b):
        a, b = np.asarray(a, float), np.asarray(b, float)
        worst[name] = float(np.max(np.abs(a - b) / np.maximum(np.abs(b), 1e-300)))
        if a.shape != b.shape or not np.allclose(a, b, rtol=RTOL, atol=0):
            bad.append(f"{name}: max relative difference {worst[name]:.3e}")

    def check_draws(name, a, b, t_prod, t_ref):
        # Centred draws t* pass through zero, so an elementwise relative error is
        # ill-conditioned there (first run at ffeeae8: max abs diff 7.5e-15 reported as a
        # 3.3e-11 relative error at a draw of 2.1e-5; file
        # production_comparison_ffeeae8_attempt1_elementwise_tstar.txt). The same 1e-12
        # tolerance is applied normwise: max|a - b| / max|b|. What the p-values use, the
        # exceedance relations t*_bj >= t_j, must agree exactly.
        a, b = np.asarray(a, float), np.asarray(b, float)
        norm = float(np.max(np.abs(a - b)) / np.max(np.abs(b)))
        worst[name + "_normwise"] = norm
        if a.shape != b.shape or not norm <= RTOL:
            bad.append(f"{name}: normwise relative difference {norm:.3e}")
        if not np.array_equal(a >= np.asarray(t_prod), b >= np.asarray(t_ref)):
            bad.append(f"{name}: exceedance relations differ")

    if engine.studentize == "hac_bartlett_per_draw":
        ref = recompute(
            x,
            engine.method.value,
            engine.block,
            engine.lag,
            None,
            None,
            engine.adjustment.value,
            idx=idx,
        )
        check("statistic", res.t, ref["t"])
        check_draws("tstar", res.tstar, ref["tstar"], res.t, ref["t"])
        check("marginal_p", res.marginal_p, ref["marginal"])
        check("adjusted_p", res.adjusted_p, ref["adjusted"])
        decisions = np.asarray(ref["adjusted"]) <= alpha
    elif engine.studentize == "iid_per_draw_experimental":
        lab = ReferenceEngine().run(x, alpha=alpha, studentize="iid", indices=idx)
        check("statistic", res.t, lab.t)
        check_draws("tstar", res.tstar, lab.tstar, res.t, lab.t)
        check("marginal_p", res.marginal_p, lab.marginal_p)
        if engine.adjustment.value == "romano_wolf":
            check("adjusted_p", res.adjusted_p, lab.adjusted_p)
            decisions = lab.rejected
            check("simultaneous_lower_bounds", res.lower_bounds, lab.lower_bounds)
        else:
            adj = mt.holm_adjusted(lab.marginal_p)
            check("adjusted_p", res.adjusted_p, adj)
            decisions = adj <= alpha
    else:
        raise ValueError(f"no independent reference for {engine.studentize!r}")
    if not np.array_equal(res.rejected, decisions):
        bad.append("decisions differ")
    return bad, dict(worst=worst, decision=raw.decision.value, rejected=int(res.rejected.sum()))
