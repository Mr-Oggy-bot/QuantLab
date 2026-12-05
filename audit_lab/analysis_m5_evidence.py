"""Read-only re-analysis of committed M5 recovery evidence (trial ledgers).

Usage: python audit_lab/analysis_m5_evidence.py RUN_DIR
Counts, per case, how many selected/assessed candidates are distinct expressions and distinct
(seed, expression) evaluations, how many 'direct recoveries' are the offered terminal
``signal0`` itself, and at which proposal generation it was first evaluated.
"""

import json
import sys
from collections import Counter, defaultdict
from pathlib import Path


def main(run: Path) -> None:
    per_case = defaultdict(list)
    first_seen = defaultdict(list)
    for f in sorted((run / "trials").glob("*.jsonl")):
        case, seed, algorithm = f.stem.split("_")[:3]
        rows = [json.loads(x) for x in f.read_text(encoding="utf-8").splitlines()]
        for row in rows:
            p = row["payload"]
            if row["event"] == "outcome" and p.get("canonical") == ["input", "signal0", []]:
                first_seen[(case, algorithm)].append(p["generation"])
            if row["event"] == "attribution":
                canon = None
                for prev in rows:
                    if (
                        prev["event"] == "assessment_finished"
                        and prev["payload"]["identity"] == p["identity"]
                    ):
                        canon = json.dumps(prev["payload"]["canonical"])
                per_case[case].append(
                    (seed, algorithm, p["identity"], canon, p["direct_recovery"], p["false_lead"])
                )
    for case, items in sorted(per_case.items()):
        ids = {i[2] for i in items}
        seed_ids = {(i[0], i[2]) for i in items}
        direct = [i for i in items if i[4]]
        direct_terminal = sum(1 for i in direct if i[3] == json.dumps(["input", "signal0", []]))
        false = [i for i in items if i[5]]
        print(
            f"case {case}: selected={len(items)} distinct_expr={len(ids)} "
            f"distinct_seed_expr={len(seed_ids)} "
            f"direct_recovery={len(direct)} (bare signal0: {direct_terminal}, distinct seed-expr "
            f"{len({(i[0], i[2]) for i in direct})}) false_leads={len(false)} "
            f"(distinct seed-expr {len({(i[0], i[2]) for i in false})})"
        )
        tops = Counter(i[3] for i in items).most_common(3)
        for canon, k in tops:
            print(f"    {k:3d} x {canon}")
    gens = Counter(g for v in first_seen.values() for g in v)
    print(
        "generation at which bare signal0 was evaluated (count over trials):",
        dict(sorted(gens.items())),
    )


if __name__ == "__main__":
    main(Path(sys.argv[1]))
