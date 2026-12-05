"""Direct squared-return ACF audit with finite-moment independent-path uncertainty."""

import os

for name in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[name] = "1"
import hashlib, json, math, resource, sys, time
from pathlib import Path
import numpy as np
from scipy import stats
from quantlab.reproducibility.config import ExperimentConfig, canonical_json
from quantlab.reproducibility.manifest import environment_snapshot, git_state, utc_now
from quantlab.evaluation.oracle import export_observations
from quantlab.simulation import generate

root = Path(__file__).resolve().parents[1]
spec = json.loads((root / "configs/m1_final_acf.json").read_text())
R = math.ceil(stats.norm.ppf(0.975) ** 2 / (4 * 0.05**2))
run_id = utc_now().strftime("%Y%m%dT%H%M%S%fZ") + "_m1_final_volatility_acf_v1"
d = root / "experiments" / run_id
d.mkdir(exist_ok=False)
provenance = git_state(root)
start, cpu = time.perf_counter(), time.process_time()
summaries = []
try:
    with (d / "hypotheses.jsonl").open("x", encoding="utf-8") as ledger:
        for case, raw in enumerate(spec["cases"]):
            cfg = ExperimentConfig(
                name=f"acf_case_{case}", description=spec["preregistration_id"], seed=0, market=raw
            ).market
            kappa = (
                3.0
                if cfg.innovation == "gaussian"
                else 3 * (cfg.student_t_df - 2) / (cfg.student_t_df - 4)
            )
            if cfg.generator == "garch_market":
                a, b = cfg.alpha, cfg.beta
                s = a + b
                m2 = cfg.omega / (1 - s)
                q = kappa * a * a + 2 * a * b + b * b
                eh2 = m2 * m2 * (1 - s * s) / (1 - q)
                gamma0 = kappa * eh2 - m2 * m2
                gamma1 = (a * kappa + b) * eh2 - s * m2 * m2
                expected = np.array([gamma1 / gamma0 * s ** (h - 1) for h in spec["lags"]])
                moments = (
                    [1.0, 1.0, 3.0, 15.0, 105.0]
                    if cfg.innovation == "gaussian"
                    else [1.0, 1.0, 3.75, 31.25, 546.875]
                )
                assert sum(math.comb(4, j) * a**j * b ** (4 - j) * moments[j] for j in range(5)) < 1
            else:
                v = cfg.volatility_of_volatility**2 / (1 - cfg.persistence**2)
                m2 = math.exp(cfg.mean_log_variance + v / 2)
                gamma0 = m2 * m2 * (kappa * math.exp(v) - 1)
                expected = np.array(
                    [
                        math.expm1(v * cfg.persistence**h) / (kappa * math.exp(v) - 1)
                        for h in spec["lags"]
                    ]
                )
            values = []
            cs, cc = time.perf_counter(), time.process_time()
            for rep in range(R):
                if (
                    max(time.perf_counter() - cs, time.process_time() - cc)
                    > spec["per_configuration_limit_seconds"]
                ):
                    raise TimeoutError("ACF audit pilot budget exceeded")
                seed = spec["seed_root"] + case * R + rep
                market = generate(cfg, seed)
                data = export_observations(market)
                estimates = []
                for h in spec["lags"]:
                    indices = np.searchsorted(data.return_available, data.return_available + h)
                    valid = (data.return_available >= spec["burn"]) & (
                        indices < len(data.return_available)
                    )
                    now = data.returns[valid, 0] ** 2 - m2
                    future = data.returns[indices[valid], 0] ** 2 - m2
                    estimates.append(float(np.mean(now * future) / gamma0))
                values.append(estimates)
                ledger.write(
                    canonical_json(
                        dict(
                            hypothesis_id=f"case{case}_path{rep}",
                            case=case,
                            seed=seed,
                            acf=estimates,
                            data_hashes=market.content_hashes(),
                        )
                    )
                    + "\n"
                )
            values = np.array(values)
            mean = values.mean(axis=0)
            se = values.std(axis=0, ddof=1) / np.sqrt(R)
            s = dict(
                case=case,
                config=raw,
                replications=R,
                expected=expected.tolist(),
                observed=mean.tolist(),
                mc_se=se.tolist(),
                mean_gate=bool(np.all(np.abs(mean - expected) <= spec["mc_se_multiplier"] * se)),
                precision_gate=bool(np.all(se <= spec["max_acf_mc_se"])),
                wall_seconds=time.perf_counter() - cs,
                cpu_seconds=time.process_time() - cc,
            )
            summaries.append(s)
            print(json.dumps(s), flush=True)
    if git_state(root)["source_sha256"] != provenance["source_sha256"]:
        raise RuntimeError("source changed during ACF audit")
    passed = all(s["mean_gate"] and s["precision_gate"] for s in summaries)
    m = dict(
        schema_version="calibration-1",
        run_id=run_id,
        status="completed",
        acceptance_criteria_met=passed,
        classification="exploratory",
        configuration=spec,
        config_sha256=hashlib.sha256(canonical_json(spec).encode()).hexdigest(),
        dataset_sha256=hashlib.sha256((d / "hypotheses.jsonl").read_bytes()).hexdigest(),
        git=provenance,
        environment=environment_snapshot(),
        rng="per-generator PCG64 roles",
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
                dict(
                    event="volatility_acf_audit_completed",
                    run_id=run_id,
                    acceptance_criteria_met=passed,
                )
            )
            + "\n"
        )
    print("RUN_ID:", run_id)
    print(
        "VOLATILITY ACF AUDIT ACCEPTED" if passed else "VOLATILITY ACF AUDIT FAILED; RETAIN RESULTS"
    )
    sys.exit(0 if passed else 1)
except Exception as error:
    with (d / "failure.json").open("x", encoding="utf-8") as f:
        json.dump(dict(run_id=run_id, error=repr(error)), f)
    with (root / "experiments/ledger.jsonl").open("a", encoding="utf-8") as f:
        f.write(
            canonical_json(
                dict(event="volatility_acf_audit_failed", run_id=run_id, error=repr(error))
            )
            + "\n"
        )
    raise
