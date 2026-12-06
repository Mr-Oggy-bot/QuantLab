"""Run defect-specific mutants in isolated copies of the corrected subject."""

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
AUDIT = "audit_lab/tests/"
INTEGRATION = "tests/integration/test_audit_remediation.py::"

CASES = (
    (
        "discovery_superset_exposed", "discovery/search.py",
        "candidate.discovery_boundary.require_disjoint(\n"
        "        data.partition_boundary(candidate.program.horizon, start=start)\n    )", "pass",
        "tests/integration/test_m6_prerequisites.py::test_assessment_rejects_observable_superset_before_scoring",
        "An assessment superset carries the earlier discovery observations even with a distinct hash.",
    ),
    (
        "validation_relabelled_assessment", "discovery/search.py",
        "if data.partition != PartitionRole.ASSESSMENT or candidate.discovery_boundary is None:",
        "if candidate.discovery_boundary is None:",
        "tests/integration/test_m6_prerequisites.py::test_chronological_partitions_purge_label_endpoints_and_bind_embargo",
        "A purged validation window remains a validation window and cannot become assessment.",
    ),
    (
        "ignored_import_allowed", "reproducibility/executables.py",
        "if relative.as_posix() not in self.tracked or target != path:",
        "if target != path:",
        "tests/integration/test_m6_prerequisites.py::test_provenance_rejects_ignored_imports_and_external_entrypoints",
        "Ignoring a program in Git does not authorize executing it in pinned research.",
    ),
    (
        "missing_label_fingerprint", "discovery/market.py",
        'if labels is not None and clock == "ordinal" and self._plan is None:', "if False:",
        "tests/integration/test_partition_lineage.py::"
        "test_reused_labels_are_refused_after_unrelated_predictor_changes[append]",
        "Appending a predictor cannot erase labels already consumed during discovery.",
    ),
    (
        "source_label_lineage_discarded", "discovery/market.py",
        "tape = self._lineage.tape if self._lineage else None", "tape = None",
        "tests/integration/test_partition_lineage.py::"
        "test_declared_source_interval_overlap_survives_label_and_roster_transforms",
        "Source intervals remain protected even if the same return observations are transformed.",
    ),
    (
        "historical_context_used_as_labels", "discovery/market.py",
        "origin_index = np.arange(max(start, self._owned_start), len(self.origins) - horizon)",
        "origin_index = np.arange(start, len(self.origins) - horizon)",
        "tests/integration/test_partition_lineage.py::"
        "test_m5_direction_and_receipts_with_shared_historical_context[1-1-1-positive_predictability]",
        "Historical feature context must never supply evaluable assessment labels.",
    ),
    (
        "first_asset_only",
        "discovery/scoring.py",
        "marginal = fsum(a.pearson or 0.0 for a in eligible_assets) / weight",
        "marginal = eligible_assets[0].pearson or 0.0",
        INTEGRATION + "test_conflicting_assets_and_constant_signal_keep_fixed_denominator",
        "The two opposite within-asset effects cancel in the registered panel mean.",
    ),
    (
        "late_reorientation",
        "discovery/search.py",
        "if oriented < 0:",
        "if False:",
        INTEGRATION + "test_assessment_uses_frozen_discovery_direction[1--1-sign_instability]",
        "An equal-magnitude opposite held-out direction is recorded as instability.",
    ),
    (
        "favored_signal_name",
        "discovery/search.py",
        "for signal, gate in ((left, right), (right, left)):",
        "for signal, gate in ((left, right), (right, left)):\n"
        '                if signal.parameter != "signal0":\n                    continue',
        AUDIT + "test_oracle_m5_discovery.py::test_search_is_equivariant_to_relabelling_signals",
        "Swapping input names preserves the generic proposal family after inverse relabelling.",
    ),
    (
        "ignore_cohort_gap",
        "discovery/scoring.py",
        "if count != total:",
        "if False:",
        AUDIT
        + "test_oracle_m5_discovery.py::test_s12_candidates_cannot_improve_rank_by_dropping_comparison_rows",
        "A candidate that drops the first sixty-three rows may participate only after a common warmup.",
    ),
    (
        "ignore_execution_delay",
        "integration/timing.py",
        "horizon != config.delay + 1",
        "False",
        INTEGRATION + "test_delayed_fill_changes_earned_label_and_idealized_has_no_economic_class",
        "One-session close delay misses the return ending at the next close.",
    ),
    (
        "silent_market_carry",
        "data/features.py",
        'return Freshness("exact" if kind in {"bar", "return"} else "carry")',
        'return Freshness("carry")',
        AUDIT + "test_oracle_m2_temporal.py::test_missing_latest_return_is_rejected_or_flagged",
        "The unpublished latest close cannot silently become the preceding close's feature.",
    ),
    (
        "binary_lot_floor",
        "backtest/accounting.py",
        "delta = w * v / p - q",
        "delta = Fraction(weight * nav / price - projected)",
        AUDIT + "test_oracle_m3_execution.py::test_f08_lot_rounding_reaches_exact_grid_target",
        "A decimal 0.29 target at NAV 100 and price 1 requires exactly 29 lots.",
    ),
    (
        "wrong_challenge_target",
        "evaluation/discovery_challenge.py",
        "y[1:] += amplitude * driver[:-1]",
        "y[1:] += amplitude * driver[1:]",
        INTEGRATION
        + "test_challenge_dgp_is_deterministic_and_matches_independent_assignment_oracle[interaction]",
        "The interaction is applied to the next return, so the frozen scalar assignment fails.",
    ),
)


def main():
    detected = 0
    for name, file, original, mutant, node, expected in CASES:
        print(name, expected, flush=True)
        with tempfile.TemporaryDirectory(prefix="quantlab-remediation-mutant-") as temporary:
            root = Path(temporary)
            for folder in ("src", "tests", "audit_lab"):
                shutil.copytree(
                    ROOT / folder, root / folder, ignore=shutil.ignore_patterns("__pycache__")
                )
            path = root / "src/quantlab" / file
            text = path.read_text(encoding="utf-8")
            if text.count(original) != 1:
                raise ValueError(f"{name} needs one mutation site")
            changed = text.replace(original, mutant)
            compile(changed, str(path), "exec")
            path.write_text(changed, encoding="utf-8")
            command = [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", node]
            proc = subprocess.run(
                command,
                cwd=root,
                env={**os.environ, "PYTHONPATH": str(root / "src")},
                capture_output=True,
                text=True,
                timeout=90,
                check=False,
            )
            print(proc.stdout.rstrip(), proc.stderr.rstrip())
            caught = proc.returncode == 1 and "1 failed" in proc.stdout
            detected += caught
            print("DETECTED" if caught else "UNVERIFIED OR SURVIVED", name)
    print(f"AUDIT REMEDIATION MUTANTS DETECTED: {detected}/{len(CASES)}")
    return int(detected != len(CASES))


if __name__ == "__main__":
    raise SystemExit(main())
