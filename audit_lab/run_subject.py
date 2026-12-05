"""Run the independent audit suite against a *committed* QuantLab snapshot.

Usage:
    python audit_lab/run_subject.py OUTFILE BASE_COMMIT [--overlay-m3 M3_COMMIT] [-- PYTEST_ARGS]

* BASE_COMMIT is extracted with ``git archive`` (read-only) into a temporary directory.
  Uncommitted work in any worktree is never visible.
* ``--overlay-m3`` copies the purely additive M3 files (``src/quantlab/backtest/**``,
  ``evaluation/accounting_oracle.py`` and ``evaluation/phantom_alpha.py``) from M3_COMMIT
  on top. This **audit composite** exists only so cross-component checks can run before
  an integrated commit exists. It is not an integration and it is never committed. Once
  ``integration/m2-m5`` contains M3, run against that commit without the overlay.
* The audit tests import ``quantlab`` from the extracted snapshot. The conftest asserts
  this and fails otherwise.
* OUTFILE is created exclusively, so evidence is never overwritten.
"""

from __future__ import annotations

import io
import os
import subprocess
import sys
import tarfile
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
M3_PATHS = (
    "src/quantlab/backtest",
    "src/quantlab/evaluation/accounting_oracle.py",
    "src/quantlab/evaluation/phantom_alpha.py",
)


def _git(*args: str) -> bytes:
    return subprocess.run(["git", "-C", str(ROOT), *args], check=True, capture_output=True).stdout


def _extract(commit: str, dest: Path, paths: tuple[str, ...] = ()) -> str:
    full = _git("rev-parse", "--verify", f"{commit}^{{commit}}").decode().strip()
    with tarfile.open(fileobj=io.BytesIO(_git("archive", full, *paths))) as tar:
        tar.extractall(dest, filter="data")
    return full


def main() -> int:
    argv = sys.argv[1:]
    extra: list[str] = []
    if "--" in argv:
        cut = argv.index("--")
        argv, extra = argv[:cut], argv[cut + 1 :]
    overlay = None
    if "--overlay-m3" in argv:
        i = argv.index("--overlay-m3")
        overlay = argv[i + 1]
        del argv[i : i + 2]
    if len(argv) != 2:
        raise SystemExit(__doc__)
    out, base = ROOT / argv[0], argv[1]
    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="quantlab_audit_subject_") as tmp:
        subject = Path(tmp)
        base_full = _extract(base, subject)
        overlay_full = _extract(overlay, subject, M3_PATHS) if overlay else None
        env = dict(os.environ)
        env.update(
            PYTHONPATH=str(subject / "src"),
            QUANTLAB_AUDIT_SUBJECT=str(subject / "src"),
            OMP_NUM_THREADS="2",
            OPENBLAS_NUM_THREADS="2",
            MKL_NUM_THREADS="2",
            PYTHONDONTWRITEBYTECODE="1",
        )
        command = [sys.executable, "-m", "pytest", "audit_lab/tests", "-p", "no:cacheprovider"]
        command += extra or ["-q", "-rxXs"]
        start = time.perf_counter()
        proc = subprocess.run(command, cwd=ROOT, env=env, capture_output=True, text=True)
        elapsed = time.perf_counter() - start
    audit_commit = _git("rev-parse", "HEAD").decode().strip()
    dirty = bool(_git("status", "--porcelain", "--", "audit_lab").strip())
    header = (
        f"SUBJECT_BASE {base_full}\n"
        f"SUBJECT_OVERLAY_M3 {overlay_full or 'none'}\n"
        f"AUDIT_SUITE_COMMIT {audit_commit}{' (audit_lab dirty)' if dirty else ''}\n"
        f"PYTHON {sys.version.split()[0]} {sys.platform}\n"
        f"COMMAND {' '.join(command)}\n\n"
    )
    body = proc.stdout + ("\n[stderr]\n" + proc.stderr if proc.stderr.strip() else "")
    footer = f"\nEXIT: {proc.returncode}; elapsed_seconds: {elapsed:.1f}\n"
    with out.open("x", encoding="utf-8", newline="\n") as f:
        f.write(header + body + footer)
    print(body[-3000:] + footer)
    return proc.returncode


if __name__ == "__main__":
    sys.exit(main())
