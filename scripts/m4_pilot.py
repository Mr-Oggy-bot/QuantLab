"""Execute the committed M4 synthetic pilot with append-only evidence."""

import json
import os
import subprocess
import time
import tomllib
from dataclasses import asdict
from itertools import combinations
from math import exp, sqrt
from pathlib import Path

import numpy as np

from quantlab.data.storage import canonical, publish_once, sha256
from quantlab.evaluation.calibration import estimate_slope, wilson_interval
from quantlab.evaluation.oracle import export_observations
from quantlab.reproducibility.config import (
    FactorMarketConfig,
    GarchMarketConfig,
    NullMarketConfig,
    PlantedSignalConfig,
    RegimeMarketConfig,
)
from quantlab.reproducibility.manifest import environment_snapshot, git_state, utc_now
from quantlab.research.alpha import incremental_predictability, signal_decay
from quantlab.research.features import feature_target
from quantlab.research.fixed_income import fit_nelson_siegel
from quantlab.research.portfolio import minimum_variance, shrink_covariance
from quantlab.research.volatility import diebold_mariano, forecast_variances, variance_diagnostics
from quantlab.simulation import generate

ROOT = Path(__file__).resolve().parents[1]
REGISTRATION = "campaigns/m4_baselines_v1/prereg.toml"


def _append(path, row):
    with path.open("ab", buffering=0) as handle:
        handle.write(canonical(row) + b"\n")
        os.fsync(handle.fileno())


def _alpha(definition, record):
    common = dict(
        n_periods=definition["periods"], n_assets=1, n_signals=2, volatility=definition["sigma"]
    )
    for scenario in ("null", "planted"):
        cfg = (
            NullMarketConfig(**common)
            if scenario == "null"
            else PlantedSignalConfig(**common, signal_ic=definition["planted_ic"])
        )
        for seed in range(
            definition["seed_root"], definition["seed_root"] + definition["replications"]
        ):
            market = generate(cfg, seed)
            obs = export_observations(market)
            score = incremental_predictability(
                obs, 0, asset=0, controls=(1,), fit_cutoff=definition["cutoff"]
            )
            predictor, labels = feature_target(obs, 0)
            eligible = obs.signal_available[: len(predictor)] >= definition["cutoff"]
            independent = estimate_slope(predictor[eligible, 0], labels[eligible, 0])
            truth = 0.0 if scenario == "null" else market.ground_truth["predictive_ic_pearson"][0]
            registry_rank = (
                0.0 if scenario == "null" else market.ground_truth["predictive_ic_spearman_planted"]
            )
            record(
                "alpha_recovery",
                scenario=scenario,
                seed=seed,
                hashes=market.content_hashes(),
                true_slope=definition["sigma"] * truth,
                true_pearson=truth,
                true_spearman=registry_rank,
                estimated_slope=float(score.coefficients[-1]),
                marginal=asdict(score.marginal_ic),
                partial=asdict(score.partial_ic),
                held_out_ols=asdict(independent),
                baseline_mse=score.baseline_mse,
                augmented_mse=score.augmented_mse,
                decay={
                    str(h): asdict(value)
                    for h, value in signal_decay(obs, 0, 0, definition["horizons"]).items()
                },
            )


