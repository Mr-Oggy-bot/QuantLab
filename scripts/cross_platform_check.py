"""Compare matched-version Windows/Linux numerical outputs under fixed tolerances."""

import argparse
import hashlib
import json
from pathlib import Path
import numpy as np
from quantlab.reproducibility.config import ExperimentConfig
from quantlab.reproducibility.manifest import environment_snapshot, git_state, utc_now
from quantlab.simulation import generate

ROOT = Path(__file__).resolve().parents[1]
RTOL = 1e-12
ATOL = 1e-14


def configs():
    common = dict(
        n_periods=512,
        n_assets=3,
        n_signals=4,
        volatility=0.01,
        cross_correlation=0.3,
        signal_persistence=0.9,
    )
    return [
        dict(generator="null_market", **common),
        dict(generator="null_market", **common, innovation="student_t", student_t_df=6),
        dict(generator="planted_signal", **common, signal_ic=0.1),
        dict(
            generator="garch_market",
            n_periods=512,
            n_assets=3,
            n_signals=4,
            omega=5e-6,
            alpha=0.08,
            beta=0.87,
            cross_correlation=0.3,
        ),
        dict(
            generator="garch_market",
            n_periods=512,
            n_assets=3,
            n_signals=4,
            omega=5e-6,
            alpha=0.08,
            beta=0.87,
            cross_correlation=0.3,
            innovation="student_t",
            student_t_df=8,
        ),
        dict(
            generator="factor_market",
            n_periods=512,
            n_assets=3,
            n_signals=4,
            loadings=[[1.0, 0.2], [0.4, 1.1], [-0.2, 0.8]],
            factor_covariance=[[0.0001, 0.00002], [0.00002, 0.0002]],
            idiosyncratic_volatility=[0.005, 0.01, 0.02],
            means=[0.0, 0.0, 0.0],
            signal_coefficients=[0.001, 0.0, -0.001],
        ),
    ]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=["export", "verify"])
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    d = args.directory
    if args.mode == "export":
        d.mkdir(parents=True, exist_ok=False)
        markets = []
        arrays = {}
        for i, config in enumerate(configs()):
            cfg = ExperimentConfig(
                name=f"cross_platform_{i}",
                description="Numerical cross-platform comparison",
                seed=8713 + i,
                market=config,
            )
            market = generate(cfg.market, cfg.seed)
            markets.append(cfg.model_dump(mode="json"))
            arrays[f"returns_{i}"] = market.returns
            arrays[f"signals_{i}"] = market.signals
            if "conditional_variance" in market.oracle_state:
                arrays[f"variance_{i}"] = market.oracle_state["conditional_variance"]
        with (d / "windows_arrays.npz").open("xb") as f:
            np.savez(f, **arrays)
        record = dict(
            configs=markets,
            environment=environment_snapshot(),
            git=git_state(ROOT),
            rtol=RTOL,
            atol=ATOL,
            fixture_sha256=hashlib.sha256((d / "windows_arrays.npz").read_bytes()).hexdigest(),
        )
        with (d / "windows.json").open("x", encoding="utf-8") as f:
            json.dump(record, f, indent=2)
        print("WINDOWS FIXTURE CREATED:", d)
    else:
        w = json.loads((d / "windows.json").read_text())
        assert w["rtol"] == RTOL and w["atol"] == ATOL
        assert (
            hashlib.sha256((d / "windows_arrays.npz").read_bytes()).hexdigest()
            == w["fixture_sha256"]
        )
        records = []
        with np.load(d / "windows_arrays.npz", allow_pickle=False) as fixtures:
            for i, raw in enumerate(w["configs"]):
                cfg = ExperimentConfig.model_validate(raw)
                market = generate(cfg.market, cfg.seed)
                output = {"returns": market.returns, "signals": market.signals}
                if "conditional_variance" in market.oracle_state:
                    output["variance"] = market.oracle_state["conditional_variance"]
                for label, actual in output.items():
                    expected = fixtures[f"{label}_{i}"]
                    np.testing.assert_allclose(actual, expected, rtol=RTOL, atol=ATOL)
                    records.append(
                        dict(
                            case=i,
                            generator=cfg.market.generator,
                            array=label,
                            max_absolute_difference=float(np.max(np.abs(actual - expected))),
                            maximum_tolerance_ratio=float(
                                np.max(np.abs(actual - expected) / (ATOL + RTOL * np.abs(expected)))
                            ),
                            bit_identical=bool(np.array_equal(actual, expected)),
                        )
                    )
        manifest = dict(
            schema_version="comparison-1",
            run_id=d.name,
            classification="exploratory",
            status="verified",
            windows=w,
            linux_environment=environment_snapshot(),
            linux_git=git_state(ROOT),
            results=records,
            source_match=w["git"]["source_sha256"] == git_state(ROOT)["source_sha256"],
        )
        with (d / "manifest.json").open("x", encoding="utf-8") as f:
            json.dump(manifest, f, indent=2)
        print("CROSS-PLATFORM OUTPUTS VERIFIED:", len(records), "arrays; rtol", RTOL, "atol", ATOL)
        print("MAXIMUM ABSOLUTE DIFFERENCE:", max(x["max_absolute_difference"] for x in records))


if __name__ == "__main__":
    main()
