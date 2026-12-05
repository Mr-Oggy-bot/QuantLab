"""Run each leakage mutation in a disposable copy of the data module."""

import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TESTS = ROOT / "tests/test_m2_temporal.py"
MUTATIONS = (
    (
        "future_return",
        "temporal",
        "if label.start < decision:",
        "if False:",
        "test_future_return_leakage",
    ),
    (
        "centered_window",
        "features",
        'self.operation not in {"rolling_return", "volatility", "ew_mean", "momentum"}',
        'self.operation not in {"rolling_return", "volatility", "ew_mean", "momentum", "centered"}',
        "test_centered_rolling_window",
    ),
    (
        "full_sample_fit",
        "features",
        "if expression.fit_decisions[-1] >= view.decision:",
        "if False:",
        "test_full_sample_normalization",
    ),
    (
        "latest_revision",
        "temporal",
        "if row.clock.availability <= self.decision:",
        "if True:",
        "test_retrospective_revision",
    ),
    (
        "timezone_offset_ignored",
        "records",
        "if local.replace(tzinfo=None) != value.replace(tzinfo=None):",
        "if False:",
        "test_timezone_fold_and_gap",
    ),
    (
        "publication_advanced_one_period",
        "temporal",
        "if row.clock.availability <= self.decision:",
        'if row.clock.availability <= self.decision + __import__("datetime").timedelta(days=1):',
        "test_future_publication_and_explicit_missing",
    ),
    (
        "survivor_only_universe",
        "temporal",
        'states = (self._effective("membership", universe, key) for key in dimensions)',
        'states = (self._series["membership", universe, key][-1] for key in dimensions)',
        "test_surviving_assets_do_not_replace_historical_members",
    ),
    (
        "ignored_split",
        "temporal",
        "shares *= action.amount",
        "shares *= 1",
        "test_corporate_action_return_and_momentum",
    ),
    (
        "stale_cross_section",
        "features",
        "if any(value.observation != target.observation for value in values.values()):",
        "if False:",
        "test_cross_section_timestamp_mismatch",
    ),
    (
        "premature_index_membership",
        "temporal",
        "and row.clock.effective <= self.decision",
        "",
        "test_retrospective_index_membership",
    ),
    (
        "training_reads_delayed_label",
        "temporal",
        "if label.clock.availability > training_cutoff:",
        "if False:",
        "test_training_test_contamination",
    ),
)


def main():
    outcomes = []
    for name, module, original, replacement, test in MUTATIONS:
        with tempfile.TemporaryDirectory(prefix=f"quantlab-m2-{name}-") as scratch:
            root = Path(scratch)
            target = root / "quantlab"
            shutil.copytree(
                ROOT / "src/quantlab", target, ignore=shutil.ignore_patterns("__pycache__")
            )
            path = target / "data" / f"{module}.py"
            source = path.read_text(encoding="utf-8")
            if source.count(original) != 1:
                raise ValueError(f"mutation anchor must occur exactly once: {name}")
            path.write_text(source.replace(original, replacement), encoding="utf-8")
            env = {**os.environ, "PYTHONPATH": str(root), "PYTHONDONTWRITEBYTECODE": "1"}
            probe = subprocess.check_output(
                [sys.executable, "-c", f"import quantlab.data.{module} as m; print(m.__file__)"],
                cwd=root,
                env=env,
                text=True,
            ).strip()
            if Path(probe).resolve() != path.resolve():
                raise RuntimeError(f"mutation imported a different source: {probe}")
            argv = [
                sys.executable,
                "-m",
                "pytest",
                "-q",
                "-p",
                "no:cacheprovider",
                f"{TESTS}::{test}",
            ]
            run = subprocess.run(
                argv, cwd=root, env=env, capture_output=True, text=True, timeout=60
            )
            outcome = run.returncode == 1 and f"tests/test_m2_temporal.py::{test}" in run.stdout
            outcomes.append(
                {
                    "mutant": name,
                    "detected": outcome,
                    "command": argv,
                    "exit": run.returncode,
                    "stdout": run.stdout,
                    "stderr": run.stderr,
                }
            )
    print(json.dumps(outcomes, indent=2))
    detected = sum(row["detected"] for row in outcomes)
    print(f"M2 MUTANTS DETECTED: {detected}/{len(outcomes)}")
    return 0 if detected == len(outcomes) else 1


if __name__ == "__main__":
    raise SystemExit(main())
