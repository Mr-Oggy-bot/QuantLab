"""Run a command in the M3 WSL oracle venv on a clean clone of a commit; record evidence.

Usage (Windows prescribed venv):
    python scripts/m3_wsl_run.py OUTPUT_FILE COMMIT -- python -m pytest -q -p no:cacheprovider

The command runs inside ``/home/wibblebonk/m3-verify/<commit>``, a fresh ``git clone``
of the shared repository checked out at COMMIT, with ``PYTHONPATH`` pointing at the
clone's ``src``. Rationale (observed 2026-12-06, see docs/independent_review/M1_REVIEW.md):

* This checkout is a Git *worktree* whose ``.git`` file holds a Windows ``gitdir`` path
  that Linux git cannot follow, so provenance tests fail when run in place under WSL.
* Setting ``GIT_DIR``/``GIT_WORK_TREE`` globally is UNSAFE: provenance tests run
  ``git init`` in temporary directories, which then re-initialised the shared repository
  and wrote ``core.worktree=/mnt/...`` into the shared ``.git/config`` (repaired with
  owner authorisation). Never reintroduce that approach.
* The clone has its own ``.git`` directory, so shared Git state is only read.
* The venv ``quantlab-claude-m3`` is independent of the shared oracle venv, whose
  editable install points at the master worktree.
"""

import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SHARED_REPO = "/mnt/c/Projects/QuantLab"
VENV_PYTHON = "/home/wibblebonk/.venvs/quantlab-claude-m3/bin/python"


def main() -> int:
    if len(sys.argv) < 5 or sys.argv[3] != "--":
        raise SystemExit(__doc__)
    output = ROOT / sys.argv[1]
    commit = sys.argv[2]
    if not commit.isalnum():
        raise SystemExit("commit must be a hash")
    clone = f"/home/wibblebonk/m3-verify/{commit}"
    command = " ".join(VENV_PYTHON if a == "python" else a for a in sys.argv[4:])
    script = (
        f"set -e; rm -rf {clone}; mkdir -p /home/wibblebonk/m3-verify; "
        f"git clone -q --no-checkout {SHARED_REPO} {clone}; cd {clone}; "
        f"git -c advice.detachedHead=false checkout -q {commit}; "
        f"echo CLONE_HEAD $(git rev-parse HEAD); "
        f"env OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONUTF8=1 "
        f"PYTHONPATH={clone}/src {command}"
    )
    argv = ["wsl.exe", "-d", "Ubuntu-24.04", "--exec", "/bin/bash", "-c", script]
    start = time.perf_counter()
    proc = subprocess.run(argv, capture_output=True, text=True, encoding="utf-8", errors="replace")
    elapsed = time.perf_counter() - start
    text = (
        f"COMMAND: {argv}\n{proc.stdout}{proc.stderr}\n"
        f"EXIT: {proc.returncode}; elapsed_seconds: {elapsed}\n"
    )
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("x", encoding="utf-8") as fh:  # never overwrite recorded evidence
        fh.write(text)
    print(text[-1500:])
    return proc.returncode


if __name__ == "__main__":
    sys.exit(main())
