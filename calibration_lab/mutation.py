"""Expanded mutation suite: each defect must be caught for its intended mathematical reason.

Usage: python -m calibration_lab.mutation OUTFILE [COMMIT]

``calibration_lab`` and ``pyproject.toml`` are extracted from COMMIT (default HEAD) with
``git archive`` into a temporary directory, so no worktree is ever modified. For each mutant:
1. the pattern must occur exactly once;
2. the targeted test must FAIL on the mutant, **with an AssertionError**. A failure through
   any other exception (TypeError, IndexError, ...) is recorded as WRONG_REASON and does not
   count as a kill;
3. the targeted test must PASS on the restored original.
"""

from __future__ import annotations

import io
import os
import re
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
T = "calibration_lab/tests/"
RS, MT, AM, EV, DZ = (
    T + "test_oracles_resampling.py::",
    T + "test_oracles_multiple_testing.py::",
    T + "test_arms_metrics.py::",
    T + "test_environments.py::",
    T + "test_design.py::",
)
R, M, A, MX, E = (
    "calibration_lab/oracles/resampling.py",
    "calibration_lab/oracles/multiple_testing.py",
    "calibration_lab/arms.py",
    "calibration_lab/metrics.py",
    "calibration_lab/environments.py",
)

# (name, file, old, new, target test, mathematical reason)
MUTANTS = [
    (
        "null_centring_removed",
        R,
        "num = theta_star - theta if centre else theta_star",
        "num = theta_star",
        RS + "test_null_centring_removes_the_sample_effect",
        "uncentred draws reproduce the alternative, so a true effect is never rejected",
    ),
    (
        "independent_column_resampling",
        R,
        "theta_star = w @ d / n",
        "theta_star = np.column_stack([np.roll(w, 7 * j, axis=0) @ d[:, j] for j in range(k)]) / n",
        RS + "test_joint_resampling_learns_perfect_dependence",
        "max-T over identical columns must equal the marginal law; independent draws inflate it",
    ),
    (
        "stepdown_order_ascending",
        R,
        'order = act[np.argsort(-t[act], kind="stable")]',
        'order = act[np.argsort(t[act], kind="stable")]',
        RS + "test_stepdown_equals_closed_testing_and_decisions",
        "stepdown must start from the largest statistic (closed-testing shortcut)",
    ),
    (
        "stepdown_not_monotone",
        R,
        "running = max(running, (1 + np.sum(mx >= t[j])) / (b + 1))",
        "running = (1 + np.sum(mx >= t[j])) / (b + 1)",
        RS + "test_stepdown_equals_closed_testing_and_decisions",
        "adjusted p-values must be monotone in the stepdown order (closed testing)",
    ),
    (
        "holm_not_monotone",
        M,
        "running = max(running, min(1.0, (m - rank) * p[idx]))",
        "running = min(1.0, (m - rank) * p[idx])",
        MT + "test_hand_case_four_hypotheses",
        "Holm adjusted p-values take a running max",
    ),
    (
        "bh_no_cumulative_min",
        M,
        "running = min(running, min(1.0, m * p[idx] / (rank + 1)))",
        "running = min(1.0, m * p[idx] / (rank + 1))",
        MT + "test_hand_case_ties",
        "BH adjusted p-values take a running min from the top",
    ),
    (
        "bootstrap_ties_favour_rejection",
        R,
        "out[j] = (1 + np.sum(col >= t[j])) / (b + 1)",
        "out[j] = (1 + np.sum(col > t[j])) / (b + 1)",
        RS + "test_ties_between_statistic_and_draws_count_against_rejection",
        "ties must count against rejection to keep the p-value valid",
    ),
    (
        "studentisation_removed",
        R,
        "se = theta_star.std(axis=0, ddof=1)\n",
        "se = np.ones(k)\n",
        RS + "test_studentisation_makes_statistics_scale_invariant",
        "without studentisation the statistics are not scale-invariant",
    ),
    (
        "stationary_block_probability_wrong",
        R,
        "new = rng.random((draws, n)) < 1.0 / mean_block",
        "new = rng.random((draws, n)) < 1.0 - 1.0 / mean_block",
        RS + "test_stationary_bootstrap_block_length_is_geometric_with_requested_mean",
        "block lengths must be geometric with mean L",
    ),
    (
        "degenerate_statistic_not_abstained",
        R,
        "degenerate = constant | ~np.isfinite(se) | (se <= 0)",
        "degenerate = ~np.isfinite(se)",
        RS + "test_constant_score_abstains_and_is_excluded_from_the_max",
        "a zero-variance score has t = inf; it must abstain, not be rejected",
    ),
    (
        "assessment_abstention_ignored",
        A,
        "abst = ~np.isfinite(t)",
        "abst = np.zeros(t.shape, bool)",
        AM + "test_degenerate_assessment_score_abstains_in_every_arm",
        "constant assessment scores must abstain in every arm",
    ),
    # Equivalent mutant (recorded, not run): weakening column_t's degenerate test to
    # ~isfinite(se) survives because t = theta / 0 = inf is caught by the abstention rule
    # abst = ~isfinite(t) (attempt 1, e488fc3).
    (
        "discovery_sees_future_rows",
        A,
        "disc, assess = scores[dwin], scores[awin]",
        "disc, assess = scores[: cfg.periods], scores[awin]",
        AM + "test_discovery_never_reads_gap_or_assessment_rows",
        "selection must use only the discovery information set",
    ),
    (
        "direction_re_estimated_on_assessment",
        A,
        'out["D"] = _bootstrap_arm("D", assess[:, sel] * direction, sel, direction, idx, cfg)',
        'out["D"] = _bootstrap_arm("D", assess[:, sel] * np.sign(assess[:, sel].mean(0)), '
        "sel, direction, idx, cfg)",
        AM + "test_direction_is_frozen_before_assessment",
        "the tested direction must be frozen before assessment",
    ),
    (
        "overlapping_partitions",
        A,
        "a0 = self.discovery + self.gap",
        "a0 = self.discovery // 2",
        AM + "test_windows_are_disjoint_and_chronological",
        "discovery and assessment windows must be disjoint and ordered",
    ),
    (
        "failed_hypotheses_dropped_from_family",
        MX,
        '"family": int(sel.size),',
        '"family": int(np.sum(rej | abst)),',
        AM + "test_score_outcome_hand_case",
        "every frozen hypothesis, rejected or not, belongs to the family",
    ),
    (
        "failed_candidates_missing_from_provenance",
        A,
        'provenance.append({"candidate": int(j), "decision": "degenerate_in_discovery"})',
        "pass",
        AM + "test_every_candidate_has_a_provenance_record_including_failures",
        "failures must be recorded in the provenance, never silently removed",
    ),
    (
        "fwer_counts_any_rejection",
        MX,
        'fw = sum(r["V"] >= 1 for r in records)',
        'fw = sum(r["R"] >= 1 for r in records)',
        AM + "test_fdr_is_the_mean_of_per_replication_fdp_not_pooled",
        "FWER counts replications with at least one FALSE rejection",
    ),
    (
        "fdr_pooled_instead_of_mean_fdp",
        MX,
        'fdp = np.array([r["V"] / max(r["R"], 1) for r in records])',
        'fdp = np.full(n, sum(r["V"] for r in records) / max(1, sum(r["R"] for r in records)))',
        AM + "test_fdr_is_the_mean_of_per_replication_fdp_not_pooled",
        "FDR is E[FDP] over replications, not pooled V/R",
    ),
    (
        "abstentions_underreported",
        MX,
        '"abstained": int(abst.sum()),',
        '"abstained": 0,',
        AM + "test_abstentions_are_counted_not_hidden",
        "abstentions must be reported",
    ),
    (
        "stress_family_gates_error_control",
        E,
        'return self.kind == "null" and self.assumption in {"supported", "supported_slow"}',
        'return self.kind in {"null", "stress"}',
        EV + "test_metadata_and_gating",
        "out-of-assumption (non-stationary) families must never count as confirmatory evidence",
    ),
    (
        "dedup_disabled",
        A,
        "        if corr is not None:\n            dup =",
        "        if False:\n            dup =",
        AM + "test_e_family_has_one_member_per_correlation_cluster",
        "arm E freezes one representative per equivalence class",
    ),
    (
        "vault_reusable",
        A,
        "        if self.opened:\n",
        "        if False:\n",
        AM + "test_vault_is_one_shot_and_requires_a_frozen_family",
        "the assessment window is opened once",
    ),
    (
        "fixed_direction_ignored",
        A,
        "direction = np.where(free, np.sign(np.nan_to_num(t)), fixed).astype(int)",
        "direction = np.sign(np.nan_to_num(t)).astype(int)",
        AM + "test_net_of_cost_hypotheses_are_tested_only_as_written",
        "a one-sided net-of-cost hypothesis must never be sign-flipped (costs become income)",
    ),
    (
        "composite_mechanism_counted",
        MX,
        "and (allowed is None or mech[i] in allowed)",
        "",
        AM + "test_composite_mechanism_label_is_not_counted_as_recovery",
        "only representable mechanisms count; recovery is a proportion in [0, 1]",
    ),
    (
        "studentize_config_ignored",
        A,
        "studentize=cfg.studentize, block=cfg.block)",
        'studentize="bootstrap_se", block=cfg.block)',
        AM + "test_arm_d_uses_the_configured_studentisation",
        "the configured studentiser must reach the bootstrap statistics",
    ),
    (
        "block_studentiser_strided_not_blocks",
        R,
        "means_star = col[indices].reshape(draws, kb, block).mean(axis=2)",
        "means_star = col[indices].reshape(draws, block, kb).mean(axis=1)",
        RS + "test_block_studentisers_hand_case",
        "per-draw block means must average whole resampled blocks, not strided samples",
    ),
    (
        "wilson_gate_off_by_one",
        "calibration_lab/design.py",
        "if wilson_upper(mid, n) <= bound:",
        "if wilson_upper(mid, n) < bound - 1e-3:",
        DZ + "test_max_passing_count_matches_brute_force",
        "the gate's passing region must be computed exactly",
    ),
    (
        "conformance_accepts_engine_without_external_indices",
        "calibration_lab/adapters/conformance.py",
        "if not engine.supports_external_indices:",
        "if False:",
        T + "test_adapters.py::test_conformance_detects_broken_engines",
        "an engine that cannot replay given indices cannot be compared exactly",
    ),
    (
        "joint_gate_ignores_pooled_bound",
        "calibration_lab/design.py",
        "return float(dist[: pooled_max + 1].sum())",
        "return float(dist.sum())",
        DZ + "test_joint_e1_e2_reduces_to_known_cases",
        "the pooled E2 requirement must restrict the E1 acceptance region",
    ),
]


