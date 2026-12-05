"""Independent-path calibration of an explicitly specified abstract cost rule."""

import os

for name in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[name] = "1"
import hashlib, json, math, resource, sys, time
from pathlib import Path
import numpy as np
from scipy import stats
from quantlab.reproducibility.config import CostLiquidityConfig, canonical_json
from quantlab.reproducibility.manifest import environment_snapshot, git_state, utc_now
from quantlab.evaluation.oracle import export_observations
from quantlab.evaluation.economic_oracles import (
    conditions_from_market,
    expected_signal_rule_economics,
)
from quantlab.execution.costs import cost_for_orders
from quantlab.simulation import generate

root = Path(__file__).resolve().parents[1]
spec = json.loads((root / "configs/m1_8_cost_pilot.json").read_text())
R = math.ceil(stats.norm.ppf(0.975) ** 2 / (4 * 0.05**2))
assert R == spec["replications"]
run_id = utc_now().strftime("%Y%m%dT%H%M%S%fZ") + "_m1_8_cost_economics_v1"
d = root / "experiments" / run_id
d.mkdir(exist_ok=False)
provenance = git_state(root)
start, cpu = time.perf_counter(), time.process_time()
summaries = []
try:
    with (d / "hypotheses.jsonl").open("x", encoding="utf-8") as ledger:
        for case, raw in enumerate(spec["cases"]):
            cfg = CostLiquidityConfig.model_validate(raw)
            metrics = []
            cs, cc = time.perf_counter(), time.process_time()
            decisions = np.arange(1, cfg.n_periods - cfg.execution_delay - 1)
            fills = decisions + cfg.execution_delay
            before = expected_signal_rule_economics(cfg, fill_time=0)
            after = (
                expected_signal_rule_economics(cfg, fill_time=cfg.liquidity_change_at)
                if cfg.liquidity_change_at is not None
                else before
            )
            expected_cost = (
                np.where(
                    fills >= cfg.liquidity_change_at,
                    after["expected_cost_currency"],
                    before["expected_cost_currency"],
                ).mean()
                if cfg.liquidity_change_at is not None
                else before["expected_cost_currency"]
            )
            expected = np.array(
                [before["gross_currency"], expected_cost, before["gross_currency"] - expected_cost]
            )
            for rep in range(R):
                if (
                    max(time.perf_counter() - cs, time.process_time() - cc)
                    > spec["per_configuration_limit_seconds"]
                ):
                    raise TimeoutError("cost pilot budget exceeded")
                seed = spec["seed_root"] + case * R + rep
                market = generate(cfg, seed)
                data = export_observations(market)
                old, new = data.signal_successors(0)
                times = data.signal_available[1:]
                valid = times + cfg.execution_delay + 1 < data.return_available[-1] + 1
                order_times = times[valid]
                changes = new[valid] - old[valid]
                receipt = cost_for_orders(conditions_from_market(market), order_times, changes)
                index = np.searchsorted(data.return_available, receipt.first_return_available_at)
                assert np.array_equal(
                    data.return_available[index], receipt.first_return_available_at
                )
                gross = (new[valid] * data.returns[index])[:, 0]
                costs = receipt.total_currency[:, 0]
                values = np.array([gross.mean(), costs.mean(), (gross - costs).mean()])
                metrics.append(values)
                ledger.write(
                    canonical_json(
                        dict(
                            hypothesis_id=f"case{case}_path{rep}",
                            case=case,
                            seed=seed,
                            gross_mean=float(values[0]),
                            cost_mean=float(values[1]),
                            net_mean=float(values[2]),
                            nonnegative_costs=bool(np.all(costs >= 0)),
                            data_hashes=market.content_hashes(),
                        )
                    )
                    + "\n"
                )
            metrics = np.array(metrics)
            observed = metrics.mean(axis=0)
            se = metrics.std(axis=0, ddof=1) / np.sqrt(R)
            s = dict(
                case=case,
                config=raw,
                replications=R,
                expected_gross_cost_net=expected.tolist(),
                observed_gross_cost_net=observed.tolist(),
                mc_se=se.tolist(),
                mean_gate=bool(
                    np.all(np.abs(observed - expected) <= spec["mean_mc_se_multiplier"] * se)
                ),
                precision_gate=bool(np.all(se <= spec["max_mc_se_per_notional"])),
                wall_seconds=time.perf_counter() - cs,
                cpu_seconds=time.process_time() - cc,
            )
            summaries.append(s)
            print(json.dumps(s), flush=True)
    if git_state(root)["source_sha256"] != provenance["source_sha256"]:
        raise RuntimeError("source changed during cost pilot")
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
        rng="PCG64; SeedSequence.spawn(6)",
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
                dict(event="cost_pilot_completed", run_id=run_id, acceptance_criteria_met=passed)
            )
            + "\n"
        )
    print("RUN_ID:", run_id)
    print("COST PILOT ACCEPTED" if passed else "COST PILOT FAILED; RETAIN RESULTS")
    sys.exit(0 if passed else 1)
except Exception as error:
    with (d / "failure.json").open("x", encoding="utf-8") as f:
        json.dump(dict(run_id=run_id, error=repr(error)), f)
    with (root / "experiments/ledger.jsonl").open("a", encoding="utf-8") as f:
        f.write(
            canonical_json(dict(event="cost_pilot_failed", run_id=run_id, error=repr(error))) + "\n"
        )
    raise
