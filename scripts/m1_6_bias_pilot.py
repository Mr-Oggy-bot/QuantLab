"""Preregistered detection of finite-sample naive-OLS bias and miscalibration."""

import os

for name in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[name] = "1"
import hashlib, json, math, resource, time, sys
from pathlib import Path
import numpy as np
from scipy import stats
from quantlab.evaluation.calibration import estimate_slope, summarize
from quantlab.evaluation.oracle import export_observations
from quantlab.reproducibility.config import CorrelatedPredictiveConfig, canonical_json
from quantlab.reproducibility.manifest import environment_snapshot, git_state, utc_now
from quantlab.simulation import generate

root = Path(__file__).resolve().parents[1]
spec = json.loads((root / "configs/m1_6_bias_pilot.json").read_text())
reps = math.ceil(stats.norm.ppf(0.975) ** 2 / (4 * 0.05**2))
run_id = utc_now().strftime("%Y%m%dT%H%M%S%fZ") + "_m1_6_bias_v1"
d = root / "experiments" / run_id
d.mkdir(exist_ok=False)
provenance = git_state(root)
start, cpu = time.perf_counter(), time.process_time()
summaries = []
try:
    with (d / "hypotheses.jsonl").open("x", encoding="utf-8") as ledger:
        for case, definition in enumerate(spec["cases"]):
            cfg = CorrelatedPredictiveConfig.model_validate(definition["market"])
            estimates = []
            phihat = []
            residual = []
            lam = (
                cfg.innovation_correlation
                * cfg.return_volatility
                / np.sqrt(1 - cfg.predictor_persistence**2)
            )
            cs, cc = time.perf_counter(), time.process_time()
            for rep in range(reps):
                if (
                    max(time.perf_counter() - cs, time.process_time() - cc)
                    > spec["per_configuration_limit_seconds"]
                ):
                    raise TimeoutError("bias pilot budget exceeded")
                seed = spec["seed_root"] + case * reps + rep
                market = generate(cfg, seed)
                data = export_observations(market)
                x, y = data.predictive_pairs(0)
                _, xn = data.signal_successors(0)
                e = estimate_slope(x[:, 0], y[:, 0])
                p = stats.linregress(x[:, 0], xn[:, 0]).slope
                error = e.slope - cfg.signal_coefficient - lam * (p - cfg.predictor_persistence)
                estimates.append(e)
                phihat.append(p)
                residual.append(error)
                ledger.write(
                    canonical_json(
                        dict(
                            hypothesis_id=f"case{case}_rep{rep}",
                            case=case,
                            seed=seed,
                            slope=e.slope,
                            standard_error=e.standard_error,
                            p_value=e.p_value,
                            lower=e.lower,
                            upper=e.upper,
                            ar_slope=float(p),
                            bias_link_residual=float(error),
                            data_hashes=market.content_hashes(),
                        )
                    )
                    + "\n"
                )
            s = summarize(estimates, cfg.signal_coefficient)
            lo, hi = stats.binom.ppf(spec["binomial_quantiles"], reps, 0.05)
            clo, chi = stats.binom.ppf(spec["binomial_quantiles"], reps, 0.95)
            residual_se = float(np.std(residual, ddof=1) / np.sqrt(reps))
            objective = definition["objective"]
            s.update(
                case=case,
                definition=definition,
                ar_bias=float(np.mean(phihat) - cfg.predictor_persistence),
                bias_link_residual_mean=float(np.mean(residual)),
                bias_link_mc_se=residual_se,
                bias_link_gate=bool(abs(np.mean(residual)) <= 7 * residual_se),
                nominal_size_within_band=bool(lo <= s["rejections"] <= hi)
                if cfg.signal_coefficient == 0
                else None,
                coverage_within_band=bool(clo <= round(s["coverage"] * reps) <= chi),
                wall_seconds=time.perf_counter() - cs,
                cpu_seconds=time.process_time() - cc,
            )
            if objective == "control":
                s["objective_met"] = s["nominal_size_within_band"] and s["coverage_within_band"]
            elif objective == "stress":
                s["objective_met"] = (
                    s["rejection_interval"][0] > spec["stress_minimum_rate_lower"] and s["bias"] > 0
                )
            elif objective == "power":
                s["objective_met"] = s["rejection_interval"][0] >= spec["minimum_power_lower"]
            else:
                s["objective_met"] = True
            summaries.append(s)
            print(json.dumps(s), flush=True)
    if git_state(root)["source_sha256"] != provenance["source_sha256"]:
        raise RuntimeError("source changed")
    passed = all(s["objective_met"] and s["bias_link_gate"] for s in summaries)
    m = dict(
        schema_version="calibration-1",
        run_id=run_id,
        status="completed",
        classification="exploratory",
        acceptance_criteria_met=passed,
        configuration=spec,
        config_sha256=hashlib.sha256(canonical_json(spec).encode()).hexdigest(),
        dataset_sha256=hashlib.sha256((d / "hypotheses.jsonl").read_bytes()).hexdigest(),
        git=provenance,
        environment=environment_snapshot(),
        rng="PCG64; SeedSequence.spawn(4)",
        summaries=summaries,
        wall_seconds=time.perf_counter() - start,
        cpu_seconds=time.process_time() - cpu,
        peak_working_set_bytes=int(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss) * 1024,
    )
    with (d / "manifest.json").open("x", encoding="utf-8") as f:
        json.dump(m, f, indent=2, allow_nan=False)
    with (root / "experiments/ledger.jsonl").open("a", encoding="utf-8") as f:
        f.write(
            canonical_json(
                dict(event="bias_pilot_completed", run_id=run_id, acceptance_criteria_met=passed)
            )
            + "\n"
        )
    print("RUN_ID:", run_id)
    print(
        "BIAS BENCHMARK ACCEPTED; NAIVE STRESS CALIBRATION FAILURE RETAINED"
        if passed
        else "BIAS BENCHMARK FAILED; RETAIN RESULTS"
    )
    sys.exit(0 if passed else 1)
except Exception as error:
    with (d / "failure.json").open("x", encoding="utf-8") as f:
        json.dump(dict(run_id=run_id, error=repr(error)), f)
    with (root / "experiments/ledger.jsonl").open("a", encoding="utf-8") as f:
        f.write(canonical_json(dict(event="bias_pilot_failed", run_id=run_id, error=repr(error)))+"\n")
    raise
