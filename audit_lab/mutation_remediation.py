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
        # Retargeted at 7eec382: the original target is now a strict characterization xfail,
        # which exits 0 whether or not the code is mutated (see
        # windows_mutation_reaudit_7eec382_attempt1_xfail_targets.txt). Under fail-closed exact
        # freshness the sweep cannot see it (attempt2); the vintage oracle does.
        T + "test_oracle_m2_temporal.py::test_s02_revision_is_used_only_after_it_is_available",
    ),
    (
        "freshness_strict_availability_boundary",
        "src/quantlab/data/temporal.py",
        "if row.clock.availability <= self.decision:",
        "if row.clock.availability < self.decision:",
        # Retargeted at 7eec382 (original target is now a strict CONTRACT xfail).
        SEM + "test_freshness_scheduled_reference_sweep_is_exact_safe_and_live",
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


RA = T + "test_reaudit_7eec382.py::"
# Mutants of the remediated code (7eec382). Each reverts one remediation property.
MUTANTS += [
    (
        "assessment_receipt_keeps_objective",
        "src/quantlab/discovery/search.py",
        "objective=None,\n        direction=direction,",
        "direction=direction,",
        RA + "test_m505_assessment_receipt_carries_no_ranking_objective",
    ),
    (
        "assessment_direction_re_estimated",
        "src/quantlab/discovery/search.py",
        "    direction = candidate.score.direction\n",
        "    direction = 0 if score.pearson is None else (1 if score.pearson > 0 else -1)\n",
        RA + "test_m505_frozen_direction_and_status",
    ),
    (
        "scheduled_reference_ignored",
        "src/quantlab/data/features.py",
        "expected = self.expected_reference or decision",
        "expected = decision",
        SEM + "test_freshness_scheduled_reference_sweep_is_exact_safe_and_live",
    ),
    (
        "scheduled_reference_accepts_newer_close",
        "src/quantlab/data/features.py",
        '(self.mode == "exact" and reference != expected)',
        '(self.mode == "exact" and reference < expected)',
        RA + "test_scheduled_reference_never_returns_unpublished_or_future_information",
    ),
    (
        "lot_grid_uses_binary_values",
        "src/quantlab/backtest/accounting.py",
        "(Fraction(str(value)) for value in (weight, nav, price, projected, lot))",
        "(Fraction(value) for value in (weight, nav, price, projected, lot))",
        SEM + "test_lot_rounding_reaches_every_exact_grid_target",
    ),
    (
        "panel_score_first_asset_only",
        "src/quantlab/discovery/scoring.py",
        "marginal = fsum(a.pearson or 0.0 for a in eligible_assets) / weight",
        "marginal = eligible_assets[0].pearson or 0.0",
        T + "test_remediation_m5.py::test_m501_score_matches_a_documented_panel_aggregation",
    ),
    (
        "feasibility_tolerance_loosened",
        "src/quantlab/backtest/intents.py",
        "SOLVER_BUDGET_TOLERANCE = 1e-9",
        "SOLVER_BUDGET_TOLERANCE = 1e-3",
        RA + "test_x02_material_budget_violation_is_rejected",
    ),
    (
        "horizon_binding_relaxed",
        "src/quantlab/integration/timing.py",
        'if config.timing != "close" or horizon != config.delay + 1:',
        'if config.timing != "close" or horizon < 1:',
        RA + "test_x01_execution_binding_and_bound_horizon_ic_match_oracle",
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
    applicable = sum("NOT APPLICABLE" not in x for x in lines if x.startswith("MUTANT"))
    lines.append(f"RESULT killed {killed}/{applicable} applicable ({len(MUTANTS)} defined)")
    with out.open("x", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")
    print("\n".join(lines))
    return 0 if killed == applicable else 1


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:]))
