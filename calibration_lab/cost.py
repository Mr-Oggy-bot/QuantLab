"""Cost table from recorded pilot manifests and the batch console (read-only).

Usage: python -m calibration_lab.cost OUTFILE BATCH_DIR [PROJECT_TASKS PROJECT_RUN_DIR]

Per run: wall seconds, total replication CPU seconds, CPU seconds per task, the mean over
environments of each arm's per-replication CPU seconds (process time, including the shared
freeze), and the peak resident set size reported by ``/usr/bin/time -v`` in the console.
If PROJECT_TASKS is given, it also projects CPU and wall time for that many tasks at the
per-task cost and wall/CPU ratio of PROJECT_RUN_DIR. This is a linear extrapolation that
assumes every environment costs the same as the pilot's, which the pilot does not establish.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path


def _rss_by_run(console: str) -> dict[str, int]:
    out, current = {}, None
    for line in console.splitlines():
        m = re.match(r"RUN (\S+) REGISTERED", line)
        if m:
            current = m.group(1)
        m = re.search(r"Maximum resident set size \(kbytes\): (\d+)", line)
        if m and current:
            out[current] = int(m.group(1))
            current = None
    return out


def main(outfile, batch, tasks=None, project_run=None):
    batch = Path(batch)
    rss = _rss_by_run((batch / "pilot_console.txt").read_text(encoding="utf-8"))
    lines = [
        "run_id  tasks  wall_s  cpu_s  cpu_s/task  peak_RSS_MB  arm seconds/replication (mean)"
    ]
    per = {}
    for d in sorted(p for p in batch.iterdir() if (p / "manifest.json").exists()):
        m = json.loads((d / "manifest.json").read_text(encoding="utf-8"))
        s = json.loads((d / "summary.json").read_text(encoding="utf-8"))
        n = sum(next(iter(e["arms"].values()))["replications"] for e in s.values())
        arms = list(next(iter(s.values()))["arms"])
        sec = {a: sum(e["arms"][a]["seconds_mean"] for e in s.values()) / len(s) for a in arms}
        cpu = m["replication_cpu_seconds_total"]
        per[d.name] = (cpu / n, m["wall_seconds"] / cpu)
        mb = rss.get(d.name)
        lines.append(
            f"{d.name}  {n}  {m['wall_seconds']:.1f}  {cpu:.1f}  {cpu / n:.4f}  "
            f"{mb / 1024 if mb else float('nan'):.1f}  "
            + " ".join(f"{a}={v:.4f}" for a, v in sec.items())
        )
    if tasks:
        c, ratio = per[project_run]
        t = int(tasks)
        lines.append(
            f"PROJECTION (linear, assumption-laden) for {t} tasks at {project_run}: "
            f"CPU {t * c:.0f} s = {t * c / 3600:.2f} h; wall at the pilot's wall/CPU ratio "
            f"{ratio:.3f}: {t * c * ratio / 3600:.2f} h"
        )
    text = "\n".join(lines) + "\n"
    with open(outfile, "x", encoding="utf-8") as fh:
        fh.write(text)
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:]))
