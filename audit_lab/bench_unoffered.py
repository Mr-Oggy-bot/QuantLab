"""Exploratory benchmark: can M5 find a predictive expression that is NOT offered as a terminal?

Usage: python audit_lab/bench_unoffered.py OUTFILE [SEEDS]

Run against a subject by setting PYTHONPATH to its ``src`` (as audit_lab/run_subject.py does).
Exploratory, small, and decision-free: no thresholds, nothing is supported or rejected.

Environments (one instrument, so AUD-M5-01 cannot interfere; T = 1500):
  H1-mr-<rho>  r_{t+1} = rho * z(s_t - mean_20(s_t)) + noise; offered: signal0 = s, return.
               The 20-period window is not in the operator menu (windows 3/4 only).
  H5-lag5      r_{t+1} = rho * z(x_{t-5}) + noise, x AR(1) phi = 0.98; offered: x.
               lag 5 is not an expansion step (1, 2, 4); lag(lag(x,1),4) needs depth 3.
  H2-proxy     latent s NOT offered; signal0..2 = s + eta_k (corr ~ 0.8), signal3..4 noise.
               One mechanism: a correct report has one discovery, not three.
Per search (budget 64 attempts, depth 4): correlation of the rank-1 candidate's values with
the true feature f on discovery rows, whether rank-1 is a bare terminal, and the number of
distinct clusters (|corr| > 0.9) among the top-5 candidates whose |corr with f| > 0.5.
"""

import json
import math
import sys
import tempfile
import time
from pathlib import Path

import numpy as np
from quantlab.discovery.evaluator import evaluate
from quantlab.discovery.language import Hypothesis
from quantlab.discovery.ledger import Ledger
from quantlab.discovery.market import MarketData
from quantlab.discovery.search import ALGORITHMS, Budget, discover

from quantlab.observations import Observations

T = 1500
BUDGET = Budget(64, 50_000_000, 4, 0.5, 0.0)


def _ar1(rng, t, phi):
    x = np.zeros(t)
    for i in range(1, t):
        x[i] = phi * x[i - 1] + math.sqrt(1 - phi**2) * rng.normal()
    return x


def _z(v):
    v = np.where(np.isfinite(v), v, 0.0)
    return (v - v.mean()) / v.std()


def environment(name, rho, seed):
    rng = np.random.default_rng(seed)
    if name == "H1-mr":
        s = _ar1(rng, T, 0.9)
        f = np.full(T, np.nan)
        for t in range(19, T):
            f[t] = s[t] - s[t - 19 : t + 1].mean()
        signals = s[:, None, None]
    elif name == "H5-lag5":
        x = _ar1(rng, T, 0.98)
        f = np.full(T, np.nan)
        f[5:] = x[:-5]
        signals = x[:, None, None]
    else:  # H2-proxy
        s = _ar1(rng, T, 0.5)
        f = s.copy()
        proxies = [s + 0.75 * rng.normal(size=T) for _ in range(3)]
        noise = [rng.normal(size=T) for _ in range(2)]
        signals = np.stack(proxies + noise, axis=1)[:, None, :]
    r = np.zeros(T)
    r[1:] = rho * _z(f[:-1]) + math.sqrt(1 - rho**2) * rng.normal(size=T - 1)
    t_idx = np.arange(T)
    data = MarketData.from_observations(Observations(0.01 * r[:, None], signals, t_idx, t_idx))
    return data, f


def _corr(a, b):
    m = np.isfinite(a) & np.isfinite(b)
    if m.sum() < 10 or np.std(a[m]) == 0:
        return 0.0
    return float(np.corrcoef(a[m], b[m])[0, 1])


def one_search(env, rho, algorithm, seed):
    data, f = environment(env, rho, seed)
    with tempfile.TemporaryDirectory() as tmp, Ledger(Path(tmp) / "l.jsonl") as led:
        res = discover(
            data, led, algorithm=algorithm, seed=seed, budget=BUDGET, code_version="bench"
        )
    top = list(res.ranked[:5])
    vals = [evaluate(Hypothesis(c.program.root, c.program.horizon), data).values[:, 0] for c in top]
    with_f = [_corr(v, f) for v in vals]
    related = [i for i, c in enumerate(with_f) if abs(c) > 0.5]
    clusters = []
    for i in related:
        if not any(abs(_corr(vals[i], vals[j])) > 0.9 for j in clusters):
            clusters.append(i)
    best = top[0].program if top else None
    return {
        "env": env,
        "rho": rho,
        "algorithm": algorithm,
        "seed": seed,
        "rank1_abs_corr_with_truth": round(abs(with_f[0]), 4) if top else None,
        "rank1_is_terminal": bool(best and best.root.op == "input"),
        "rank1_inputs": list(best.inputs) if best else None,
        "top5_related": len(related),
        "top5_related_clusters": len(clusters),
        "unique": res.unique,
    }


def main(outfile, seeds="6"):
    configs = [("H1-mr", 0.05), ("H1-mr", 0.15), ("H5-lag5", 0.15), ("H2-proxy", 0.15)]
    started = time.process_time()
    rows = [
        one_search(env, rho, algorithm, 7000 + k)
        for env, rho in configs
        for algorithm in ALGORITHMS
        for k in range(int(seeds))
    ]
    lines = [json.dumps(r, sort_keys=True) for r in rows]
    lines.append(
        "# SUMMARY env rho algorithm: mean|corr(rank1,f)| recovered(>=0.9) "
        "terminal-rank1 mean-clusters"
    )
    for env, rho in configs:
        for algorithm in ALGORITHMS:
            sel = [
                r
                for r in rows
                if r["env"] == env and r["rho"] == rho and r["algorithm"] == algorithm
            ]
            c = [r["rank1_abs_corr_with_truth"] or 0.0 for r in sel]
            lines.append(
                f"# {env} {rho} {algorithm}: {sum(c) / len(c):.3f} "
                f"{sum(x >= 0.9 for x in c)}/{len(sel)} "
                f"{sum(r['rank1_is_terminal'] for r in sel)}/{len(sel)} "
                f"{sum(r['top5_related_clusters'] for r in sel) / len(sel):.2f}"
                f" (related {sum(r['top5_related'] for r in sel) / len(sel):.2f})"
            )
    lines.append(f"# CPU seconds {time.process_time() - started:.1f}")
    with Path(outfile).open("x", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")
    print("\n".join(x for x in lines if x.startswith("#")))
    return 0


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:]))
