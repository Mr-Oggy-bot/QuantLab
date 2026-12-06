"""Exact production-vs-independent comparison (Task 2). Deterministic; not a calibration.

Usage: python -m calibration_lab.compare_production   (subject src on PYTHONPATH)
Prints one line per case and a final ``RESULT`` line; exit 1 on any mismatch.
"""

from __future__ import annotations

import itertools
import sys

import numpy as np

from .adapters import production_compare as pc
from .adapters.fixtures import HAND
from .adapters.production import ProductionEngine, load_subject
from .environments import ENVIRONMENTS
from .oracles import multiple_testing as mt
from .oracles import resampling as rs

ENVS = ("N1_iid_gaussian", "N3_garch", "N8_overlapping_horizon", "A1_moderate")
DESIGNS = (("moving", 10, 5), ("stationary", 10, 5), ("moving", 5, 2), ("iid", 1, 0))
ADJUST = ("romano_wolf", "holm")


def kernel_checks(tst) -> list[str]:
    bad = []
    # Contract example (CODEX_M6_STATISTICAL_CONTRACT.md): observed (3,2,2), 4 draws.
    draws = np.array([[4, 0, 0], [0, 3, 0], [0, 0, 2], [0, 0, 0]], float)
    obs = np.array([3.0, 2.0, 2.0])
    if not np.array_equal(tst.romano_wolf(obs, draws).adjusted, [0.6, 0.6, 0.6]):
        bad.append("contract stepdown example")
    if not np.array_equal(rs.romano_wolf_adjusted(obs, draws), [0.6, 0.6, 0.6]):
        bad.append("oracle disagrees with the contract stepdown example")
    # Lab hand fixtures with finite statistics, through the production stepdown kernel.
    for fx in HAND:
        if not np.isfinite(fx.t).all():
            continue  # production abstains family-wide on a degenerate column (policy)
        d = fx.oriented
        tstar = d[fx.indices].mean(axis=1) - d.mean(axis=0)
        got = tst.romano_wolf(fx.t, tstar).adjusted
        if not np.allclose(got, fx.adjusted_p, rtol=1e-12, atol=0):
            bad.append(f"{fx.name}: production stepdown {got} != {fx.adjusted_p}")
    # Holm on random p-vectors against the lab oracle.
    rng = np.random.default_rng(6062027)
    for _ in range(200):
        p = rng.integers(0, 1001, rng.integers(1, 21)) / 1000
        if not np.allclose(
            tst.adjust_pvalues(p, tst.Adjustment.HOLM), mt.holm_adjusted(p), rtol=1e-14, atol=0
        ):
            bad.append("holm adjustment differs")
            break
    return bad


def shared_index_cases():
    """Calibration API v1: production consumes the lab's own joint index matrix."""
    from .adapters.production import load_calibration

    if load_calibration() is None:
        print("SHARED INDICES: subject has no calibration API (NOT EXECUTED)")
        return 0, []
    cases, failures = 0, []
    designs = (
        ("stationary_sb10", lambda n, b, r: rs.stationary_bootstrap_indices(n, 10.0, b, r)),
        ("circular_l10", lambda n, b, r: rs.circular_block_indices(n, 10, b, r)),
        ("iid", lambda n, b, r: rs.iid_indices(n, b, r)),
    )
    modes = ("hac_bartlett_per_draw", "iid_per_draw_experimental")
    for (e, env), (dname, gen), mode, adj in itertools.product(
        enumerate(ENVS), designs, modes, ADJUST
    ):
        rng = np.random.default_rng(2000 + e)
        x = ENVIRONMENTS[env](rng, 600, 3, 20).scores
        x = x * np.where(x.mean(axis=0) >= 0, 1.0, -1.0)  # fixture orientation only
        idx = gen(600, 199, rng)
        # Uniform-marginal index laws (stationary, circular, iid) are centred by the sample
        # mean, which is production's rule for its stationary plan; lag 5 < block 10.
        eng = ProductionEngine(
            method="stationary", block=10, lag=5, adjustment=adj, studentize=mode
        )
        bad, info = pc.compare_shared(eng, x, idx, alpha=0.05)
        cases += 1
        print(
            f"SHARED {env} {dname} {mode} {adj}: decision={info['decision']} "
            f"rejected={info['rejected']} worst_rel={max(info['worst'].values()):.2e} "
            f"{'OK' if not bad else 'MISMATCH ' + '; '.join(bad)}"
        )
        failures += [f"shared {env}/{dname}/{mode}/{adj}: {b}" for b in bad]
    return cases, failures


def main() -> int:
    tst = load_subject()
    failures = kernel_checks(tst)
    print(f"KERNEL CHECKS mismatches={len(failures)}", *failures, sep="\n  ")
    cases = 0
    for (e, env), (method, block, lag), adj in itertools.product(enumerate(ENVS), DESIGNS, ADJUST):
        rng = np.random.default_rng(1000 + e)
        x = ENVIRONMENTS[env](rng, 600, 3, 20).scores
        x = x * np.where(x.mean(axis=0) >= 0, 1.0, -1.0)  # fixture orientation only
        eng = ProductionEngine(method=method, block=block, lag=lag, adjustment=adj)
        bad, info = pc.compare(eng, x, alpha=0.05, draws=199, seed=4242 + e)
        cases += 1
        print(
            f"CASE {env} {method} l={block} q={lag} {adj}: decision={info['decision']} "
            f"rejected={info['rejected']} worst_rel={max(info['worst'].values()):.2e} "
            f"{'OK' if not bad else 'MISMATCH ' + '; '.join(bad)}"
        )
        failures += [f"{env}/{method}/{adj}: {b}" for b in bad]
    # One case at the production draw count used by the proposal (B = 999).
    x = ENVIRONMENTS["N8_overlapping_horizon"](np.random.default_rng(7), 1000, 3, 20).scores
    eng = ProductionEngine(method="moving", block=10, lag=5, adjustment="romano_wolf")
    bad, info = pc.compare(eng, x, alpha=0.05, draws=999, seed=99)
    cases += 1
    print(
        f"CASE N8 n=1000 B=999 moving l=10 q=5 romano_wolf: worst_rel="
        f"{max(info['worst'].values()):.2e} {'OK' if not bad else 'MISMATCH ' + '; '.join(bad)}"
    )
    failures += bad
    shared = shared_index_cases()
    cases += shared[0]
    failures += shared[1]
    print(
        f"RESULT {cases} end-to-end cases, {len(failures)} mismatches "
        f"(rtol {pc.RTOL}; p-values and index digests exact)"
    )
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
