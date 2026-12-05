"""Preregistered serial factor calibration; append-only per-hypothesis records."""

import hashlib
import json
import math
import os
from pathlib import Path
import sys
import time

for key in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[key] = "1"

import numpy as np
from scipy import stats
from quantlab.evaluation.calibration import estimate_slope, summarize
from quantlab.evaluation.oracle import export_observations
from quantlab.research.features import feature_target
from quantlab.reproducibility.config import FactorMarketConfig, canonical_json
from quantlab.reproducibility.manifest import environment_snapshot, git_state, utc_now
from quantlab.simulation import generate

ROOT = Path(__file__).resolve().parents[1]
ACTIVE_RUN = None


def make_config(case):
    n = case["N"]
    # One shared factor and one alternating-loading factor; dependence changes B.
    b = np.column_stack(
        [np.full(n, 0.01 * np.sqrt(case["dependence"])), 0.003 * (-1.0) ** np.arange(n)]
    )
    d = np.linspace(0.008, 0.016, n)
    residual_variance = np.sum(b * b, axis=1) + d * d
    c = case["ic"] * np.sqrt(residual_variance / (1 - case["ic"] ** 2))
    return FactorMarketConfig(
        n_periods=case["T"],
        n_assets=n,
        n_signals=case["K"],
        loadings=b.tolist(),
        factor_covariance=((1.0, 0.0), (0.0, 1.0)),
        idiosyncratic_volatility=d.tolist(),
        means=[0.0] * n,
        signal_coefficients=c.tolist(),
        signal_persistence=case["phi"],
        innovation=case["innovation"],
        student_t_df=8 if case["innovation"] == "student_t" else None,
    )


