#!/bin/bash
# Registered exploratory pilots in a fresh WSL2 clone (the worktree's .git holds a Windows path).
# Usage: bash calibration_lab/run_pilots_wsl.sh COMMIT OUT_LINUX CONFIG...
# Each config runs as a registered pilot (clean clone => provenance check passes).
# Only what THIS batch produced is copied to OUT_LINUX: run directories not tracked at COMMIT,
# and the ledger lines appended during the batch (OUT_LINUX/ledger.jsonl). Committed evidence
# present in the clone is never copied, so it can never overwrite the batch console log.
# (Defect in the first version, batch_9823a72: a plain cp -r copied the committed v1 console
# over the v3 console log and duplicated the v1 run directories.)
set -u
COMMIT=$1; OUT=$2; shift 2
BASE=/home/wibblebonk/m6cal
VENV=/home/wibblebonk/.venvs/quantlab-claude-m3/bin/python
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONUTF8=1
if [ -e "$OUT/ledger.jsonl" ] || [ -e "$OUT/pilot_console.txt" ]; then
    echo "refusing: $OUT already holds a batch" >&2; exit 2
fi
rm -rf "$BASE"; mkdir -p "$BASE" "$OUT"
git clone -q --no-checkout /mnt/c/Projects/QuantLab "$BASE/repo"
git -C "$BASE/repo" -c advice.detachedHead=false checkout -q "$COMMIT"
cd "$BASE/repo"
LOG="$OUT/pilot_console.txt"
EXP=experiments/claude_m6_calibration
PRE=$( [ -f "$EXP/ledger.jsonl" ] && wc -l < "$EXP/ledger.jsonl" || echo 0 )
{ echo "CLONE_HEAD $(git rev-parse HEAD)"; echo "STATUS $(git status --porcelain | wc -l) changed paths"; uname -a; $VENV --version; } > "$LOG"
for cfg in "$@"; do
    echo "COMMAND $VENV -m calibration_lab.harness $cfg" >> "$LOG"
    t0=$(date +%s)
    $VENV -m calibration_lab.harness "$cfg" >> "$LOG" 2>&1
    echo "EXIT $? elapsed_s $(( $(date +%s) - t0 ))" >> "$LOG"
done
for d in "$EXP"/*/; do
    d=${d%/}
    if [ -z "$(git ls-files "$d")" ]; then cp -r "$d" "$OUT/"; fi
done
tail -n +$((PRE + 1)) "$EXP/ledger.jsonl" > "$OUT/ledger.jsonl"
echo "LEDGER_PRE_EXISTING_LINES $PRE BATCH_LINES $(wc -l < "$OUT/ledger.jsonl")" >> "$LOG"
echo "STATUS_AFTER $(git status --porcelain | wc -l) changed paths" >> "$LOG"
echo DONE >> "$LOG"
