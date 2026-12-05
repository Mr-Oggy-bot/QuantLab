"""Independent recomputation of Phantom Alpha primary tests from backtests.jsonl.

Uses only json, numpy and scipy.stats; it does not import quantlab.
Usage: python scripts/m3_verify_phantom_alpha.py RUN_DIR CONFIG
"""

import json
import sys
from pathlib import Path

import numpy as np
from scipy import stats

run, cfg = Path(sys.argv[1]), json.loads(Path(sys.argv[2]).read_text(encoding="utf-8"))
rows = [json.loads(x) for x in (run / "backtests.jsonl").read_text(encoding="utf-8").splitlines()]
idx = {(r["dgp"], r["strategy"], r["variant"], r["seed"]): r for r in rows}
seeds = sorted({r["seed"] for r in rows})
alpha = 0.05 / 16
print("records", len(rows), "seeds", len(seeds), "alpha", alpha)
manifest = run / "manifest.json"
mres = {}
if manifest.exists():
    m = json.loads(manifest.read_text(encoding="utf-8"))
    mres = {p["hypothesis"]["id"]: p for p in m["results"]["primary"]}
worst = 0.0
for h in cfg["primary_hypotheses"]:
    met = h["metric"]
    if h["id"] == "H5":
        d = [
            idx["planted", h["strategy"], "correct", s][met]
            - idx["null", h["strategy"], "correct", s][met]
            for s in seeds
        ]
    else:
        d = [
            idx[h["dgp"], h["strategy"], h["variant"], s][met]
            - idx[h["dgp"], h["strategy"], "correct", s][met]
            for s in seeds
        ]
    d = np.array(d)
    res = stats.ttest_1samp(d, 0.0, alternative="greater")
    p_less = stats.ttest_1samp(d, 0.0, alternative="less").pvalue
    dec = (
        "supported"
        if res.pvalue < alpha
        else ("contradicted" if p_less < alpha else "inconclusive")
    )
    pos = int((d > 0).sum())
    line = (
        f"{h['id']:4s} mean={d.mean():+.6g} sd={d.std(ddof=1):.4g} "
        f"t={res.statistic:+.4g} p_gt={res.pvalue:.3g} p_lt={p_less:.3g} "
        f"pos={pos}/{len(d)} skew={stats.skew(d):+.3g} -> {dec}"
    )
    if h["id"] in mres:
        mp = mres[h["id"]]
        agree = mp["decision"] == dec
        dm = abs(mp["mean"] - d.mean())
        dt = abs(mp["t"] - res.statistic) if np.isfinite(res.statistic) else float("nan")
        worst = max(worst, dm)
        line += f" | manifest {mp['decision']} agree={agree} |dmean|={dm:.2g} |dt|={dt:.2g}"
    print(line)
print("max |mean diff| vs manifest", worst)
