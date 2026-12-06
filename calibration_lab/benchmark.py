"""Measured per-replication cost of the calibration harness.

Usage: python -m calibration_lab.benchmark OUTFILE

Every figure is a measurement in this process (``time.process_time``, the median of
repeats; peak traced allocation via ``tracemalloc``), not an estimate. Campaign
extrapolations at the end are labelled as such: they are arithmetic on the measured medians.
Run single-threaded (OMP/OPENBLAS/MKL_NUM_THREADS=1) for comparability.
"""

from __future__ import annotations

import json
import os
import platform
import statistics
import sys
import time
import tracemalloc

import numpy as np

from .arms import ArmConfig, run_arms
from .environments import ENVIRONMENTS

REPEATS = 3


def _median_time(fn, repeats=REPEATS):
    times = []
    for _ in range(repeats):
        t0 = time.process_time()
        fn()
        times.append(time.process_time() - t0)
    return statistics.median(times)


def generation_cost(lines, pool=50):
    lines.append("## Market generation (CPU s per replication, median of 3), K = 50")
    lines.append("environment                    N    n=500   n=1000  n=2000  n=5000")
    gen = {}
    for name in ("N1_iid_gaussian", "N3_garch", "N5_persistent", "A5_costs"):
        for instruments in (1, 10, 50):
            row = []
            for n in (500, 1000, 2000, 5000):
                env = ENVIRONMENTS[name]
                secs = _median_time(
                    lambda e=env, n=n, i=instruments: e(np.random.default_rng(0), n, i, pool)
                )
                gen[(name, instruments, n)] = secs
                row.append(f"{secs:7.3f}")
            lines.append(f"{name:<30} {instruments:<4} " + " ".join(row))
    lines.append("")
    return gen


def arm_cost(lines, pool=50):
    lines.append("## Arm cost (CPU s per replication, median of 3); n_d = n_a, K = 50")
    lines.append("B     m   n_a    A      B+C+C_BH  D      E      total")
    arm = {}
    for draws in (99, 499, 999, 1999):
        for m in (5, 20, 50):
            for na in (250, 500, 1000, 2500):
                cfg = ArmConfig(
                    discovery=na, gap=5, assessment=na, frozen=m, draws=draws, mean_block=5.0
                )
                scores = np.random.default_rng(1).normal(size=(cfg.periods, pool))
                lookback = np.zeros(pool, int)
                per = {k: [] for k in ("A", "B", "C", "C_BH", "D", "E")}
                for _ in range(REPEATS):
                    out = run_arms(scores, lookback, cfg, np.random.default_rng(2))
                    for k, o in out.items():
                        per[k].append(o.seconds)
                med = {k: statistics.median(v) for k, v in per.items()}
                arm[(draws, m, na)] = med
                bc = med["B"] + med["C"] + med["C_BH"]
                lines.append(
                    f"{draws:<5} {m:<3} {na:<6} {med['A']:.3f}  {bc:8.3f}  {med['D']:.3f}  "
                    f"{med['E']:.3f}  {sum(med.values()):.3f}"
                )
    lines.append(
        "(B, C and C_BH share the discovery freeze and HAC statistics; their times overlap.)"
    )
    lines.append("")
    return arm


def memory_peak(lines):
    lines.append("## Peak traced allocation for one replication (tracemalloc, MiB)")
    for draws, m, na, n_inst in ((999, 20, 1000, 10), (999, 50, 2500, 50), (1999, 50, 2500, 50)):
        cfg = ArmConfig(discovery=na, gap=5, assessment=na, frozen=m, draws=draws)
        tracemalloc.start()
        market = ENVIRONMENTS["N2_factor"](np.random.default_rng(0), cfg.periods, n_inst, 50)
        run_arms(market.scores, np.zeros(50, int), cfg, np.random.default_rng(1))
        _, peak = tracemalloc.get_traced_memory()
        tracemalloc.stop()
        lines.append(f"B={draws} m={m} n_a=n_d={na} N={n_inst} K=50: peak {peak / 2**20:.1f} MiB")
    lines.append("")


def extrapolate(lines, gen, arm):
    lines.append("## Campaign extrapolation (arithmetic on the medians above; not a measurement)")
    lines.append(
        "Assumes the per-replication cost = generation (N5_persistent, the slowest null, as a"
    )
    lines.append(
        "conservative proxy) + all arms, 20 environments, single process; divide by workers."
    )
    for draws in (99, 499, 999):
        for m, na, n_inst in ((20, 1000, 10), (20, 2500, 10), (50, 1000, 50)):
            g = gen.get(
                (
                    "N5_persistent",
                    n_inst,
                    min((500, 1000, 2000, 5000), key=lambda x: abs(x - 2 * na)),
                ),
                0.0,
            )
            per_rep = g + sum(arm[(draws, m, na)].values())
            for reps in (200, 1000):
                hours = per_rep * reps * 20 / 3600
                lines.append(
                    f"B={draws:<4} m={m} n_a={na} N={n_inst}: {per_rep:.3f} s/rep -> R={reps}: "
                    f"{hours:6.2f} CPU-hours (1 worker), {hours / 2:6.2f} h wall with 2 workers"
                )
    lines.append("")


def main(outfile):
    lines = [
        "# Calibration harness benchmark",
        json.dumps(
            {
                "python": sys.version.split()[0],
                "platform": platform.platform(),
                "numpy": np.__version__,
                "threads": {
                    k: os.environ.get(k) for k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS")
                },
            }
        ),
        "",
    ]
    gen = generation_cost(lines)
    arm = arm_cost(lines)
    memory_peak(lines)
    extrapolate(lines, gen, arm)
    text = "\n".join(lines) + "\n"
    with open(outfile, "x", encoding="utf-8") as fh:
        fh.write(text)
    print(text)


if __name__ == "__main__":
    main(sys.argv[1])
