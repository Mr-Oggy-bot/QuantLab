"""P-02 end-to-end experiment: family-wide abstention through freeze_family -> assess_family.

Usage: python -m calibration_lab.e2e_abstention OUTFILE [REPLICATIONS]
(subject ``src`` on PYTHONPATH; exploratory; development root seed 6062026).

Design (fixed before running; lab commit recorded in the output):
* A in {1, 2, 3, 5, 10} instruments; P = 20 candidate signals, iid N(0, 1); returns
  r_{t+1} = 0.2 e_{t+1} + b * signal0_t. Scenario "null": b = 0. Scenario "alt": b = 0.02
  (IC about 0.0995 for signal0 only; the other 19 signals are null).
* Discovery, validation and assessment are three independent markets of T = 300 periods
  (unplanned ordinal partitions: the "independent synthetic partitioning" design option).
* Search: the subject's ``discover`` (exhaustive, terminals only) into a fresh anchored
  ledger; the family is the first k = min(20, ranked) candidates; ``freeze_family`` with a
  moving-block Romano-Wolf plan (l = 10, q = 5, B = 199, alpha 0.05, span 0).
* Recorded per replication: decision and reason, k, the number of frozen candidates whose
  constrained validation slope is 0 on every instrument ("zeroed"), rejections, and whether
  signal0 was selected and rejected.

PREDICTION (derived in M6_PRODUCTION_CALIBRATION.md §3.1, written before running): under the
null, P(family numerical_failure) ~= 1 - (1 - 0.5^A)^k, i.e. ~1.00, 0.997, 0.93, 0.47 and 0.02
for A = 1, 2, 3, 5, 10 when k = 20; abstention occurs iff at least one candidate is zeroed.
Under "alt", power_any is bounded above by 1 - P(abstention) at the same A.
"""

from __future__ import annotations

import json
import sys
import tempfile
import time
from pathlib import Path

import numpy as np

from .metrics import wilson

ROOT_SEED = 6062026
AS = (1, 2, 3, 5, 10)
SIGNALS, T, B_EFFECT = 20, 300, 0.02


def _market(rng, a, b, role, api):
    signal = rng.normal(size=(T, a, SIGNALS))
    r = 0.2 * rng.normal(size=(T, a))
    r[1:] += b * signal[:-1, :, 0]
    clock = np.arange(T)
    return api["MarketData"].from_observations(
        api["Observations"](r, signal, clock, clock), partition=role
    )


def _api():
    from quantlab.discovery.partitions import PartitionRole
    from quantlab.falsification import family
    from quantlab.falsification import testing as tst

    from quantlab.discovery.ledger import Ledger
    from quantlab.discovery.market import MarketData
    from quantlab.discovery.search import Budget, discover
    from quantlab.observations import Observations

    return dict(
        Ledger=Ledger,
        MarketData=MarketData,
        PartitionRole=PartitionRole,
        Budget=Budget,
        discover=discover,
        family=family,
        tst=tst,
        Observations=Observations,
    )


