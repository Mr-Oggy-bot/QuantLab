"""Read-only analysis of M5 discovery-challenge trial ledgers (replicated run).

Usage: PYTHONPATH=<subject src> python audit_lab/analysis_challenge_cases.py TRIALS_DIR

For each registered case and seed (grammar arm), recompute the scorer-side binding with the
registered binding rule (the generator's SeedSequence) to learn which input name carries each
driver component, then report:
  * the generation at which the exact target form was first proposed (or "never");
  * its discovery rank among scored candidates, and the shortlist (top 3);
  * the population IC of the target, rho = a / sqrt(1 + a^2) with a = 0.55 (unit-variance
    driver), as a statement of signal strength.
Targets: interaction mul(x, z); nonlinear mul(x, x); persistent lag(x, 4); regime
where(gt(proxy, 0), x, neg(x)) or any expression using both x and the proxy.
"""

import json
import math
import sys
import tomllib
from pathlib import Path

import numpy as np
from quantlab.evaluation.discovery_challenge import CASES

A = 0.55


def names_for(case, seed, periods, assets):
    """Map original component index -> input name, by matching columns of the observations."""
    raw_rng = np.random.default_rng(np.random.SeedSequence([seed, CASES.index(case), 2]))
    perm = raw_rng.permutation(5)
    # offered[:, :, perm]: new column j holds old column perm[j]
    return {int(old): f"signal{j}" for j, old in enumerate(perm)}


def inputs_of(expr):
    op, param, args = expr
    if op == "input":
        return {param}
    out = set()
    for a in args:
        out |= inputs_of(a)
    return out


def main(trials_dir, registration="campaigns/m5_discovery_challenge_v1/prereg.toml"):
    settings = tomllib.loads(Path(registration).read_text(encoding="utf-8"))
    print(
        f"population IC of a unit-variance driver at amplitude {A}: {A / math.sqrt(1 + A * A):.4f}"
    )
    for case in ("interaction", "nonlinear", "persistent", "regime"):
        for seed in settings["seeds"]:
            names = names_for(case, seed, settings["periods"], settings["assets"])
            x, z = names[0], names[1]
            path = Path(trials_dir) / f"{case}-{seed}-grammar.jsonl"
            rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
            props = {
                r["payload"]["generation"]: r["payload"]["expression"]
                for r in rows
                if r["event"] == "proposal"
            }
            outcomes = {
                r["payload"]["generation"]: r["payload"] for r in rows if r["event"] == "outcome"
            }
            scored = sorted(
                (
                    (-o["evidence"]["objective"], g)
                    for g, o in outcomes.items()
                    if o.get("status") == "scored" and o["evidence"]["objective"] is not None
                ),
            )
            rank = {g: i + 1 for i, (_, g) in enumerate(scored)}
            if case == "interaction":
                targets = [
                    ["mul", None, [["input", x, []], ["input", z, []]]],
                    ["mul", None, [["input", z, []], ["input", x, []]]],
                ]
            elif case == "nonlinear":
                targets = [["mul", None, [["input", x, []], ["input", x, []]]]]
            elif case == "persistent":
                targets = [["lag", 4, [["input", x, []]]]]
            else:
                targets = None
            if targets is None:
                hits = [g for g, e in props.items() if {x, z} <= inputs_of(e)]
            else:
                hits = [g for g, e in props.items() if e in targets]
            first = min(hits) if hits else None
            shortlist = [
                r["payload"]["expression"] for r in rows if r["event"] == "scorer_classification"
            ]
            recovered = [
                r["payload"]["recovered"] for r in rows if r["event"] == "scorer_classification"
            ]
            print(
                f"{case:11s} seed={seed} x={x} z={z} proposals={len(props)} "
                f"target_first_generation={first} target_rank={rank.get(first)} "
                f"scored={len(scored)} recovered={recovered}"
            )
            if case == "persistent":
                print("    shortlist:", json.dumps(shortlist)[:300])


if __name__ == "__main__":
    main(*sys.argv[1:])
