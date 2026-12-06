"""Read-only per-run summary lines from recorded summary.json files (no statistic recomputed
except Wilson intervals of pooled counts).

Usage: python -m calibration_lab.run_summary OUTFILE ARMS RUN_DIR [RUN_DIR ...]
ARMS is comma-separated, e.g. C,D or C,D,P,P_HOLM.

Per run and arm: pooled FWER over the gating nulls other than N8 (the martingale-difference
families N1-N7), N8 FWER, per-family FWER, abstention and ineligible rates on gating nulls,
power_any on every alternative present, and mean simultaneous coverage when reported.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from .metrics import wilson


def _ci(x, n):
    lo, hi = wilson(x, n)
    return f"{x}/{n}={x / n:.4f} [{lo:.4f},{hi:.4f}]"


def lines_for(run_dir: Path, arms) -> list[str]:
    s = json.loads((run_dir / "summary.json").read_text(encoding="utf-8"))
    out = [f"## {run_dir.name}"]
    for arm in arms:
        if not all(arm in e["arms"] for e in s.values()):
            continue
        gating = {k: e for k, e in s.items() if e["gates_error_control"]}
        mds = [e for k, e in gating.items() if not k.startswith("N8")]

        def count(e, arm=arm):
            a = e["arms"][arm]
            return round(a["fwer"] * a["replications"]), a["replications"]

        x = sum(count(e)[0] for e in mds)
        n = sum(count(e)[1] for e in mds)
        xa = sum(count(e)[0] for e in gating.values())
        na = sum(count(e)[1] for e in gating.values())
        out.append(f"{arm:<6} N1-N7 pooled {_ci(x, n)} | all gating pooled {_ci(xa, na)}")
        fam = "  ".join(
            f"{k.split('_')[0]}={e['arms'][arm]['fwer']:.3f}"
            f"[{e['arms'][arm]['fwer_wilson95'][0]:.3f},{e['arms'][arm]['fwer_wilson95'][1]:.3f}]"
            for k, e in sorted(gating.items())
        )
        out.append(f"       per family {fam}")
        ab = max(e["arms"][arm]["abstention_rate"] for e in gating.values())
        inel = max(e["arms"][arm]["ineligible_rate"] for e in gating.values())
        out.append(f"       max abstention rate {ab:.4f}, max ineligible rate {inel:.4f} (gating)")
        alts = "  ".join(
            f"{k}={e['arms'][arm]['power_any']:.3f}"
            + (
                f"(rec {e['arms'][arm]['mechanism_recovery']:.3f})"
                if e["arms"][arm].get("mechanism_recovery") is not None
                else ""
            )
            + f"(abst {e['arms'][arm]['abstention_rate']:.3f})"
            for k, e in sorted(s.items())
            if e["kind"] == "alternative"
        )
        out.append(f"       power_any {alts}")
        cov = [
            (k, e["arms"][arm]["simultaneous_coverage"])
            for k, e in sorted(s.items())
            if e["arms"][arm].get("simultaneous_coverage") is not None
        ]
        if cov:
            worst = min(cov, key=lambda kv: kv[1])
            out.append(
                f"       simultaneous coverage: min {worst[1]:.3f} ({worst[0]}), "
                f"mean {sum(c for _, c in cov) / len(cov):.3f} over {len(cov)} environments"
            )
        secs = [e["arms"][arm].get("seconds_mean") for e in s.values()]
        if all(x is not None for x in secs):
            out.append(
                f"       seconds per replication (mean over environments) "
                f"{sum(secs) / len(secs):.4f}, max {max(secs):.4f}"
            )
    return out


def main(outfile: str, arms: str, *run_dirs: str) -> int:
    lines = []
    for d in run_dirs:
        lines += lines_for(Path(d), arms.split(","))
    text = "\n".join(lines) + "\n"
    with open(outfile, "x", encoding="utf-8") as fh:
        fh.write(text)
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:]))
