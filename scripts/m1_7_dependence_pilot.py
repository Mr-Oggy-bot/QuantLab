"""Separate finite-source MBB/stationary expectations; paths are MC units."""

import os

for key in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[key] = "1"
import hashlib, json, math, resource, sys, time
from pathlib import Path
import numpy as np
from scipy import stats
from quantlab.evaluation.resampling_oracles import (
    stationary_expected_covariance,
    moving_expected_lag_product,
)
from quantlab.reproducibility.config import canonical_json
from quantlab.reproducibility.manifest import environment_snapshot, git_state, utc_now
from quantlab.simulation.base import array_sha256
from quantlab.simulation.resampling import (
    moving_block_indices,
    stationary_indices,
    resample_joint_returns,
)

root = Path(__file__).resolve().parents[1]
spec = json.loads((root / "configs/m1_7_dependence.json").read_text())
R = math.ceil(
    stats.norm.ppf((1 + spec["mc_confidence"]) / 2) ** 2 / (4 * spec["mc_worst_halfwidth"] ** 2)
)
assert R == spec["replications"]
i = np.arange(spec["n_source"])
x = np.sin(2 * np.pi * i / len(i)) + 0.2 * np.cos(2 * np.pi * i / 17)
source = np.column_stack([x, 0.6 * x + 0.4 * np.sin(2 * np.pi * i / 31)])
source -= source.mean(axis=0)
scale = float(np.max(np.mean(source * source, axis=0)))
L = spec["block_length"]
T = spec["n_output"]
p = 1 / L
run_id = utc_now().strftime("%Y%m%dT%H%M%S%fZ") + "_m1_7_exact_dependence_v1"
d = root / "experiments" / run_id
d.mkdir(exist_ok=False)
provenance = git_state(root)
start, cpu = time.perf_counter(), time.process_time()
summaries = []
try:
    with (d / "hypotheses.jsonl").open("x", encoding="utf-8") as ledger:
        for case, method in enumerate(["moving_block", "stationary"]):
            expected = np.array(
                [
                    moving_expected_lag_product(source, T, L, h)
                    if method == "moving_block"
                    else stationary_expected_covariance(source, h, L)
                    for h in spec["lags"]
                ]
            )
            values = []
            restart_rates = []
            tails = []
            uniforms = []
            cs, cc = time.perf_counter(), time.process_time()
            for rep in range(R):
                if (
                    max(time.perf_counter() - cs, time.process_time() - cc)
                    > spec["per_configuration_limit_seconds"]
                ):
                    raise TimeoutError("dependence pilot budget exceeded")
                seed = spec["seed_root"] + case * R + rep
                rng = np.random.default_rng(seed)
                if method == "moving_block":
                    idx = moving_block_indices(len(source), T, L, rng)
                    flags = None
                else:
                    idx, flags = stationary_indices(len(source), T, L, rng)
                sample = resample_joint_returns(source, idx)
                products = np.array(
                    [
                        sample.T @ sample / T if h == 0 else sample[:-h].T @ sample[h:] / (T - h)
                        for h in spec["lags"]
                    ]
                )
                values.append(products)
                record = dict(
                    hypothesis_id=f"{method}_path{rep}",
                    method=method,
                    seed=seed,
                    lag_products=products.tolist(),
                    indices_sha256=array_sha256(idx),
                )
                if flags is not None:
                    rate = float(flags[1:].mean())
                    restart_rates.append(rate)
                    survival = []
                    for k in spec["geometric_survival_k"]:
                        event = flags[1 : T - k + 1].copy()
                        for offset in range(1, k):
                            event &= ~flags[1 + offset : T - k + 1 + offset]
                        survival.append(float(event.mean() / p))
                    counts = np.bincount(idx[flags], minlength=len(source))
                    freq = counts / flags.sum()
                    tails.append(survival)
                    uniforms.append(freq)
                    record.update(
                        restart_rate=rate,
                        survival=survival,
                        restart_index_counts=counts.tolist(),
                        restart_count=int(flags.sum()),
                    )
                ledger.write(canonical_json(record) + "\n")
            values = np.array(values)
            mean = values.mean(axis=0)
            se = values.std(axis=0, ddof=1) / np.sqrt(R)
            covariance_gate = bool(np.all(np.abs(mean - expected) <= spec["mc_se_multiplier"] * se))
            precision_gate = bool(np.all(se <= spec["max_covariance_mc_se_fraction"] * scale))
            s = dict(
                method=method,
                replications=R,
                expected=expected.tolist(),
                observed=mean.tolist(),
                mc_se=se.tolist(),
                covariance_gate=covariance_gate,
                precision_gate=precision_gate,
                max_error_in_source_variance=float(np.max(np.abs(mean - expected)) / scale),
                max_mc_se_in_source_variance=float(np.max(se) / scale),
                wall_seconds=time.perf_counter() - cs,
                cpu_seconds=time.process_time() - cc,
            )
            if method == "stationary":
                rr = np.array(restart_rates)
                ts = np.array(tails)
                uf = np.array(uniforms)
                rate_se = float(rr.std(ddof=1) / np.sqrt(R))
                tail_se = ts.std(axis=0, ddof=1) / np.sqrt(R)
                uniform_se = uf.std(axis=0, ddof=1) / np.sqrt(R)
                target = np.array([(1 - p) ** (k - 1) for k in spec["geometric_survival_k"]])
                s.update(
                    restart_rate_mean=float(rr.mean()),
                    restart_rate_mc_se=rate_se,
                    restart_gate=bool(abs(rr.mean() - p) <= 7 * rate_se),
                    geometric_survival_mean=ts.mean(axis=0).tolist(),
                    geometric_survival_expected=target.tolist(),
                    geometric_survival_mc_se=tail_se.tolist(),
                    geometric_gate=bool(np.all(np.abs(ts.mean(axis=0) - target) <= 7 * tail_se)),
                    uniform_restart_gate=bool(
                        np.all(np.abs(uf.mean(axis=0) - 1 / len(source)) <= 7 * uniform_se)
                    ),
                )
            summaries.append(s)
            print(json.dumps(s), flush=True)
    if git_state(root)["source_sha256"] != provenance["source_sha256"]:
        raise RuntimeError("source changed during dependence pilot")
    passed = all(
        s["covariance_gate"]
        and s["precision_gate"]
        and s.get("restart_gate", True)
        and s.get("geometric_gate", True)
        and s.get("uniform_restart_gate", True)
        for s in summaries
    )
    m = dict(
        schema_version="calibration-1",
        run_id=run_id,
        status="completed",
        acceptance_criteria_met=passed,
        classification="exploratory",
        configuration=spec,
        config_sha256=hashlib.sha256(canonical_json(spec).encode()).hexdigest(),
        source_dataset_sha256=array_sha256(source),
        dataset_sha256=hashlib.sha256((d / "hypotheses.jsonl").read_bytes()).hexdigest(),
        git=provenance,
        environment=environment_snapshot(),
        rng="PCG64; independent path seeds",
        wall_seconds=time.perf_counter() - start,
        cpu_seconds=time.process_time() - cpu,
        peak_working_set_bytes=int(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss) * 1024,
        summaries=summaries,
    )
    with (d / "manifest.json").open("x", encoding="utf-8") as f:
        json.dump(m, f, indent=2, allow_nan=False)
    with (root / "experiments/ledger.jsonl").open("a", encoding="utf-8") as f:
        f.write(
            canonical_json(
                dict(
                    event="dependence_pilot_completed",
                    run_id=run_id,
                    acceptance_criteria_met=passed,
                )
            )
            + "\n"
        )
    print("RUN_ID:", run_id)
    print("DEPENDENCE PILOT ACCEPTED" if passed else "DEPENDENCE PILOT FAILED; RETAIN RESULTS")
    sys.exit(0 if passed else 1)
except Exception as error:
    with (d / "failure.json").open("x", encoding="utf-8") as f:
        json.dump(dict(run_id=run_id, error=repr(error)), f)
    with (root / "experiments/ledger.jsonl").open("a", encoding="utf-8") as f:
        f.write(
            canonical_json(dict(event="dependence_pilot_failed", run_id=run_id, error=repr(error)))
            + "\n"
        )
    raise
