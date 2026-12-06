"""Paired (common-random-numbers) comparisons between arms and between pilot settings.

Usage: python -m calibration_lab.paired OUTFILE SPEC [SPEC ...]
SPEC = LABEL=RECORDS_A:ARM_A,RECORDS_B:ARM_B
(records.jsonl paths; the two may be the same file for a within-run arm comparison).

Read-only: per environment, replications are matched on (environment, replication), which
share markets because every setting uses the same root seed and seed-stream construction.
The event is "family-wise error" (V >= 1) on gating nulls and "any true rejection" (S >= 1)
on alternatives. Reported: both rates, discordant counts b = (A yes, B no) and c = (A no,
B yes), and the exact two-sided McNemar (binomial) p-value of b vs c. Exploratory
description only: no threshold is applied here and nothing here is a pass criterion.
"""

from __future__ import annotations

import json
import sys

from scipy.stats import binomtest


def _load(path, arm):
    out = {}
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            r = json.loads(line)
            a = r["arms"].get(arm)
            if a is None:
                raise SystemExit(f"arm {arm!r} absent in {path}")
            out[(r["environment"], r["replication"])] = a
    return out


def _event(rec, null_env):
    # A null environment has every frozen hypothesis null in every replication. In an
    # alternative environment the event is any true rejection, counted over all replications
    # (unconditional; a replication that froze no false null counts as no detection).
    return (rec["V"] >= 1, "FWER") if null_env else (rec["S"] >= 1, "power_any")


def compare(path_a, arm_a, path_b, arm_b):
    a, b = _load(path_a, arm_a), _load(path_b, arm_b)
    if a.keys() != b.keys():
        raise SystemExit("record sets differ: not a paired comparison")
    lines = []
    for env in sorted({k[0] for k in a}):
        keys = sorted(k for k in a if k[0] == env)
        null_env = all(a[k]["true_nulls"] == a[k]["family"] for k in keys)
        ea = [_event(a[k], null_env) for k in keys]
        eb = [_event(b[k], null_env) for k in keys]
        kinds = {x[1] for x in ea} | {x[1] for x in eb}
        kind = kinds.pop() if len(kinds) == 1 else "mixed"
        ya, yb = [x[0] for x in ea], [x[0] for x in eb]
        n = len(keys)
        bb = sum(p and not q for p, q in zip(ya, yb, strict=True))
        cc = sum(q and not p for p, q in zip(ya, yb, strict=True))
        p = binomtest(bb, bb + cc, 0.5).pvalue if bb + cc else 1.0
        lines.append(
            f"  {env:<26} {kind:<9} n={n}  A={sum(ya) / n:.3f}  B={sum(yb) / n:.3f}  "
            f"diff={(sum(ya) - sum(yb)) / n:+.3f}  b={bb} c={cc}  McNemar p={p:.3f}"
        )
    return lines


def main(outfile, *specs):
    lines = []
    for spec in specs:
        label, rest = spec.split("=", 1)
        left, right = rest.split(",")
        pa, aa = left.rsplit(":", 1)
        pb, ab = right.rsplit(":", 1)
        lines.append(f"## {label}: A = {aa} ({pa}), B = {ab} ({pb})")
        lines += compare(pa, aa, pb, ab)
    text = "\n".join(lines) + "\n"
    with open(outfile, "x", encoding="utf-8") as fh:
        fh.write(text)
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:]))
