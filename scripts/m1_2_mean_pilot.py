"""Partial GARCH mean benchmark; does not satisfy the mandatory arch fit gate."""

import os

for name in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[name] = "1"
from pathlib import Path
import hashlib, json, math, time
import numpy as np
from scipy import stats
from quantlab.evaluation.calibration import estimate_slope, summarize
from quantlab.evaluation.oracle import export_observations
from quantlab.research.features import feature_target
from quantlab.reproducibility.config import GarchMarketConfig, canonical_json
from quantlab.reproducibility.manifest import environment_snapshot, git_state, utc_now
from quantlab.simulation import generate

root = Path(__file__).resolve().parents[1]
spec = json.loads((root / "configs/m1_2_mean_pilot.json").read_text())
count = math.ceil(
    stats.norm.ppf((1 + spec["mc_confidence"]) / 2) ** 2 / (4 * spec["mc_worst_halfwidth"] ** 2)
)
run_id = utc_now().strftime("%Y%m%dT%H%M%S%fZ") + "_m1_2_mean_partial"
directory = root / "experiments" / run_id
directory.mkdir(exist_ok=False)
provenance = git_state(root)
started = time.perf_counter()
cpu = time.process_time()
summaries = []
try:
    with (directory / "hypotheses.jsonl").open("x", encoding="utf-8") as ledger:
        case_index = 0
        for innovation in spec["innovations"]:
            for coefficient in spec["signal_coefficients"]:
                cfg = GarchMarketConfig(
                    n_periods=spec["T"],
                    n_assets=spec["N"],
                    n_signals=spec["K"],
                    omega=spec["omega"],
                    alpha=spec["alpha"],
                    beta=spec["beta"],
                    signal_persistence=spec["phi"],
                    signal_coefficient=coefficient,
                    innovation=innovation,
                    student_t_df=spec["student_t_df"] if innovation == "student_t" else None,
                )
                estimates = []
                start_case = time.perf_counter()
                cpu_case = time.process_time()
                for rep in range(count):
                    if (
                        max(time.perf_counter() - start_case, time.process_time() - cpu_case)
                        > spec["per_configuration_wall_cpu_limit"]
                    ):
                        raise TimeoutError("pilot configuration budget exceeded")
                    seed = spec["seed_root"] + case_index * count + rep
                    market = generate(cfg, seed)
                    x, y = feature_target(export_observations(market), 0)
                    est = estimate_slope(x[:, 0], y[:, 0])
                    estimates.append(est)
                    ledger.write(
                        canonical_json(
                            dict(
                                hypothesis_id=f"case{case_index}_rep{rep}",
                                case=case_index,
                                seed=seed,
                                true_coefficient=coefficient,
                                estimate=est.slope,
                                standard_error=est.standard_error,
                                p_value=est.p_value,
                                lower=est.lower,
                                upper=est.upper,
                                rejected=est.p_value < spec["alpha_test"],
                                data_hashes=market.content_hashes(),
                            )
                        )
                        + "\n"
                    )
                summary = summarize(estimates, coefficient, spec["alpha_test"])
                lo, hi = stats.binom.ppf(spec["binomial_quantiles"], count, spec["alpha_test"])
                clo, chi = stats.binom.ppf(spec["binomial_quantiles"], count, 0.95)
                summary.update(
                    config=cfg.model_dump(mode="json"),
                    case_index=case_index,
                    size_gate=bool(lo <= summary["rejections"] <= hi) if coefficient == 0 else None,
                    coverage_gate=bool(clo <= round(summary["coverage"] * count) <= chi),
                    power_gate=summary["rejection_interval"][0]
                    >= spec["minimum_planted_power_lower_bound"]
                    if coefficient
                    else None,
                    wall_seconds=time.perf_counter() - start_case,
                    cpu_seconds=time.process_time() - cpu_case,
                )
                summaries.append(summary)
                case_index += 1
                print(
                    f"{innovation} coefficient={coefficient}: rate={summary['rejection_rate']:.4f}; coverage={summary['coverage']:.4f}",
                    flush=True,
                )
    if git_state(root)["source_sha256"] != provenance["source_sha256"]:
        raise RuntimeError("source changed during pilot")
    manifest = dict(
        schema_version="calibration-1",
        run_id=run_id,
        generator="garch_market@1.0.0",
        classification="exploratory",
        status="completed_partial_mean_benchmark",
        config=spec,
        config_sha256=hashlib.sha256(canonical_json(spec).encode()).hexdigest(),
        git=provenance,
        environment=environment_snapshot(),
        rng="PCG64; SeedSequence.spawn(4)",
        dataset_sha256=hashlib.sha256((directory / "hypotheses.jsonl").read_bytes()).hexdigest(),
        wall_seconds=time.perf_counter() - started,
        cpu_seconds=time.process_time() - cpu,
        summaries=summaries,
        mandatory_arch_oracle="NOT EXECUTED: Windows Application Control blocks pandas offsets DLL",
    )
    with (directory / "manifest.json").open("x", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2, allow_nan=False)
    with (root / "experiments/ledger.jsonl").open("a", encoding="utf-8") as f:
        f.write(
            canonical_json(dict(event="partial_mean_calibration_completed", run_id=run_id)) + "\n"
        )
    print("RUN_ID:", run_id)
    accepted = all(
        s["size_gate"] is not False and s["coverage_gate"] and s["power_gate"] is not False
        for s in summaries
    )
    print(
        "PARTIAL MEAN CRITERIA MET; M1.2 GATE STILL OPEN"
        if accepted
        else "PARTIAL MEAN CRITERIA FAILED; RETAIN RESULTS"
    )
except Exception as error:
    with (directory / "failure.json").open("x", encoding="utf-8") as f:
        json.dump(dict(error=repr(error), run_id=run_id), f)
    with (root / "experiments/ledger.jsonl").open("a", encoding="utf-8") as f:
        f.write(
            canonical_json(dict(event="partial_mean_failed", run_id=run_id, error=repr(error)))
            + "\n"
        )
    raise
