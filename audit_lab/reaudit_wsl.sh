#!/bin/bash
# Independent clean-clone re-audit of an integration checkpoint (approved WSL2).
# Usage: bash audit_lab/reaudit_wsl.sh SUBJECT_SHA AUDIT_SHA PRIOR_SHA OUTDIR_LINUX
# Every step runs in a fresh clone of the shared repository at a pinned commit and logs
# COMMAND / EXIT / elapsed to its own file. Nothing is written to any existing worktree.
set -u
SUBJECT=$1
AUDIT=$2
PRIOR=$3
OUT=$4
REPO=/mnt/c/Projects/QuantLab
BASE=/home/wibblebonk/reaudit
VENV=/home/wibblebonk/.venvs/quantlab-claude-m3/bin/python
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONUTF8=1
mkdir -p "$OUT"
rm -rf "$BASE"
mkdir -p "$BASE"

clone() {  # clone SHA DIR
    git clone -q --no-checkout "$REPO" "$2"
    git -C "$2" -c advice.detachedHead=false checkout -q "$1"
}

step() {  # step NAME DIR command...
    local name=$1 dir=$2
    shift 2
    local log="$OUT/$name.txt"
    {
        echo "STEP $name"
        echo "CWD $dir"
        echo "HEAD $(git -C "$dir" rev-parse HEAD 2>/dev/null)"
        echo "STATUS_BEFORE $(git -C "$dir" status --porcelain 2>/dev/null | wc -l) changed paths"
        echo "COMMAND $*"
        echo
    } >"$log"
    local t0=$(date +%s%N)
    (cd "$dir" && "$@") >>"$log" 2>&1
    local code=$?
    local t1=$(date +%s%N)
    {
        echo
        echo "STATUS_AFTER $(git -C "$dir" status --porcelain 2>/dev/null | wc -l) changed paths"
        echo "EXIT $code elapsed_ms $(( (t1 - t0) / 1000000 ))"
    } >>"$log"
    echo "$name exit=$code"
}

S="$BASE/subject"
clone "$SUBJECT" "$S"
export PYTHONPATH="$S/src"
step 00_environment "$S" bash -c "uname -a; $VENV --version; $VENV -m pip freeze; git log -1 --format='%H %s'"
# Challenge first, while the clone is provably clean (the runner refuses a dirty tree).
mkdir -p "$BASE/challenge_subject_a" "$BASE/challenge_subject_b"
step 10_challenge_run_a "$S" "$VENV" scripts/m5_discovery_challenge.py "$BASE/challenge_subject_a"
step 11_challenge_run_b "$S" "$VENV" scripts/m5_discovery_challenge.py "$BASE/challenge_subject_b"
RA=$(ls "$BASE/challenge_subject_a" | head -1)
RB=$(ls "$BASE/challenge_subject_b" | head -1)
step 12_challenge_verify "$S" "$VENV" scripts/m5_discovery_challenge.py --verify \
    "$BASE/challenge_subject_a/$RA" "$BASE/challenge_subject_b/$RB"
mkdir -p "$OUT/challenge_subject"
cp "$BASE/challenge_subject_a/$RA/manifest.json" "$OUT/challenge_subject/manifest_a.json" 2>/dev/null
cp -r "$BASE/challenge_subject_a/$RA/trials" "$OUT/challenge_subject/trials_a" 2>/dev/null

step 20_ruff_check "$S" "$VENV" -m ruff check src tests
step 21_ruff_format "$S" "$VENV" -m ruff format --check src tests
step 22_pytest_full "$S" "$VENV" -m pytest -q -p no:cacheprovider
step 23_pytest_adopted_audit_lab "$S" "$VENV" -m pytest -q -p no:cacheprovider audit_lab/tests
step 30_mut_audit_remediation "$S" "$VENV" scripts/audit_remediation_mutations.py
step 31_mut_m5 "$S" "$VENV" scripts/m5_mutations.py
step 32_mut_m2_m5 "$S" "$VENV" scripts/m2_m5_mutations.py
step 33_mut_m3 "$S" "$VENV" scripts/m3_mutation_check.py
step 34_mut_m2 "$S" "$VENV" scripts/m2_mutations.py
step 35_mut_m4 "$S" "$VENV" scripts/m4_mutations.py
step 36_mut_m1 "$S" "$VENV" scripts/mutation_check.py
step 40_provenance_index "$S" "$VENV" scripts/experiment_provenance.py
step 41_historical_evidence "$S" "$VENV" scripts/m2_m5_evidence.py --historical

# Independent suite from a clean clone of the audit branch (PYTHONPATH reset by the runner).
A="$BASE/audit"
clone "$AUDIT" "$A"
step 50_independent_suite "$A" "$VENV" audit_lab/run_subject.py "$BASE/inner_suite.txt" "$SUBJECT"
cp "$BASE/inner_suite.txt" "$OUT/50_independent_suite_inner.txt" 2>/dev/null
step 51_independent_suite_runxfail "$A" "$VENV" audit_lab/run_subject.py "$BASE/inner_runxfail.txt" "$SUBJECT" -- --runxfail
cp "$BASE/inner_runxfail.txt" "$OUT/51_independent_suite_runxfail_inner.txt" 2>/dev/null
step 52_m5_chains "$A" "$VENV" audit_lab/verify_m5_chains.py "$SUBJECT" "$A"
step 53_evidence_from_013b0e7 "$A" "$VENV" audit_lab/verify_evidence.py 013b0e7 "$SUBJECT" --repo "$A"
step 54_evidence_from_5e5b763 "$A" "$VENV" audit_lab/verify_evidence.py 5e5b763 "$SUBJECT" --repo "$A"
step 55_evidence_from_8e5a451 "$A" "$VENV" audit_lab/verify_evidence.py 8e5a451 "$SUBJECT" --repo "$A" \
    --moved experiments/ledger.jsonl=experiments/claude_m3/ledger-at-8e5a451.jsonl

# Fresh package installation and import verification.
F="$BASE/freshvenv"
step 60_fresh_venv "$S" python3.12 -m venv "$F"
step 61_fresh_install "$S" "$F/bin/python" -m pip install --quiet .
step 62_fresh_pip_check "$S" "$F/bin/python" -m pip check
step 63_fresh_imports "$BASE" env -u PYTHONPATH "$F/bin/python" -c "import importlib, pkgutil, quantlab; mods=[m.name for m in pkgutil.walk_packages(quantlab.__path__, 'quantlab.')]; [importlib.import_module(m) for m in mods]; print(quantlab.__file__); print(len(mods), 'modules imported')"

# Challenge at the earlier checkpoint whose run the published 6/6 numbers come from.
P="$BASE/prior"
clone "$PRIOR" "$P"
mkdir -p "$BASE/challenge_prior"
step 70_challenge_prior "$P" env PYTHONPATH="$P/src" "$VENV" scripts/m5_discovery_challenge.py "$BASE/challenge_prior"
RP=$(ls "$BASE/challenge_prior" | head -1)
mkdir -p "$OUT/challenge_prior"
cp "$BASE/challenge_prior/$RP/manifest.json" "$OUT/challenge_prior/manifest.json" 2>/dev/null
echo DONE