def replicate(api, a, scenario, rep, tmp):
    ss = np.random.SeedSequence([ROOT_SEED, a, 0 if scenario == "null" else 1, rep])
    m, boot = ss.spawn(2)
    rng = np.random.default_rng(m)
    b = 0.0 if scenario == "null" else B_EFFECT
    role = api["PartitionRole"]
    disc = _market(rng, a, b, role.DISCOVERY, api)
    val = _market(rng, a, b, role.VALIDATION, api)
    ass = _market(rng, a, b, role.ASSESSMENT, api)
    path = Path(tmp) / f"ledger_{a}_{scenario}_{rep}.jsonl"
    with api["Ledger"](path) as ledger:
        search = api["discover"](
            disc,
            ledger,
            algorithm="exhaustive",
            seed=int(rep),
            budget=api["Budget"](SIGNALS + 4, 1_000_000, 3, 0.8, 0.1),
            code_version="lab-e2e-abstention",
            horizon=1,
            terminals_only=True,
        )
        anchor = ledger.anchor
    fam_mod, tst = api["family"], api["tst"]
    k = min(tst.MAX_TESTS, len(search.ranked))
    seeds = [int(x) for x in np.random.default_rng(boot).integers(0, 2**62, size=4)]
    plan = tst.TestPlan(
        tst.Adjustment.ROMANO_WOLF,
        tst.Dependence.STATIONARY_WEAK,
        0.05,
        "lab e2e: three independent synthetic markets",
        fam_mod.ESTIMAND,
        bootstrap=tst.BootstrapPlan(tst.Resampling.MOVING, seeds[0], 199, 10, 5),
    )
    cohort = fam_mod.EvaluationCohort(
        f"e2e-{a}-{scenario}-{rep}", tuple(range(T - 1)), disc.instruments
    )
    frozen = fam_mod.freeze_family(
        search,
        path,
        anchor,
        disc,
        val,
        cohort,
        selected=k,
        dataset_id="lab-e2e",
        protocol_sha256="e" * 64,
        test_plan=plan,
        data_seed_roots=tuple(seeds[1:]),
    )
    zeroed = sum(all(s == 0.0 for s in c.validation_slope) for c in frozen.candidates)
    inputs = [c.inputs for c in frozen.candidates]
    true_idx = [i for i, x in enumerate(inputs) if x == ("signal0",)]
    report = fam_mod.assess_family(frozen, ass)
    st = report.statistical
    rejected = [o.meets_alpha for o in st.outcomes] if st.outcomes else [False] * k
    return {
        "A": a,
        "scenario": scenario,
        "rep": rep,
        "k": k,
        "zeroed": zeroed,
        "decision": st.decision.value,
        "reason": st.reason,
        "rejections": int(sum(rejected)),
        "true_selected": bool(true_idx),
        "true_rejected": bool(true_idx and rejected[true_idx[0]]),
        "false_rejections": int(sum(r for i, r in enumerate(rejected) if i not in true_idx)),
    }


def main(outfile: str, reps: int = 200) -> int:
    api = _api()
    rows, lines = [], []
    t0 = time.perf_counter()
    with tempfile.TemporaryDirectory() as tmp:
        for a in AS:
            for scenario in ("null", "alt"):
                for rep in range(reps):
                    rows.append(replicate(api, a, scenario, rep, tmp))
    wall = time.perf_counter() - t0
    lines.append(f"# P-02 end-to-end abstention, R = {reps} per cell, wall {wall:.1f}s")
    lines.append(
        "A  scenario  k(mean)  P(zeroed>=1) [Wilson]      P(abstain) [Wilson]        "
        "abst==zeroed>=1  FWER(false rej) [Wilson]  power(signal0 rejected)  "
        "derived P(abstain|k)"
    )
    for a in AS:
        for scenario in ("null", "alt"):
            c = [r for r in rows if r["A"] == a and r["scenario"] == scenario]
            n = len(c)
            z = sum(r["zeroed"] >= 1 for r in c)
            ab = sum(r["decision"] == "numerical_failure" for r in c)
            agree = sum((r["zeroed"] >= 1) == (r["decision"] == "numerical_failure") for r in c)
            fw = sum(r["false_rejections"] >= 1 for r in c)
            pw = sum(r["true_rejected"] for r in c)
            kbar = float(np.mean([r["k"] for r in c]))
            derived = float(np.mean([1 - (1 - 0.5**a) ** r["k"] for r in c]))
            zw, aw, fww = wilson(z, n), wilson(ab, n), wilson(fw, n)
            lines.append(
                f"{a:<2} {scenario:<8} {kbar:7.2f}  {z / n:.3f} [{zw[0]:.3f},{zw[1]:.3f}]  "
                f"{ab / n:.3f} [{aw[0]:.3f},{aw[1]:.3f}]  {agree}/{n}  "
                f"{fw / n:.3f} [{fww[0]:.3f},{fww[1]:.3f}]  {pw / n:.3f}  {derived:.3f}"
            )
    other = sorted({r["decision"] for r in rows} - {"numerical_failure", "inconclusive"})
    lines.append(f"other decisions: {other}")
    reasons = sorted({r["reason"] for r in rows if r["decision"] == "numerical_failure"})
    lines.append(f"numerical_failure reasons: {reasons}")
    text = "\n".join(lines) + "\n"
    with open(outfile, "x", encoding="utf-8") as fh:
        fh.write(text)
        fh.write("# records\n")
        for r in rows:
            fh.write(json.dumps(r, sort_keys=True) + "\n")
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 200))
