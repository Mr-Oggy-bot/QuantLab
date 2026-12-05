"""Read-only: compare discovery-sample IC sign with assessment IC sign for every assessed
candidate in a committed M5 run. Usage: python audit_lab/analysis_m5_signflip.py RUN_DIR
"""

import json
import sys
from pathlib import Path

run = Path(sys.argv[1])
flips = []
total = 0
for f in sorted((run / "trials").glob("*.jsonl")):
    rows = [json.loads(x) for x in f.read_text(encoding="utf-8").splitlines()]
    disc = {
        r["payload"]["identity"]: r["payload"]["evidence"]["pearson"]
        for r in rows
        if r["event"] == "outcome" and "evidence" in r["payload"] and r["payload"].get("identity")
    }
    for r in rows:
        if r["event"] == "attribution":
            p = r["payload"]
            total += 1
            d = disc.get(p["identity"])
            a = p["assessment"]["pearson"]
            if d is not None and a is not None and d * a < 0:
                flips.append(
                    (
                        f.stem,
                        round(d, 3),
                        round(a, 3),
                        p["false_lead"],
                        p["direct_recovery"],
                        p["class"],
                    )
                )
print("assessed", total, "sign flips", len(flips))
for x in flips:
    print(x)
