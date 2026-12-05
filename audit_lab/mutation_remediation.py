"""Show that the expanded audit tests can fail: apply known mutants to an extracted subject.

Usage: python audit_lab/mutation_remediation.py OUTFILE SUBJECT_COMMIT

Each mutant is a single literal substitution in the extracted copy (never in any worktree).
The targeted audit test must FAIL on the mutant and PASS on the restored original.
Writes an exclusive OUTFILE with one line per mutant and a final RESULT line.
"""

import io
import os
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path

LAB = Path(__file__).resolve().parent
REPO = LAB.parent
T = "audit_lab/tests/"
SEM = T + "test_remediation_semantics.py::"
MUTANTS = [
    (
        "freshness_ignores_availability",
        "src/quantlab/data/temporal.py",
        "if row.clock.availability <= self.decision:",
        "if True:",
        # Unavailable rows enter the history, but a second availability check rejects the
        # window (defence in depth), so the visible effect is: stale windows now rejected.
        SEM + "test_freshness_stale_windows_are_returned_today",
    ),
    (
        "freshness_strict_availability_boundary",
        "src/quantlab/data/temporal.py",
        "if row.clock.availability <= self.decision:",
        "if row.clock.availability < self.decision:",
        SEM + "test_freshness_sweep_matches_brute_force_and_reports_true_observation",
    ),
    (
        "lot_overbuys_one_lot",
        "src/quantlab/backtest/engine.py",
        "math.copysign(_round_lot(abs(x), lot), x)",
        "math.copysign(_round_lot(abs(x), lot) + (lot or 0.0), x)",
        SEM + "test_lot_rounding_guard_never_overbuys_and_never_overdraws",
    ),
    (
        "sortino_downside_subset",
        "src/quantlab/backtest/metrics.py",
        "dd = math.sqrt(float(np.mean(np.minimum(x, 0.0) ** 2)))",
        "dd = math.sqrt(float(np.mean(np.minimum(x[x < 0], 0.0) ** 2)))",
        SEM + "test_f13_sortino_uses_full_sample_downside_deviation",
    ),
    (
        "newey_west_bandwidth_off_by_one",
        "src/quantlab/backtest/inference.py",
        "(1.0 - j / (lags + 1.0))",
        "(1.0 - j / (lags + 2.0))",
        SEM + "test_f14_newey_west_bartlett_weights_hand_case",
    ),
    (
        "embargo_before_test_fold",
        "src/quantlab/backtest/splits.py",
        "embargoed = (j >= b) & (j < b + embargo)",
        "embargoed = (j < a) & (j >= a - embargo)",
        SEM + "test_f15_purged_kfold_matches_double_loop_oracle",
    ),
    (
        "adapter_single_precision_index",
        "src/quantlab/backtest/adapters.py",
        "close = initial_price * np.cumprod(1.0 + r, axis=0)",
        "close = initial_price * np.cumprod((1.0 + r).astype(np.float32), axis=0).astype(float)",
        SEM + "test_f9_total_return_index_drift_within_forward_error_bound",
    ),
    (
        "m5_score_last_instrument",
        "src/quantlab/discovery/search.py",
        "scores = evaluation.values[index, 0]",
        "scores = evaluation.values[index, -1]",
        T + "test_remediation_m5.py::test_m501_score_tracks_column_zero_under_every_rotation",
    ),
]


def run_test(subject, test):
    env = dict(os.environ)
    env.update(
        PYTHONPATH=str(subject / "src"),
        QUANTLAB_AUDIT_SUBJECT=str(subject),
        OMP_NUM_THREADS="2",
        OPENBLAS_NUM_THREADS="2",
        MKL_NUM_THREADS="2",
    )
    cmd = [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", "-x", test]
    return subprocess.run(cmd, cwd=REPO, env=env, capture_output=True, text=True).returncode


def main(outfile, commit):
    out = Path(outfile)
    lines = [f"SUBJECT {commit}", f"PYTHON {sys.executable}"]
    killed = 0
    with tempfile.TemporaryDirectory() as tmp:
        blob = subprocess.run(
            ["git", "-C", str(REPO), "archive", commit], check=True, capture_output=True
        ).stdout
        with tarfile.open(fileobj=io.BytesIO(blob)) as tar:
            tar.extractall(tmp, filter="data")
        subject = Path(tmp)
        for name, rel, old, new, test in MUTANTS:
            path = subject / rel
            original = path.read_text(encoding="utf-8")
            if original.count(old) != 1:
                lines.append(f"MUTANT {name}: NOT APPLICABLE (pattern count {original.count(old)})")
                continue
            path.write_text(original.replace(old, new), encoding="utf-8")
            mutated = run_test(subject, test)
            path.write_text(original, encoding="utf-8")
            restored = run_test(subject, test)
            ok = mutated != 0 and restored == 0
            killed += ok
            lines.append(
                f"MUTANT {name}: mutated_exit={mutated} restored_exit={restored} "
                f"{'KILLED' if ok else 'SURVIVED'}  test={test}"
            )
    lines.append(f"RESULT killed {killed}/{len(MUTANTS)}")
    with out.open("x", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")
    print("\n".join(lines))
    return 0 if killed == len(MUTANTS) else 1


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:]))
