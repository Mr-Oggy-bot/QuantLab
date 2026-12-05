"""Shared preregistered scalar mean benchmark with immutable hypothesis receipts."""

import hashlib
import json
import math
import sys
import time
from pathlib import Path

from scipy import stats

from quantlab.evaluation.calibration import estimate_slope, summarize
from quantlab.evaluation.oracle import export_observations
from quantlab.reproducibility.config import ExperimentConfig, canonical_json
from quantlab.reproducibility.manifest import environment_snapshot, git_state, utc_now
from quantlab.research.features import feature_target
from quantlab.simulation import generate


def run_mean_pilot(spec_path: Path, root: Path):
    spec = json.loads(spec_path.read_text())
    reps = math.ceil(
        stats.norm.ppf((1 + spec["mc_confidence"]) / 2) ** 2 / (4 * spec["mc_worst_halfwidth"] ** 2)
    )
    run_id = utc_now().strftime("%Y%m%dT%H%M%S%fZ") + "_" + spec["preregistration_id"]
    d = root / "experiments" / run_id
    d.mkdir(parents=True, exist_ok=False)
    provenance = git_state(root)
    start, cpu = time.perf_counter(), time.process_time()
    summaries = []
    try:
        with (d / "hypotheses.jsonl").open("x", encoding="utf-8") as ledger:
            for case, definition in enumerate(spec["cases"]):
                cfg = ExperimentConfig(
                    name=f"case_{case}",
                    description=spec["preregistration_id"],
                    seed=0,
                    market=definition["market"],
                )
                true_slope = definition["true_slope"]
                estimates = []
                cs, cc = time.perf_counter(), time.process_time()
                for rep in range(reps):
                    if (
                        max(time.perf_counter() - cs, time.process_time() - cc)
                        > spec["per_configuration_limit_seconds"]
                    ):
                        raise TimeoutError("preregistered mean-pilot budget exceeded")
                    seed = spec["seed_root"] + case * reps + rep
                    market = generate(cfg.market, seed)
                    x, y = feature_target(export_observations(market), 0)
                    estimate = estimate_slope(x[:, 0], y[:, 0])
                    estimates.append(estimate)
                    ledger.write(
                        canonical_json(
                            dict(
                                hypothesis_id=f"case{case}_rep{rep}",
                                case=case,
                                seed=seed,
                                config_sha256=cfg.sha256(),
                                true_slope=true_slope,
                                slope=estimate.slope,
                                standard_error=estimate.standard_error,
                                p_value=estimate.p_value,
                                lower=estimate.lower,
                                upper=estimate.upper,
                                rejected=estimate.p_value < spec["alpha"],
                                data_hashes=market.content_hashes(),
                            )
                        )
                        + "\n"
                    )
                summary = summarize(estimates, true_slope, spec["alpha"])
                lo, hi = stats.binom.ppf(spec["binomial_quantiles"], reps, spec["alpha"])
                clo, chi = stats.binom.ppf(spec["binomial_quantiles"], reps, 0.95)
                summary.update(
                    case=case,
                    definition=definition,
                    config=cfg.model_dump(mode="json"),
                    size_gate=bool(lo <= summary["rejections"] <= hi) if true_slope == 0 else None,
                    coverage_gate=bool(clo <= round(summary["coverage"] * reps) <= chi),
                    power_gate=bool(
                        summary["rejection_interval"][0] >= definition["minimum_power_lower"]
                    )
                    if "minimum_power_lower" in definition
                    else None,
                    wall_seconds=time.perf_counter() - cs,
                    cpu_seconds=time.process_time() - cc,
                )
                summaries.append(summary)
                print(
                    (
                        f"case {case}: rate={summary['rejection_rate']:.4f}; "
                        f"coverage={summary['coverage']:.4f}"
                    ),
                    flush=True,
                )
        if git_state(root)["source_sha256"] != provenance["source_sha256"]:
            raise RuntimeError("source changed during mean pilot")
        passed = all(
            s["size_gate"] is not False and s["coverage_gate"] and s["power_gate"] is not False
            for s in summaries
        )
        peak = None
        if sys.platform == "linux":
            import resource

            peak = int(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss) * 1024
        manifest = dict(
            schema_version="calibration-1",
            run_id=run_id,
            status="completed",
            acceptance_criteria_met=passed,
            classification="exploratory",
            configuration=spec,
            config_sha256=hashlib.sha256(canonical_json(spec).encode()).hexdigest(),
            git=provenance,
            environment=environment_snapshot(),
            rng="per-generator PCG64 roles in generator source",
            dataset_sha256=hashlib.sha256((d / "hypotheses.jsonl").read_bytes()).hexdigest(),
            wall_seconds=time.perf_counter() - start,
            cpu_seconds=time.process_time() - cpu,
            peak_working_set_bytes=peak,
            summaries=summaries,
        )
        with (d / "manifest.json").open("x", encoding="utf-8") as f:
            json.dump(manifest, f, indent=2, allow_nan=False)
        with (root / "experiments/ledger.jsonl").open("a", encoding="utf-8") as f:
            f.write(
                canonical_json(
                    dict(
                        event="mean_calibration_completed",
                        run_id=run_id,
                        acceptance_criteria_met=passed,
                    )
                )
                + "\n"
            )
        print("RUN_ID:", run_id)
        print("MEAN PILOT ACCEPTED" if passed else "MEAN PILOT FAILED; RETAIN ALL RESULTS")
        return passed, run_id
    except Exception as error:
        with (d / "failure.json").open("x", encoding="utf-8") as f:
            json.dump(dict(run_id=run_id, error=repr(error)), f)
        with (root / "experiments/ledger.jsonl").open("a", encoding="utf-8") as f:
            f.write(
                canonical_json(
                    dict(event="mean_calibration_failed", run_id=run_id, error=repr(error))
                )
                + "\n"
            )
        raise