def run_test(root: Path, test: str):
    env = dict(os.environ, PYTHONPATH=str(root), OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1")
    cmd = [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", "-rf", "-x", test]
    res = subprocess.run(cmd, cwd=root, env=env, capture_output=True, text=True)
    # Reason = the first exception named on a traceback "E" line. Plain ``assert`` failures
    # are reported as "E   assert ..." (AssertionError); a failed pytest.raises as "Failed".
    names = [n.split(".")[-1] for n in re.findall(r"^E\s+([A-Za-z_][\w.]*):", res.stdout, re.M)]
    named = [n for n in names if n.endswith(("Error", "Exception")) or n == "Failed"]
    if named:
        reason = named[0]
    elif re.search(r"^E\s+assert\b", res.stdout, re.M):
        reason = "AssertionError"
    else:
        reason = None
    return res.returncode, reason


def git_rev(commit):
    cmd = ["git", "-C", str(ROOT), "rev-parse", commit]
    return subprocess.run(cmd, capture_output=True, text=True).stdout.strip()


def main(outfile, commit="HEAD"):
    lines = [
        "COMMIT " + git_rev(commit),
        f"PYTHON {sys.executable}",
    ]
    killed = 0
    with tempfile.TemporaryDirectory() as tmp:
        blob = subprocess.run(
            ["git", "-C", str(ROOT), "archive", commit, "calibration_lab", "pyproject.toml"],
            check=True,
            capture_output=True,
        ).stdout
        with tarfile.open(fileobj=io.BytesIO(blob)) as tar:
            tar.extractall(tmp, filter="data")
        root = Path(tmp)
        for name, rel, old, new, test, reason in MUTANTS:
            path = root / rel
            original = path.read_text(encoding="utf-8")
            count = original.count(old)
            if count != 1:
                lines.append(f"MUTANT {name}: NOT APPLICABLE (pattern count {count})")
                continue
            path.write_text(original.replace(old, new), encoding="utf-8")
            code, exc = run_test(root, test)
            path.write_text(original, encoding="utf-8")
            restored, _ = run_test(root, test)
            if code != 0 and exc in {"AssertionError", "Failed"} and restored == 0:
                verdict = "KILLED"
                killed += 1
            elif code != 0 and restored == 0:
                verdict = f"WRONG_REASON ({exc})"
            else:
                verdict = "SURVIVED"
            lines.append(
                f"MUTANT {name}: mutated_exit={code} exception={exc} "
                f"restored_exit={restored} {verdict} | {reason}"
            )
    applicable = sum("NOT APPLICABLE" not in x for x in lines if x.startswith("MUTANT"))
    lines.append(f"RESULT killed {killed}/{applicable} applicable ({len(MUTANTS)} defined)")
    with open(outfile, "x", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")
    print("\n".join(lines))
    return 0 if killed == applicable == len(MUTANTS) else 1


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:]))
