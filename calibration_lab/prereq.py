"""Independent verification of M6 prerequisite fixes at a committed subject.

Usage: python -m calibration_lab.prereq OUTFILE COMMIT

1. ``git clone`` the shared repository into a temporary directory and check out COMMIT
   (detached). No worktree is touched; the clone is deleted afterwards.
2. Run ``calibration_lab/prereq_tests`` (from this lab's checkout) with the clone's ``src``
   first on PYTHONPATH.
3. RA-02 provenance: every relative link in ``docs/INTEGRATION_AUDIT_REMEDIATION.md`` at
   COMMIT must resolve to a path tracked at COMMIT. Report which ones do not, and whether
   the document classifies the challenge and integration evidence as exploratory.
"""

from __future__ import annotations

import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

LAB = Path(__file__).resolve().parent
SHARED = Path(os.environ.get("QUANTLAB_SHARED_REPO", "C:/Projects/QuantLab"))


def git(*args, cwd=None) -> str:
    return subprocess.run(
        ["git", *args], cwd=cwd, check=True, capture_output=True, text=True
    ).stdout


def ra02_links(clone: Path, doc="docs/INTEGRATION_AUDIT_REMEDIATION.md") -> list[str]:
    text = (clone / doc).read_text(encoding="utf-8")
    tracked = set(git("ls-files", cwd=clone).split("\n"))
    tracked_dirs = {str(Path(p).parent).replace("\\", "/") for p in tracked}
    for p in list(tracked_dirs):
        while "/" in p:
            p = p.rsplit("/", 1)[0]
            tracked_dirs.add(p)
    lines, missing, total = [], 0, 0
    for target in re.findall(r"\]\(([^)#\s]+)", text):
        if "://" in target:
            continue
        total += 1
        rel = os.path.normpath(os.path.join(os.path.dirname(doc), target)).replace("\\", "/")
        ok = rel in tracked or rel.rstrip("/") in tracked_dirs
        missing += not ok
        if not ok:
            lines.append(f"RA02 UNTRACKED LINK {target} -> {rel}")
    exploratory = bool(re.search(r"exploratory", text, re.I))
    lines.append(
        f"RA02 LINKS {total} checked, {missing} untracked; mentions 'exploratory': {exploratory}"
    )
    return lines


def main(outfile: str, commit: str) -> int:
    lines = []
    with tempfile.TemporaryDirectory() as tmp:
        # Resolved so the clone path is canonical; a Windows 8.3 short TEMP otherwise makes
        # every F18 probe fail for PRQ-06 alone (probed separately).
        clone = Path(tmp).resolve() / "subject"
        git("clone", "-q", "--no-checkout", str(SHARED), str(clone))
        git("-c", "advice.detachedHead=false", "checkout", "-q", commit, cwd=clone)
        head = git("rev-parse", "HEAD", cwd=clone).strip()
        lines.append(f"SUBJECT {head}")
        changed = len(git("status", "--porcelain", cwd=clone).splitlines())
        lines.append(f"STATUS_BEFORE {changed} changed paths")
        env = dict(
            os.environ,
            PYTHONPATH=str(clone / "src"),
            QUANTLAB_PREREQ_SUBJECT=str(clone),
            OMP_NUM_THREADS="1",
            OPENBLAS_NUM_THREADS="1",
        )
        cmd = [
            sys.executable,
            "-m",
            "pytest",
            "-q",
            "-p",
            "no:cacheprovider",
            "-rxXfs",
            "--tb=line",
            str(LAB / "prereq_tests"),
        ]
        res = subprocess.run(cmd, cwd=clone, env=env, capture_output=True, text=True)
        lines.append("COMMAND " + " ".join(cmd))
        # Full output with one-line tracebacks (the earlier 25-line tail hid failure reasons).
        lines += res.stdout.strip().splitlines()
        lines.append(f"PYTEST_EXIT {res.returncode}")
        lines += ra02_links(clone)
        changed = len(git("status", "--porcelain", cwd=clone).splitlines())
        lines.append(f"STATUS_AFTER {changed} changed paths")
    with open(outfile, "x", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")
    print("\n".join(lines))
    return res.returncode


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:]))