def main():
    global ACTIVE_RUN
    spec_path = ROOT / "configs/m1_1_pilot.json"
    spec = json.loads(spec_path.read_text())
    replications = math.ceil(stats.norm.ppf(0.975) ** 2 / (4 * 0.05**2))
    cases = [spec["base"]]
    for key, levels in spec["vary_one_factor"].items():
        cases.extend([{**spec["base"], key: v} for v in levels])
    cases += [{**case, "ic": spec["paired_power_control"]["ic"]} for case in list(cases)]
    cases = list({canonical_json(c): c for c in cases}.values())
    stamp = utc_now().strftime("%Y%m%dT%H%M%S%fZ")
    directory = ROOT / "experiments" / f"{stamp}_m1_1_calibration"
    directory.mkdir(exist_ok=False)
    ACTIVE_RUN = directory
    provenance = git_state(ROOT)
    manifest = {
        "schema_version": "calibration-1",
        "run_id": directory.name,
        "kind": "statistical_calibration",
        "preregistration_id": spec["preregistration_id"],
        "configuration": spec,
        "config_sha256": hashlib.sha256(spec_path.read_bytes()).hexdigest(),
        "generator": "factor_market@1.0.0",
        "git": provenance,
        "environment": environment_snapshot(),
        "rng": "PCG64; SeedSequence.spawn(4)",
        "classification": "exploratory",
        "replications": replications,
        "cases": cases,
        "validated_configs": [make_config(c).model_dump(mode="json") for c in cases],
    }
    start, cpu = time.perf_counter(), time.process_time()
    summaries = []
    with (directory / "hypotheses.jsonl").open("x", encoding="utf-8") as ledger:
        for index, case in enumerate(cases):
            cfg = make_config(case)
            estimates = []
            case_start, case_cpu = time.perf_counter(), time.process_time()
            digest = hashlib.sha256()
            for rep in range(replications):
                if (
                    time.perf_counter() - case_start > spec["pilot_wall_seconds_per_configuration"]
                    or time.process_time() - case_cpu > spec["pilot_cpu_seconds_per_configuration"]
                ):
                    raise TimeoutError("preregistered configuration pilot budget exceeded")
                seed = spec["seed_root"] + index * replications + rep
                market = generate(cfg, seed)
                data = export_observations(market)
                x, y = feature_target(data, 0)
                estimate = estimate_slope(x[:, 0], y[:, 0])
                estimates.append(estimate)
                record = {
                    "hypothesis_id": f"case{index}_rep{rep}_asset0_signal0",
                    "case": index,
                    "replication": rep,
                    "seed": seed,
                    "config_sha256": hashlib.sha256(
                        canonical_json(cfg.model_dump(mode="json")).encode()
                    ).hexdigest(),
                    "true_slope": cfg.signal_coefficients[0],
                    "estimate": estimate.slope,
                    "standard_error": estimate.standard_error,
                    "p_value": estimate.p_value,
                    "lower": estimate.lower,
                    "upper": estimate.upper,
                    "rejected": estimate.p_value < spec["alpha"],
                    "data_hashes": market.content_hashes(),
                }
                text = canonical_json(record) + "\n"
                ledger.write(text)
                digest.update(text.encode())
            summary = summarize(estimates, cfg.signal_coefficients[0], spec["alpha"])
            lower, upper = stats.binom.ppf(
                spec["null_size_binomial_band"], replications, spec["alpha"]
            )
            summary.update(
                case=case,
                case_index=index,
                wall_seconds=time.perf_counter() - case_start,
                cpu_seconds=time.process_time() - case_cpu,
                size_within_preregistered_band=(
                    bool(lower <= summary["rejections"] <= upper) if case["ic"] == 0 else None
                ),
            )
            coverage_count = round(summary["coverage"] * replications)
            lo, hi = stats.binom.ppf(spec["coverage_binomial_band"], replications, 0.95)
            summary["coverage_within_preregistered_band"] = bool(lo <= coverage_count <= hi)
            summary["replication_ledger_sha256"] = digest.hexdigest()
            summaries.append(summary)
            print(
                f"case {index}: {case}; rate={summary['rejection_rate']:.4f}; coverage={summary['coverage']:.4f}",
                flush=True,
            )
    import ctypes
    from ctypes import wintypes

    class MemoryCounters(ctypes.Structure):
        _fields_ = [
            ("cb", wintypes.DWORD),
            ("PageFaultCount", wintypes.DWORD),
            ("PeakWorkingSetSize", ctypes.c_size_t),
            ("WorkingSetSize", ctypes.c_size_t),
            ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
            ("QuotaPagedPoolUsage", ctypes.c_size_t),
            ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
            ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
            ("PagefileUsage", ctypes.c_size_t),
            ("PeakPagefileUsage", ctypes.c_size_t),
        ]

    memory = MemoryCounters()
    memory.cb = ctypes.sizeof(memory)
    ctypes.windll.kernel32.GetCurrentProcess.restype = wintypes.HANDLE
    ctypes.windll.psapi.GetProcessMemoryInfo.argtypes = [
        wintypes.HANDLE,
        ctypes.POINTER(MemoryCounters),
        wintypes.DWORD,
    ]
    ok = ctypes.windll.psapi.GetProcessMemoryInfo(
        ctypes.windll.kernel32.GetCurrentProcess(), ctypes.byref(memory), memory.cb
    )
    manifest["peak_working_set_bytes"] = int(memory.PeakWorkingSetSize) if ok else None
    manifest["dataset_sha256"] = hashlib.sha256(
        (directory / "hypotheses.jsonl").read_bytes()
    ).hexdigest()
    manifest.update(
        summaries=summaries,
        wall_seconds=time.perf_counter() - start,
        cpu_seconds=time.process_time() - cpu,
        status="completed",
    )
    if git_state(ROOT)["source_sha256"] != provenance["source_sha256"]:
        raise RuntimeError("source changed during pilot")
    with (directory / "manifest.json").open("x", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2, allow_nan=False)
    with (ROOT / "experiments/ledger.jsonl").open("a", encoding="utf-8") as f:
        f.write(canonical_json({"event": "calibration_completed", "run_id": directory.name}) + "\n")
    failed = [
        s
        for s in summaries
        if s["size_within_preregistered_band"] is False
        or not s["coverage_within_preregistered_band"]
    ]
    large = [s for s in summaries if s["case"]["T"] == 2520 and s["case"]["ic"] == 0.1]
    passed = (
        not failed
        and large
        and all(s["rejection_interval"][0] >= spec["minimum_large_sample_power"] for s in large)
    )
    print(f"RUN_ID: {directory.name}")
    print("CALIBRATION ACCEPTED" if passed else "CALIBRATION GATE FAILED; retain all results")
    return 0 if passed else 1


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as error:
        import traceback

        if ACTIVE_RUN is not None:
            record = {
                "event": "calibration_failed",
                "run_id": ACTIVE_RUN.name,
                "error": repr(error),
                "traceback": traceback.format_exc(),
            }
            with (ACTIVE_RUN / "failure.json").open("x", encoding="utf-8") as f:
                json.dump(record, f, indent=2)
            with (ROOT / "experiments/ledger.jsonl").open("a", encoding="utf-8") as f:
                f.write(canonical_json(record) + "\n")
        raise
