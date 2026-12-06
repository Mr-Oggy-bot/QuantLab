"""Print the freshness-sweep case mix and every lot-rounding mismatch for a subject.

Usage: python audit_lab/report_semantics.py SUBJECT_SRC
"""

import sys
from pathlib import Path

sys.path[:0] = [sys.argv[1], str(Path(__file__).parent), str(Path(__file__).parent / "tests")]
import test_remediation_semantics as m  # noqa: E402

import quantlab  # noqa: E402

print("QUANTLAB", Path(quantlab.__file__).resolve().parent)
for policy in ("default", "scheduled"):
    counts, fresh = m._freshness_sweep(policy)
    print("FRESHNESS", policy, counts, "fresh_rejected", len(fresh))
sweep = m._lot_sweep()
miss = [(n, p, lot, k, o, g) for n, p, lot, k, o, g, _ in sweep if g != o]
print("LOT grid points", len(sweep), "mismatches", len(miss))
for x in miss:
    print("  MISS nav={} price={} lot={} w={}/100 oracle={} engine={}".format(*x))
