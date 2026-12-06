"""Tabulate registered calibration runs from their summary.json and manifest.json.

Usage: python -m calibration_lab.tabulate OUTFILE RUN_DIR [RUN_DIR ...]

Pure read-only formatting of recorded outputs; no statistic is recomputed except the
gate check ``Wilson upper <= bound`` that is printed next to each gating null.
Every table row carries the run_id it was read from.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from .metrics import wilson

ARMS = ("A", "B", "C", "C_BH", "D", "E", "P", "P_HOLM")  # in display order; absent arms skipped
GATED = {"D", "E", "P", "P_HOLM"}
CANDIDATE_BOUNDS = (0.07, 0.08)


def _fmt_ci(ci):
    return "[n/a]" if ci is None else f"[{ci[0]:.3f},{ci[1]:.3f}]"


def _f(x):
    return "n/a" if x is None else f"{x:.3f}"


def tables(run_dir: Path) -> list[str]:
    manifest = json.loads((run_dir / "manifest.json").read_text(encoding="utf-8"))
    summary = json.loads((run_dir / "summary.json").read_text(encoding="utf-8"))
    cfg = manifest["config"]
    arm = cfg["arm"]
    present = {a for e in summary.values() for a in e["arms"]}
    arms = [a for a in ARMS if a in present]
    production = ""
    if {"P", "P_HOLM"} & present:
        subj = manifest.get("subject", {})
        production = (
            f"\nproduction: {arm.get('production_method')} l={arm.get('production_block')} "
            f"q={arm.get('production_lag')} span={arm.get('production_span', 0)} "
            f"subject={subj.get('subject_commit')} subject_clean={subj.get('subject_clean')}"
        )
    out = [
        f"# run_id {manifest['run_id']}",
        f"commit {manifest['commit']} clean={manifest['clean']} stage={cfg['stage']} "
        f"confirmatory={manifest['confirmatory']} R={cfg['replications']} "
        f"N={cfg['instruments']} K={cfg['pool']} m={arm['frozen']} n_d={arm['discovery']} "
        f"gap={arm['gap']} n_a={arm['assessment']} B={arm['draws']} L={arm['mean_block']} "
        f"studentize={arm.get('studentize', 'bootstrap_se')} "
        f"resampling={arm.get('resampling', 'stationary')}{production}",
        "",
        "## Nulls and stress: FWER (Wilson 95%) per arm; gate marks for D/E/P only on gating nulls",
        "env                              class               gates  "
        + "  ".join(f"{a:>22}" for a in arms),
    ]
    for env, e in sorted(summary.items()):
        if e["kind"] not in {"null", "stress"}:
            continue
        cells = []
        for a in arms:
            s = e["arms"][a]
            mark = ""
            if e["gates_error_control"] and a in GATED:
                up = s["fwer_wilson95"][1]
                mark = "".join("+" if up <= b else "-" for b in CANDIDATE_BOUNDS)
            cells.append(f"{s['fwer']:.3f}{_fmt_ci(s['fwer_wilson95'])}{mark:>3}")
        out.append(
            f"{env:<32} {e['assumption']:<19} {e['gates_error_control']!s:<6} "
            + "  ".join(f"{c:>22}" for c in cells)
        )
    out += [
        "(gate marks: first char bound 0.07, second 0.08; '+' = Wilson upper <= bound)",
        "",
        "## Pooled over gating nulls (sum of round(fwer * R); families are independent seeds)",
    ]
    gating = [e for e in summary.values() if e["gates_error_control"]]
    for a in arms:
        x = sum(round(e["arms"][a]["fwer"] * e["arms"][a]["replications"]) for e in gating)
        n = sum(e["arms"][a]["replications"] for e in gating)
        if n:
            out.append(f"{a:<5} {x}/{n} = {x / n:.4f} {_fmt_ci(wilson(x, n))}")
    out += [
        "",
        "## Nulls: abstention / ineligible / duplicate rate (arms E and P when present)",
    ]
    for env, e in sorted(summary.items()):
        if e["kind"] in {"null", "stress"}:
            for a in [x for x in ("E", "P") if x in arms]:
                s = e["arms"][a]
                out.append(
                    f"{env:<32} {a:<2} abst={s['abstention_rate']:.4f} "
                    f"inel={s['ineligible_rate']:.4f} dup={s['duplicate_rate']:.4f}"
                )
    out += [
        "",
        "## Alternatives: power_any (Wilson 95%) | power_average | FDR | FWER | mech. recovery",
    ]
    for env, e in sorted(summary.items()):
        if e["kind"] in {"null", "stress"}:
            continue
        out.append(f"{env}  (assumption={e['assumption']})")
        for a in arms:
            s = e["arms"][a]
            out.append(
                f"   {a:<5} pany={_f(s['power_any'])}{_fmt_ci(s['power_any_wilson95'])} "
                f"pavg={_f(s['power_average'])} fdr={_f(s['fdr'])}+-{_f(s['fdr_mc_se'])} "
                f"fwer={_f(s['fwer'])} rec={_f(s['mechanism_recovery'])} "
                f"simcov={_f(s['simultaneous_coverage'])} "
                f"dup={_f(s['duplicate_rate'])} abst={_f(s['abstention_rate'])} "
                f"inel={_f(s['ineligible_rate'])} "
                f"falsenull_frozen={s['replications_with_false_null_frozen']}"
            )
    out.append("")
    return out


def main(outfile: str, *run_dirs: str) -> int:
    lines = []
    for d in run_dirs:
        lines += tables(Path(d))
    with open(outfile, "x", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")
    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:]))
