"""Check that specific M6 defects are exposed in isolated test copies."""

import os
import shutil
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
CASES = (
    (
        "pointwise_maximum",
        "testing.py",
        "maxima = np.maximum.accumulate(bootstrap[:, order][:, ::-1], axis=1)[:, ::-1]",
        "maxima = bootstrap[:, order]",
        "test_stepdown_uses_joint_maxima_ties_and_running_maximum",
    ),
    (
        "remove_monotone_stepdown",
        "testing.py",
        "np.maximum.accumulate((1 + counts) / (1 + len(bootstrap)))",
        "(1 + counts) / (1 + len(bootstrap))",
        "test_stepdown_uses_joint_maxima_ties_and_running_maximum",
    ),
    (
        "drop_finite_draw_correction",
        "testing.py",
        "np.maximum.accumulate((1 + counts) / (1 + len(bootstrap)))",
        "np.maximum.accumulate(counts / len(bootstrap))",
        "test_stepdown_uses_joint_maxima_ties_and_running_maximum",
    ),
    (
        "uncentered_bootstrap",
        "testing.py",
        "centered = x - (_moving_center(x, plan.block_length) if moving else x.mean(axis=0))",
        "centered = x",
        "test_joint_null_bootstrap_discards_candidate_mean_but_preserves_noise",
    ),
    (
        "validation_contamination",
        "family.py",
        "family.validation.require_disjoint(boundary)",
        "pass",
        "test_frozen_orientation_detects_reversal_and_overlap_abstains",
    ),
)


def main() -> int:
    detected = 0
    for name, module, original, mutant, test in CASES:
        with TemporaryDirectory(prefix="quantlab-m6-mutant-") as temporary:
            root = Path(temporary)
            shutil.copytree(
                ROOT / "src", root / "src", ignore=shutil.ignore_patterns("__pycache__")
            )
            fixture = root / "test_m6_falsification.py"
            shutil.copyfile(ROOT / "tests" / fixture.name, fixture)
            path = root / "src/quantlab/falsification" / module
            text = path.read_text(encoding="utf-8")
            if text.count(original) != 1:
                raise ValueError(f"{name} needs exactly one mutation site")
            modified = text.replace(original, mutant)
            compile(modified, str(path), "exec")
            path.write_text(modified, encoding="utf-8")
            result = subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "pytest",
                    "-q",
                    "-p",
                    "no:cacheprovider",
                    f"{fixture}::{test}",
                ],
                cwd=root,
                env={**os.environ, "PYTHONPATH": str(root / "src")},
                capture_output=True,
                text=True,
                timeout=90,
                check=False,
            )
            caught = (
                result.returncode == 1
                and "1 failed" in result.stdout
                and "AssertionError" in result.stdout
            )
            if not caught:
                print(result.stdout, result.stderr)
            print("DETECTED" if caught else "UNVERIFIED OR SURVIVED", name, flush=True)
            detected += caught
    print(f"M6 MUTANTS DETECTED: {detected}/{len(CASES)}")
    return int(detected != len(CASES))


if __name__ == "__main__":
    raise SystemExit(main())