def _volatility(definition, record):
    base = dict(n_periods=definition["periods"], n_assets=1, n_signals=1)
    a, b = definition["regime_stay"]
    low, high = definition["regime_variances"]
    regime = RegimeMarketConfig(
        **base,
        transition=((a, 1 - a), (1 - b, b)),
        initial_probabilities=(1.0, 0.0),
        regime_means=((0.0,), (0.0,)),
        regime_covariances=(((low,),), ((high,),)),
        signal_coefficients=((0.0,), (0.0,)),
    )
    garch_cfg = dict(
        base,
        omega=definition["garch_omega"],
        alpha=definition["garch_alpha"],
        beta=definition["garch_beta"],
    )
    cases = (
        ("regime", regime),
        ("garch_gaussian", GarchMarketConfig(**garch_cfg)),
        (
            "garch_student",
            GarchMarketConfig(
                **garch_cfg, innovation="student_t", student_t_df=definition["student_df"]
            ),
        ),
    )
    for scenario, cfg in cases:
        for i in range(definition["replications"]):
            seed = definition["seed_root"] + i
            market = generate(cfg, seed)
            requested = (
                ("garch",)
                if scenario != "regime"
                else ("historical", "ewma", "garch", "egarch", "gjr", "har", "ridge")
            )
            forecasts = forecast_variances(
                export_observations(market),
                asset=0,
                fit_cutoff=definition["cutoff"],
                windows=definition["windows"],
                decay=definition["ewma_decay"],
                ridge=definition["ridge_penalty"],
                floor=definition["variance_floor"],
                models=requested,
            )
            available = [row.forecast for row in forecasts.values() if row.forecast is not None]
            common = (
                np.logical_and.reduce([np.isfinite(values) for values in available])
                if len(available) == len(forecasts)
                else None
            )
            for method, row in forecasts.items():
                metrics, stratified, oracle, difference = None, {}, None, None
                if row.forecast is not None and common is not None and common.any():
                    actual, predicted = row.proxy[common], row.forecast[common]
                    metrics = variance_diagnostics(actual, predicted)
                    target_time = row.target_times[common]
                    if scenario == "regime":
                        state = market.oracle_state["regimes"][target_time]
                        for j in (0, 1):
                            subsequence = state == j
                            stratified[str(j)] = (
                                variance_diagnostics(actual[subsequence], predicted[subsequence])
                                if subsequence.any()
                                else None
                            )
                    else:
                        truth = market.oracle_state["conditional_variance"][target_time, 0]
                        oracle = variance_diagnostics(truth, predicted)
                        difference = [
                            float(x - y)
                            for x, y in zip(
                                row.parameters, (cfg.omega, cfg.alpha, cfg.beta), strict=True
                            )
                        ]
                record(
                    "volatility",
                    scenario=scenario,
                    seed=seed,
                    method=method,
                    hashes=market.content_hashes(),
                    metrics=metrics,
                    by_regime=stratified,
                    oracle_metrics=oracle,
                    parameter_error=difference,
                    parameters=row.parameters,
                    candidate_origins=len(row.origins),
                    positive_forecasts=int(np.isfinite(row.forecast).sum())
                    if row.forecast is not None
                    else 0,
                    floored=row.floored,
                    failure=row.failure,
                    fit_seconds=row.fit_seconds,
                    forecast_seconds=row.forecast_seconds,
                )


def _dm(definition, record):
    cfg = NullMarketConfig(n_periods=definition["periods"], n_assets=1, n_signals=1, volatility=1.0)
    bandwidths = (definition["bandwidth"], *definition["sensitivity_bandwidths"])
    for seed in range(
        definition["seed_root"], definition["seed_root"] + definition["replications"]
    ):
        obs = export_observations(generate(cfg, seed))
        innovations = obs.returns[:, 0]
        for phi in definition["dependence"]:
            differential = innovations.copy()
            for j in range(1, len(differential)):
                differential[j] = phi * differential[j - 1] + sqrt(1 - phi**2) * innovations[j]
            for bandwidth in bandwidths:
                null = diebold_mariano(differential, np.zeros_like(differential), bandwidth)
                alternative = diebold_mariano(
                    differential + definition["alternative_shift"],
                    np.zeros_like(differential),
                    bandwidth,
                )
                record(
                    "dm_calibration",
                    seed=seed,
                    phi=phi,
                    bandwidth=bandwidth,
                    true_lrv=(1 + phi) / (1 - phi),
                    estimated_lrv=null.long_run_variance,
                    null_pvalue=null.pvalue,
                    alternative_pvalue=alternative.pvalue,
                )


def _curve(definition, record):
    times = definition["tenors"]
    for scale, beta in zip(definition["decays"], definition["coefficients"], strict=True):
        rates = []
        for t in times:
            x = t / scale
            first = (1 - exp(-x)) / x
            rates.append(beta[0] + beta[1] * first + beta[2] * (first - exp(-x)))
        estimate = fit_nelson_siegel(times, rates)
        errors = dict(
            decay_error=abs(estimate.decay - scale),
            beta_error=float(np.max(np.abs(np.array(beta) - estimate.beta))),
            maximum_spot_error=float(np.max(np.abs(estimate.predict(times) - rates))),
        )
        passed = (
            errors["decay_error"] <= definition["decay_tolerance"]
            and errors["beta_error"] <= definition["coefficient_tolerance"]
            and errors["maximum_spot_error"] <= definition["spot_tolerance"]
        )
        record(
            "yield_curve",
            scenario="identified",
            true_decay=scale,
            **errors,
            conditioning=estimate.condition,
            passed=passed,
        )
    try:
        fit_nelson_siegel(times, np.full(len(times), 0.03))
    except ValueError as exc:
        record(
            "yield_curve", scenario="flat", passed="does not identify" in str(exc), outcome=str(exc)
        )
    else:
        record("yield_curve", scenario="flat", passed=False, outcome="flat case returned a decay")


