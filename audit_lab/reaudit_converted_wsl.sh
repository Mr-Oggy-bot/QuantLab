#!/bin/bash
set -u
AUDIT=$1; SUBJECT=$2; OUT=$3
VENV=/home/wibblebonk/.venvs/quantlab-claude-m3/bin/python
B=/home/wibblebonk/reaudit_converted
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONUTF8=1
rm -rf "$B"; mkdir -p "$B" "$OUT"
git clone -q --no-checkout /mnt/c/Projects/QuantLab "$B/audit"
git -C "$B/audit" -c advice.detachedHead=false checkout -q "$AUDIT"
cd "$B/audit"
{
  echo "CLONE_HEAD $(git rev-parse HEAD)"; echo "STATUS $(git status --porcelain | wc -l) changed paths"
  uname -a; $VENV --version
  echo "COMMAND ruff check audit_lab"; $VENV -m ruff check audit_lab; echo "EXIT $?"
  echo "COMMAND ruff format --check audit_lab"; $VENV -m ruff format --check audit_lab; echo "EXIT $?"
  echo "COMMAND run_subject.py inner_suite.txt $SUBJECT"; $VENV audit_lab/run_subject.py "$B/inner_suite.txt" "$SUBJECT" | tail -3; echo "EXIT ${PIPESTATUS[0]}"
  echo "COMMAND run_subject.py inner_runxfail.txt $SUBJECT -- --runxfail"; $VENV audit_lab/run_subject.py "$B/inner_runxfail.txt" "$SUBJECT" -- --runxfail | tail -3; echo "EXIT ${PIPESTATUS[0]}"
} > "$OUT/80_converted_suite_summary.txt" 2>&1
cp "$B/inner_suite.txt" "$OUT/80_converted_suite_inner.txt"
cp "$B/inner_runxfail.txt" "$OUT/81_converted_suite_runxfail_inner.txt"
echo done
