#!/bin/bash
# Registered production pilots in fresh WSL2 clones (lab at LAB_COMMIT, subject at SUBJECT).
# Usage: bash calibration_lab/run_production_pilots_wsl.sh LAB_COMMIT SUBJECT OUT_LINUX CONFIG...
# Clones go to a new unique directory (never deleted by this script; remove manually).
# The harness refuses a registered run unless the subject clone is at the config's
# subject_commit, clean, without ignored .py, and is the module actually imported.
# As in run_pilots_wsl.sh, only run directories not tracked at LAB_COMMIT and the ledger lines
# appended by this batch are copied to OUT_LINUX.
set -u
LAB_COMMIT=$1; SUBJECT=$2; OUT=$3; shift 3
BASE=/home/wibblebonk/m6prod_${LAB_COMMIT}_$(date +%Y%m%dT%H%M%S)
VENV=/home/wibblebonk/.venvs/quantlab-claude-m3/bin/python
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONUTF8=1
if [ -e "$BASE" ]; then echo "refusing: $BASE exists" >&2; exit 2; fi
if [ -e "$OUT/ledger.jsonl" ] || [ -e "$OUT/pilot_console.txt" ]; then
    echo "refusing: $OUT already holds a batch" >&2; exit 2
fi
mkdir -p "$BASE" "$OUT"
git clone -q --no-checkout /mnt/c/Projects/QuantLab "$BASE/lab"
git -C "$BASE/lab" -c advice.detachedHead=false checkout -q "$LAB_COMMIT"
git clone -q --no-checkout /mnt/c/Projects/QuantLab "$BASE/subject"
git -C "$BASE/subject" -c advice.detachedHead=false checkout -q "$SUBJECT"
export QUANTLAB_SUBJECT_SRC="$BASE/subject/src" PYTHONPATH="$BASE/subject/src"
cd "$BASE/lab"
LOG="$OUT/pilot_console.txt"
EXP=experiments/claude_m6_calibration
PRE=$( [ -f "$EXP/ledger.jsonl" ] && wc -l < "$EXP/ledger.jsonl" || echo 0 )
{ echo "CLONE_HEAD $(git rev-parse HEAD)"; echo "SUBJECT_HEAD $(git -C "$BASE/subject" rev-parse HEAD)";
  echo "STATUS $(git status --porcelain | wc -l) changed paths; subject $(git -C "$BASE/subject" status --porcelain | wc -l)";
  uname -a; $VENV --version; } > "$LOG"
for cfg in "$@"; do
    echo "COMMAND $VENV -m calibration_lab.harness $cfg" >> "$LOG"
    t0=$(date +%s)
    /usr/bin/time -v $VENV -m calibration_lab.harness "$cfg" >> "$LOG" 2>&1
    echo "EXIT $? elapsed_s $(( $(date +%s) - t0 ))" >> "$LOG"
done
for d in "$EXP"/*/; do
    d=${d%/}
    if [ -z "$(git ls-files "$d")" ]; then cp -r "$d" "$OUT/"; fi
done
tail -n +$((PRE + 1)) "$EXP/ledger.jsonl" > "$OUT/ledger.jsonl"
echo "LEDGER_PRE_EXISTING_LINES $PRE BATCH_LINES $(wc -l < "$OUT/ledger.jsonl")" >> "$LOG"
echo "STATUS_AFTER $(git status --porcelain | wc -l) changed paths" >> "$LOG"
echo "CLONES_LEFT_FOR_MANUAL_REMOVAL $BASE" >> "$LOG"
echo DONE >> "$LOG"
