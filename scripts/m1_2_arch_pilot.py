"""Mandatory independent Linux arch estimation pilot. All fit attempts are retained."""

import os

for key in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[key] = "1"
import hashlib, json, math, resource, sys, time, warnings
from pathlib import Path
import arch
from arch import arch_model
import numpy as np
from scipy import stats
from quantlab.evaluation.calibration import wilson_interval
from quantlab.evaluation.oracle import export_observations
from quantlab.reproducibility.config import GarchMarketConfig, canonical_json
from quantlab.reproducibility.manifest import environment_snapshot, git_state, utc_now
from quantlab.simulation import generate

ROOT = Path(__file__).resolve().parents[1]


def main():
    if sys.platform != "linux":
        raise RuntimeError("independent oracle pilot requires approved Linux environment")
    spec = json.loads((ROOT / "configs/m1_2_arch_pilot.json").read_text())
    reps = math.ceil(
        stats.norm.ppf((1 + spec["mc_confidence"]) / 2) ** 2 / (4 * spec["mc_worst_halfwidth"] ** 2)
    )
    run_id = utc_now().strftime("%Y%m%dT%H%M%S%fZ") + "_m1_2_arch_parameter_pilot"
    directory = ROOT / "experiments" / run_id
    directory.mkdir(exist_ok=False)
    provenance = git_state(ROOT)
    start, cpu = time.perf_counter(), time.process_time()
    summaries = []
    try:
        with (directory / "hypotheses.jsonl").open("x", encoding="utf-8") as ledger:
            for case, innovation in enumerate(spec["innovations"]):
                cfg = GarchMarketConfig(
                    n_periods=spec["T"],
                    n_assets=1,
                    n_signals=spec["K"],
                    omega=spec["omega"],
                    alpha=spec["alpha"],
                    beta=spec["beta"],
                    innovation=innovation,
                    student_t_df=spec["student_t_df"] if innovation == "student_t" else None,
                )
                truth = np.array([cfg.omega, cfg.alpha, cfg.beta])
                records = []
                cs, cc = time.perf_counter(), time.process_time()
                for rep in range(reps):
                    if (
                        max(time.perf_counter() - cs, time.process_time() - cc)
                        > spec["per_configuration_wall_cpu_limit"]
                    ):
                        raise TimeoutError("arch configuration pilot budget exceeded")
                    seed = spec["seed_root"] + case * reps + rep
                    market = generate(cfg, seed)
                    observed = export_observations(market)
                    record = dict(
                        hypothesis_id=f"{innovation}_fit_{rep}",
                        seed=seed,
                        case=case,
                        data_hashes=market.content_hashes(),
                    )
                    try:
                        with warnings.catch_warnings(record=True) as caught:
                            warnings.simplefilter("always")
                            model = arch_model(
                                100 * observed.returns[:, 0],
                                mean="Zero",
                                vol="GARCH",
                                p=1,
                                o=0,
                                q=1,
                                dist="normal" if innovation == "gaussian" else "t",
                                rescale=False,
                            )
                            fit = model.fit(
                                disp="off",
                                cov_type="robust",
                                options={"maxiter": spec["fit_maxiter"]},
                            )
                        names = ["omega", "alpha[1]", "beta[1]"]
                        scale = np.array([10000.0, 1.0, 1.0])
                        estimates = np.array([fit.params[name] for name in names]) / scale
                        errors = np.array([fit.std_err[name] for name in names]) / scale
                        valid = (
                            fit.convergence_flag == 0
                            and np.isfinite(estimates).all()
                            and np.isfinite(errors).all()
                            and np.all(errors > 0)
                        )
                        record.update(
                            converged=bool(valid),
                            convergence_flag=int(fit.convergence_flag),
                            estimates=[float(x) if np.isfinite(x) else None for x in estimates],
                            standard_errors=[float(x) if np.isfinite(x) else None for x in errors],
                            warnings=[str(w.message) for w in caught],
                        )
                    except Exception as error:
                        record.update(converged=False, error=repr(error))
                    records.append(record)
                    ledger.write(canonical_json(record) + "\n")
                good = [x for x in records if x["converged"]]
                estimates = np.array([x["estimates"] for x in good])
                errors = np.array([x["standard_errors"] for x in good])
                if not len(good):
                    raise RuntimeError("no valid arch fits; failure records retained")
                critical = stats.norm.ppf((1 + spec["interval_confidence"]) / 2)
                covered = np.sum(np.abs(estimates - truth) <= critical * errors, axis=0)
                bias = np.mean(estimates, axis=0) - truth
                meanse = np.mean(errors, axis=0)
                summary = dict(
                    innovation=innovation,
                    config=cfg.model_dump(mode="json"),
                    attempted=reps,
                    converged=len(good),
                    convergence_fraction=len(good) / reps,
                    parameters=["omega", "alpha", "beta"],
                    true_parameters=truth.tolist(),
                    bias_successful_fits=bias.tolist(),
                    rmse_successful_fits=np.sqrt(
                        np.mean((estimates - truth) ** 2, axis=0)
                    ).tolist(),
                    mean_reported_standard_error=meanse.tolist(),
                    coverage_count=covered.tolist(),
                    coverage_all_attempts=(covered / reps).tolist(),
                    coverage_successful_fits=(covered / len(good)).tolist(),
                    coverage_intervals_all_attempts=[
                        wilson_interval(int(x), reps) for x in covered
                    ],
                    convergence_gate=len(good) / reps >= spec["minimum_convergence_fraction"],
                    bias_gate=bool(
                        np.all(
                            np.abs(bias)
                            <= spec["maximum_absolute_mean_bias_in_mean_standard_errors"] * meanse
                        )
                    ),
                    wall_seconds=time.perf_counter() - cs,
                    cpu_seconds=time.process_time() - cc,
                )
                summaries.append(summary)
                print(innovation + ": " + json.dumps(summary), flush=True)
        if git_state(ROOT)["source_sha256"] != provenance["source_sha256"]:
            raise RuntimeError("source changed during oracle pilot")
        manifest = dict(
            schema_version="calibration-1",
            run_id=run_id,
            classification="exploratory",
            status="completed",
            generator="garch_market@1.0.0",
            arch_version=arch.__version__,
            configuration=spec,
            config_sha256=hashlib.sha256(canonical_json(spec).encode()).hexdigest(),
            dataset_sha256=hashlib.sha256(
                (directory / "hypotheses.jsonl").read_bytes()
            ).hexdigest(),
            rng="PCG64; SeedSequence.spawn(4)",
            git=provenance,
            environment=environment_snapshot(),
            wall_seconds=time.perf_counter() - start,
            cpu_seconds=time.process_time() - cpu,
            peak_working_set_bytes=int(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss) * 1024,
            summaries=summaries,
        )
        with (directory / "manifest.json").open("x", encoding="utf-8") as f:
            json.dump(manifest, f, indent=2, allow_nan=False)
        with (ROOT / "experiments/ledger.jsonl").open("a", encoding="utf-8") as f:
            f.write(canonical_json(dict(event="arch_oracle_pilot_completed", run_id=run_id)) + "\n")
        passed = all(s["convergence_gate"] and s["bias_gate"] for s in summaries)
        print("RUN_ID:", run_id)
        print(
            "ARCH PARAMETER PILOT ACCEPTED"
            if passed
            else "ARCH PARAMETER PILOT FAILED; retain all results"
        )
        return 0 if passed else 1
    except Exception as error:
        with (directory / "failure.json").open("x", encoding="utf-8") as f:
            json.dump(dict(run_id=run_id, error=repr(error)), f)
        with (ROOT / "experiments/ledger.jsonl").open("a", encoding="utf-8") as f:
            f.write(
                canonical_json(
                    dict(event="arch_oracle_pilot_failed", run_id=run_id, error=repr(error))
                )
                + "\n"
            )
        raise


if __name__ == "__main__":
    sys.exit(main())
