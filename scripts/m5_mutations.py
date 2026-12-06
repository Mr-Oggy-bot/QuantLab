"""Exercise M5 leakage and numerical defenses with isolated source mutations."""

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
        "backed_by_assessment_suffix",
        "discovery/market.py",
        (("immutable_array(f.values[:count])", "f.values[:count]"),),
        "test_discovery_prefix_owns_only_its_eligible_buffer",
    ),
    (
        "future_lag",
        "discovery/language.py",
        (("not lower <= parameter <= MAX_WINDOW", "not -MAX_WINDOW <= parameter <= MAX_WINDOW"),),
        "test_parser_future_and_dimension_rejection",
    ),
    (
        "premature_label",
        "discovery/market.py",
        (("self.origins[origin_index + horizon]", "self.origins[origin_index + horizon - 1]"),),
        "test_label_realization_follows_decision_horizon",
    ),
    (
        "dimension_erasure",
        "discovery/language.py",
        (
            (
                'if a.dimension == b.dimension and op in {"add", "sub", "gt", "div"}:',
                'if op in {"add", "sub", "gt", "div"}:',
            ),
        ),
        "test_parser_future_and_dimension_rejection",
    ),
    (
        "forward_window",
        "discovery/evaluator.py",
        (("out[window - 1 :] = np.where", "out[: len(values)] = np.where"),),
        "test_generated_temporal_trees_match_independent_scalar_oracle",
    ),
    (
        "escaped_duplicate",
        "discovery/language.py",
        (('if op in {"mul", "add"}:', "if False:"),),
        "test_canonicalization_roundtrip_and_no_unsafe_identity",
    ),
    (
        "partition_bypass",
        "discovery/market.py",
        (('if dataset.manifest.partition != "synthetic_ground_truth":', "if False:"),),
        "test_sealed_and_non_synthetic_adapters_are_unreachable",
    ),
    (
        "missing_failed_receipt",
        "discovery/search.py",
        (
            (
                'ledger.append("outcome", **info, **outcome)',
                'if outcome["status"] != "rejected":\n'
                '            ledger.append("outcome", **info, **outcome)',
            ),
        ),
        "test_all_searches_retained_and_reproducible",
    ),
    (
        "false_incremental_truth",
        "evaluation/discovery_attribution.py",
        (
            (
                'edge("return_next", "conditionally_redundant", ("signal0", "signal1"))',
                'edge("return_next", "incremental_prediction", ("signal0", "signal1"))',
            ),
        ),
        "test_attribution_distinguishes_inheritance_and_redundancy",
    ),
    (
        "latent_transport",
        "discovery/market.py",
        (("if type(data) is not Observations:", "if False:"),),
        "test_latent_transport_rejected",
    ),
    (
        "stale_cross_section",
        "discovery/market.py",
        (
            (
                "row = view.require(source.kind, series, reference_time)",
                "row = view.history(source.kind, series)[-1]",
            ),
            ("if row.clock.observation != reference_time:", "if False:"),
            # This mutant reinstates the full stale-value behavior. With only the
            # original edits, the independent freshness guard still refuses it.
            ("freshness.require(row.clock.observation, day)", "pass"),
        ),
        "test_m2_cross_section_and_yield_reference_alignment",
    ),
    (
        "division_manufactures_value",
        "discovery/evaluator.py",
        (
            (
                "result = np.divide(a, b, out=np.full(shape, np.nan), where=valid)",
                "result = a / np.where(b == 0, 1.0, b)",
            ),
        ),
        "test_conditional_validity_and_division_failure",
    ),
)


def main():
    results = []
    for name, filename, edits, test in CASES:
        with tempfile.TemporaryDirectory(prefix="quantlab-m5-mutant-") as temp:
            root = Path(temp)
            target = root / "quantlab"
            shutil.copytree(
                ROOT / "src/quantlab", target, ignore=shutil.ignore_patterns("__pycache__")
            )
            path = target / filename
            code = path.read_text(encoding="utf-8")
            for before, after in edits:
                if code.count(before) != 1:
                    raise ValueError(f"mutation requires exactly one edit site: {name}")
                code = code.replace(before, after)
            path.write_text(code, encoding="utf-8")
            env = {**os.environ, "PYTHONPATH": str(root), "PYTHONDONTWRITEBYTECODE": "1"}
            import_name = "quantlab." + filename.removesuffix(".py").replace("/", ".")
            observed = subprocess.check_output(
                [sys.executable, "-c", f"import {import_name} as m; print(m.__file__)"],
                cwd=root,
                env=env,
                text=True,
            ).strip()
            if Path(observed).resolve() != path.resolve():
                raise RuntimeError("mutation verification resolved the shared module")
            argv = [
                sys.executable,
                "-m",
                "pytest",
                "-q",
                "-p",
                "no:cacheprovider",
                f"{ROOT / 'tests/test_m5_discovery.py'}::{test}",
            ]
            result = subprocess.run(
                argv, cwd=root, env=env, capture_output=True, text=True, timeout=30
            )
            detected = (
                result.returncode == 1 and f"tests/test_m5_discovery.py::{test}" in result.stdout
            )
            results.append(
                {
                    "mutation": name,
                    "command": argv,
                    "detected": detected,
                    "exit": result.returncode,
                    "stdout": result.stdout,
                    "stderr": result.stderr,
                }
            )
    print(json.dumps(results, indent=2))
    detected = sum(case["detected"] for case in results)
    print(f"M5 MUTANTS DETECTED: {detected}/{len(results)}")
    return int(detected != len(results))


if __name__ == "__main__":
    raise SystemExit(main())