def _reference_portfolio(matrix):
    # Small independent active-set oracle: enumerate every face and minimize on it.
    n = len(matrix)
    feasible = []
    for width in range(1, n + 1):
        for active in combinations(range(n), width):
            raw = np.linalg.solve(matrix[np.ix_(active, active)], np.ones(width))
            w = np.zeros(n)
            w[list(active)] = raw / raw.sum()
            if (w >= 0).all():
                feasible.append((float(w @ matrix @ w), w))
    return min(feasible, key=lambda candidate: candidate[0])


def _portfolio(definition, record):
    n = len(definition["loadings"])
    cfg = FactorMarketConfig(
        n_periods=definition["periods"],
        n_assets=n,
        n_signals=1,
        loadings=definition["loadings"],
        factor_covariance=definition["factor_covariance"],
        idiosyncratic_volatility=definition["idiosyncratic_volatility"],
        means=(0.0,) * n,
        signal_coefficients=(0.0,) * n,
    )
    for seed in range(
        definition["seed_root"], definition["seed_root"] + definition["replications"]
    ):
        market = generate(cfg, seed)
        obs = export_observations(market)
        weights = [
            (level, minimum_variance(shrink_covariance(obs.returns, level)))
            for level in definition["shrinkages"]
        ]
        evaluation_cov = np.array(market.ground_truth["unconditional_covariance"])
        variance, reference = _reference_portfolio(evaluation_cov)
        for level, portfolio in weights:
            w = portfolio.weights
            record(
                "portfolio",
                seed=seed,
                shrinkage=level,
                hashes=market.content_hashes(),
                weight_distance_l1=float(np.sum(np.abs(w - reference))),
                true_variance_ratio=float(w @ evaluation_cov @ w / variance),
                budget_residual=portfolio.budget_residual,
                bound_residual=portfolio.bound_residual,
            )


def _summarize(rows, config):
    alpha = config["alpha"]
    groups = {}
    for scenario in ("null", "planted"):
        selected = [r for r in rows if r["pilot"] == "alpha_recovery" and r["scenario"] == scenario]
        if selected:
            rejected = sum(r["held_out_ols"]["p_value"] < alpha for r in selected)
            groups[scenario] = dict(
                n=len(selected),
                rejected=rejected,
                interval=wilson_interval(rejected, len(selected)),
                mean_ic=float(np.mean([r["marginal"]["pearson"] for r in selected])),
                mean_slope=float(np.mean([r["estimated_slope"] for r in selected])),
                mean_mse_change=float(
                    np.mean([r["augmented_mse"] - r["baseline_mse"] for r in selected])
                ),
            )
    dm = []
    for phi in config["dm_calibration"]["dependence"]:
        for bandwidth in (
            config["dm_calibration"]["bandwidth"],
            *config["dm_calibration"]["sensitivity_bandwidths"],
        ):
            selected = [
                r
                for r in rows
                if r["pilot"] == "dm_calibration"
                and r["phi"] == phi
                and r["bandwidth"] == bandwidth
                and r["null_pvalue"] is not None
                and r["alternative_pvalue"] is not None
            ]
            if selected:
                n = len(selected)
                size = sum(r["null_pvalue"] < alpha for r in selected)
                power = sum(r["alternative_pvalue"] < alpha for r in selected)
                lower, upper = wilson_interval(size, n)
                dm.append(
                    dict(
                        phi=phi,
                        bandwidth=bandwidth,
                        n=n,
                        null_rejections=size,
                        null_interval=(lower, upper),
                        power_rejections=power,
                        power_interval=wilson_interval(power, n),
                        null_status="inconclusive" if lower <= alpha <= upper else "failed",
                        low_power=power / n < config["dm_calibration"]["min_pilot_power"],
                        mean_lrv=float(np.mean([r["estimated_lrv"] for r in selected])),
                        true_lrv=selected[0]["true_lrv"],
                    )
                )
    vol = {}
    for row in (r for r in rows if r["pilot"] == "volatility"):
        vol.setdefault(f"{row['scenario']}/{row['method']}", []).append(row)
    vol_summary = {}
    for key, values in vol.items():
        metrics = [r for r in values if r["metrics"] is not None]
        subgroups = {
            group: [
                r["by_regime"][group]["qlike"]
                for r in metrics
                if r["by_regime"].get(group) is not None
            ]
            for group in ("0", "1")
        }
        vol_summary[key] = dict(
            failed=sum(r["failure"] is not None for r in values),
            paths=len(values),
            mean_qlike=float(np.mean([r["metrics"]["qlike"] for r in metrics]))
            if metrics
            else None,
            mean_regime_qlike={k: float(np.mean(v)) for k, v in subgroups.items() if v},
            fit_seconds=sum(r["fit_seconds"] for r in values),
        )
    curves = [r for r in rows if r["pilot"] == "yield_curve"]
    portfolio = {}
    for level in config["portfolio"]["shrinkages"]:
        selected = [r for r in rows if r["pilot"] == "portfolio" and r["shrinkage"] == level]
        if selected:
            portfolio[str(level)] = dict(
                n=len(selected),
                mean_weight_distance_l1=float(np.mean([r["weight_distance_l1"] for r in selected])),
                mean_variance_ratio=float(np.mean([r["true_variance_ratio"] for r in selected])),
            )
    return dict(alpha=groups, dm=dm, volatility=vol_summary, curves=curves, portfolio=portfolio)


