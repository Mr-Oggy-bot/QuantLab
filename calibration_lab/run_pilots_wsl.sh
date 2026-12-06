#!/bin/bash
# Registered exploratory pilots in a fresh WSL2 clone (the worktree's .git holds a Windows path).
# Usage: bash calibration_lab/run_pilots_wsl.sh COMMIT OUT_LINUX CONFIG...
# Each config runs as a registered pilot (clean clone => provenance check passes). The clone's
# experiments/claude_m6_calibration/ (run directories + ledger) is copied to OUT_LINUX at the end.
set -u
COMMIT=$1; OUT=$2; shift 2
BASE=/home/wibblebonk/m6cal
VENV=/home/wibblebonk/.venvs/quantlab-claude-m3/bin/python
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONUTF8=1
rm -rf "$BASE"; mkdir -p "$BASE" "$OUT"
git clone -q --no-checkout /mnt/c/Projects/QuantLab "$BASE/repo"
git -C "$BASE/repo" -c advice.detachedHead=false checkout -q "$COMMIT"
cd "$BASE/repo"
LOG="$OUT/pilot_console.txt"
{ echo "CLONE_HEAD $(git rev-parse HEAD)"; echo "STATUS $(git status --porcelain | wc -l) changed paths"; uname -a; $VENV --version; } > "$LOG"
for cfg in "$@"; do
    echo "COMMAND $VENV -m calibration_lab.harness $cfg" >> "$LOG"
    t0=$(date +%s)
    $VENV -m calibration_lab.harness "$cfg" >> "$LOG" 2>&1
    echo "EXIT $? elapsed_s $(( $(date +%s) - t0 ))" >> "$LOG"
done
cp -r experiments/claude_m6_calibration/. "$OUT/"
echo "STATUS_AFTER $(git status --porcelain | wc -l) changed paths" >> "$LOG"
echo DONE >> "$LOG"
