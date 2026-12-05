"""Check that targeted M4 tests detect deliberate independent mathematical defects."""

import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CASES = (
    (
        "alpha",
        "realization <= fit_cutoff",
        "realization >= fit_cutoff",
        "test_regression_excludes_future_targets_from_fit",
    ),
    (
        "alpha",
        "origin + h",
        "origin + h - 1",
        "test_information_coefficients_and_horizon_alignment",
    ),
    (
        "alpha",
        "if len({item.observation for item in values.values()}) != 1:",
        "if False:",
        "test_alpha_cross_section_rejects_stale_row",
    ),
    (
        "volatility",
        "(residual < 0)",
        "(residual > 0)",
        "test_variance_recurrence_asymmetry_and_positivity",
    ),
    (
        "volatility",
        "h = regressors[test, -1]",
        "h = np.roll(regressors[:, -1], -1)[test]",
        "test_forecasts_have_common_origins_and_survive_future_amendment",
    ),
    (
        "volatility",
        "lrv += 2 *",
        "lrv += 0 *",
        "test_variance_losses_calibration_and_bartlett_oracle",
    ),
    ("fixed_income", "t * (t + 1 / m)", "t * t", "test_bond_closed_form_and_derivatives"),
    (
        "fixed_income",
        "curvature = first - np.exp(-x)",
        "curvature = np.exp(-x) - first",
        "test_nelson_siegel_recovers_independent_spots",
    ),
    ("portfolio", "constraint > 1e-9", "False", "test_mean_variance_and_explicit_constraints"),
    ("portfolio", "eigen[0] < -tolerance", "False", "test_mean_variance_and_explicit_constraints"),
    (
        "portfolio",
        "gross = min(target / sqrt(variance), max_gross)",
        "gross = target / sqrt(variance)",
        "test_shrinkage_risk_budgets_and_volatility_target",
    ),
)


def main():
    outcomes = []
    for module, original, replacement, test in CASES:
        with tempfile.TemporaryDirectory(prefix="quantlab-m4-mutant-") as scratch:
            root = Path(scratch)
            target = root / "quantlab"
            shutil.copytree(
                ROOT / "src/quantlab", target, ignore=shutil.ignore_patterns("__pycache__")
            )
            path = target / "research" / f"{module}.py"
            source = path.read_text(encoding="utf-8")
            if source.count(original) != 1:
                raise ValueError(f"expected exactly one mutation site: {original}")
            path.write_text(source.replace(original, replacement), encoding="utf-8")
            env = {**os.environ, "PYTHONPATH": str(root), "PYTHONDONTWRITEBYTECODE": "1"}
            probe = subprocess.check_output(
                [
                    sys.executable,
                    "-c",
                    f"import quantlab.research.{module} as m; print(m.__file__)",
                ],
                cwd=root,
                env=env,
                text=True,
            ).strip()
            if Path(probe).resolve() != path.resolve():
                raise RuntimeError("test runner resolved unmutated package")
            argv = [
                sys.executable,
                "-m",
                "pytest",
                "-q",
                "-p",
                "no:cacheprovider",
                f"{ROOT / 'tests/test_m4_research.py'}::{test}",
            ]
            result = subprocess.run(
                argv, cwd=root, env=env, capture_output=True, text=True, timeout=30
            )
            outcomes.append(
                {
                    "module": module,
                    "mutation": original,
                    "command": argv,
                    "detected": result.returncode == 1
                    and f"tests/test_m4_research.py::{test}" in result.stdout,
                    "stdout": result.stdout,
                    "stderr": result.stderr,
                    "exit": result.returncode,
                }
            )
    print(json.dumps(outcomes, indent=2))
    detected = sum(row["detected"] for row in outcomes)
    print(f"M4 MUTANTS DETECTED: {detected}/{len(outcomes)}")
    return int(detected != len(outcomes))


if __name__ == "__main__":
    raise SystemExit(main())