def main():
    git = git_state(ROOT)
    if git["dirty"] is not False or not git["commit"]:
        raise ValueError("pilot requires a clean checkout at a committed pre-registration")
    registration = subprocess.check_output(["git", "show", f"HEAD:{REGISTRATION}"], cwd=ROOT)
    config = tomllib.loads(registration.decode())
    if (ROOT / REGISTRATION).read_bytes().replace(b"\r\n", b"\n") != registration or config[
        "partition"
    ] != "synthetic_ground_truth":
        raise ValueError("pilot requires the committed synthetic registration")
    if any(
        os.environ.get(k) != str(config["blas_threads"])
        for k in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS")
    ):
        raise ValueError("set all registered BLAS thread-count variables")
    stamp = utc_now()
    run_id = f"{stamp.strftime('%Y%m%dT%H%M%S%fZ')}_{config['id']}"
    store = ROOT / "experiments" / "codex_m4"
    run = store / run_id
    path = run / "hypotheses.jsonl"
    prereg = dict(
        run_id=run_id,
        commit=git["commit"],
        registration_sha256=sha256(registration),
        partition=config["partition"],
        started_at=stamp.isoformat(),
    )
    publish_once(run / "registration.json", canonical(prereg) + b"\n")
    _append(store / "ledger.jsonl", {**prereg, "event": "registered"})
    start, cpu = time.perf_counter(), time.process_time()
    rows, failures = [], []

    def record(case, **outcome):
        if time.perf_counter() - start > config["wall_budget_seconds"]:
            raise TimeoutError("registered wall budget exceeded")
        row = dict(run_id=run_id, hypothesis=f"{case}:{len(rows)}", pilot=case, **outcome)
        _append(path, row)
        rows.append(row)

    for name, function in (
        ("alpha_recovery", _alpha),
        ("volatility", _volatility),
        ("dm_calibration", _dm),
        ("yield_curve", _curve),
        ("portfolio", _portfolio),
    ):
        try:
            function(config[name], record)
        except (
            ValueError,
            RuntimeError,
            TimeoutError,
            FloatingPointError,
            np.linalg.LinAlgError,
        ) as exc:
            failure = {"pilot": name, "error": str(exc), "exception": type(exc).__name__}
            failures.append(failure)
            _append(path, {"run_id": run_id, "event": "failed", **failure})
    summary = _summarize(rows, config)
    manifest = dict(
        **prereg,
        summary=summary,
        failures=failures,
        hypotheses=len(rows),
        hypothesis_sha256=sha256(path.read_bytes()),
        git=git,
        environment=environment_snapshot(),
        wall_seconds=time.perf_counter() - start,
        cpu_seconds=time.process_time() - cpu,
    )
    data = canonical(manifest) + b"\n"
    publish_once(run / "manifest.json", data)
    _append(
        store / "ledger.jsonl",
        {
            "run_id": run_id,
            "event": "completed",
            "failures": len(failures),
            "manifest_sha256": sha256(data),
        },
    )
    print(
        json.dumps(
            {
                "run_id": run_id,
                "hypotheses": len(rows),
                "wall_seconds": manifest["wall_seconds"],
                "summary": summary,
                "failures": failures,
            },
            indent=2,
        )
    )
    print("M4 PILOT RECORDED" if not failures else "M4 PILOT RECORDED WITH EXECUTION FAILURES")
    return int(bool(failures))


if __name__ == "__main__":
    raise SystemExit(main())
