"""Run a committed, bounded M5 synthetic recovery campaign."""

import json
import os
import subprocess
import time
import tomllib
from collections import Counter
from dataclasses import asdict
from math import sqrt
from pathlib import Path

import numpy as np

from quantlab.data.storage import canonical, publish_once, sha256
from quantlab.discovery.language import Expr, Hypothesis, compile_hypothesis
from quantlab.discovery.ledger import Ledger, verify_ledger
from quantlab.discovery.market import MarketData
from quantlab.discovery.search import Budget, assess, discover
from quantlab.evaluation.discovery_attribution import attribution_graph
from quantlab.evaluation.oracle import export_observations
from quantlab.observations import Observations
from quantlab.reproducibility.config import (
    NullMarketConfig,
    PlantedSignalConfig,
    RegimeMarketConfig,
)
from quantlab.reproducibility.manifest import environment_snapshot, git_state, utc_now
from quantlab.simulation import generate

ROOT = Path(__file__).resolve().parents[1]
REGISTRATION = "campaigns/m5_recovery_v1/prereg.toml"
CASES = ("A", "B", "C", "D", "E", "F")


def _append(path, payload):
    with path.open("ab", buffering=0) as handle:
        handle.write(canonical(payload) + b"\n")
        os.fsync(handle.fileno())


def _generate(case, design, seed):
    shape = dict(
        n_periods=design["periods"], n_assets=design["assets"], n_signals=design["signals"]
    )
    base = dict(
        shape, volatility=design["volatility"], cross_correlation=design["cross_correlation"]
    )
    if case == "A":
        cfg = NullMarketConfig(**base)
    elif case == "F":
        n = shape["n_assets"]
        stay = design["regime_stay"]
        covariances = tuple((value * np.eye(n)).tolist() for value in design["regime_variances"])
        cfg = RegimeMarketConfig(
            **shape,
            transition=((stay, 1 - stay), (1 - stay, stay)),
            initial_probabilities=(0.5, 0.5),
            regime_means=((0.0,) * n,) * 2,
            regime_covariances=covariances,
            signal_coefficients=tuple((beta,) * n for beta in design["regime_coefficients"]),
        )
    else:
        cfg = PlantedSignalConfig(
            **base,
            signal_ic=design["planted_ic"],
            signal_persistence=design["persistence"] if case == "E" else 0.0,
        )
    simulated = generate(cfg, seed)
    observed = export_observations(simulated)
    probe = "independent"
    if case in {"C", "D"}:
        signals = observed.signals.copy()
        if case == "C":
            loading = design["proxy_loading"]
            signals[:, :, 1] = loading * signals[:, :, 0] + sqrt(1 - loading**2) * signals[:, :, 1]
            probe = "correlated_proxy"
        else:
            signals[:, :, 1] = signals[:, :, 0]
            probe = "exact_copy"
        observed = Observations(
            observed.returns, signals, observed.return_available, observed.signal_available
        )
    return (
        cfg,
        MarketData.from_observations(observed),
        probe,
        simulated.generator_version,
        simulated.content_hashes(),
    )


def _leaves(node):
    if node.op == "input":
        return {node.parameter}
    return set().union(*(_leaves(child) for child in node.args))


def _anchor_labels(anchors, data, cfg, probe, run_id, version, ledger):
    programs = {name: Expr("input", (), name) for name in ("signal0", "signal1", "return")}
    programs["lag_signal0"] = Expr("lag", (programs["signal0"],), 1)
    found = []
    for name, expected in zip(anchors["order"], anchors["expected"], strict=True):
        program = compile_hypothesis(
            Hypothesis(programs[name]), data.schema, width=len(data.instruments)
        )
        graph = attribution_graph(
            program, cfg, probe=probe, evidence_run=run_id, generator_version=version
        )
        record = {
            "probe": name,
            "expected": expected,
            "observed": graph.classification,
            "match": expected == graph.classification,
        }
        ledger.append("attribution_anchor", **record, graph=graph.as_record())
        found.append(record)
    return found


def _trial(
    *,
    stage,
    case,
    seed,
    algorithm,
    penalty,
    opts,
    screen,
    anchors,
    cfg,
    data,
    prefix,
    probe,
    run_id,
    version,
    hashes,
    commit,
):
    key = f"{case}_{seed}_{algorithm}_{str(penalty).replace('.', '_')}"
    path = stage / f"{key}.jsonl"
    budget = Budget(
        opts["attempts"],
        opts["work"],
        opts["depth"],
        opts["minimum_coverage"],
        penalty,
        opts["beam_width"],
    )
    started, started_cpu = time.perf_counter(), time.process_time()
    selected = []
    with Ledger(path) as ledger:
        result = discover(
            prefix,
            ledger,
            algorithm=algorithm,
            seed=seed,
            budget=budget,
            code_version=commit,
            horizon=opts["horizon"],
        )
        ledger.append(
            "trial_identity",
            run_id=run_id,
            case=case,
            generator=cfg.generator,
            generator_version=version,
            generator_config=cfg.model_dump(mode="json"),
            synthetic_observation_hashes=hashes,
            proxy=probe,
            discovery_prefix=len(prefix.origins),
            code_version=commit,
            full_dataset=data.identity,
        )
        for candidate in result.ranked[: opts["assessment_top"]]:
            program = candidate.program
            graph = attribution_graph(
                program, cfg, probe=probe, evidence_run=run_id, generator_version=version
            )
            score = assess(candidate, data, budget, ledger, start=len(prefix.origins) - 1)
            ic = score.pearson
            high_ic = ic is not None and abs(ic) >= screen["minimum_assessment_ic"]
            strong_partial = (
                score.incremental is not None
                and abs(score.incremental) >= screen["minimum_assessment_incremental"]
            )
            root = program.root
            observable_gate = (
                root.op == "where"
                and "return" in _leaves(root.args[0])
                and any("signal0" in _leaves(branch) for branch in root.args[1:])
            )
            item = {
                "identity": program.key,
                "class": graph.classification,
                "assessment": asdict(score),
                "operators": program.complexity.operators,
                "lookback": program.complexity.lookback,
                "false_lead": bool(high_ic and graph.classification == "null"),
                "direct_recovery": bool(
                    high_ic and strong_partial and graph.classification == "direct"
                ),
                "regime_proxy_screen": bool(
                    case == "F" and observable_gate and high_ic and strong_partial
                ),
            }
            ledger.append("attribution", **item, graph=graph.as_record())
            selected.append(item)
        probes = _anchor_labels(
            {"order": anchors["order"], "expected": anchors[case]},
            data,
            cfg,
            probe,
            run_id,
            version,
            ledger,
        )
        anchor = ledger.anchor
    verify_ledger(path, anchor)
    return {
        "trial": key,
        "case": case,
        "seed": seed,
        "algorithm": algorithm,
        "penalty": penalty,
        "proposals": result.proposals,
        "unique": result.unique,
        "duplicates": result.duplicates,
        "rejected": result.rejected,
        "scored": result.scored,
        "work": result.work,
        "numerical_failures": result.numerical_failures,
        "wall_seconds": time.perf_counter() - started,
        "cpu_seconds": time.process_time() - started_cpu,
        "selected": selected,
        "anchors": probes,
        "ledger": path.name,
        "anchor": asdict(anchor),
        "ledger_sha256": sha256(path.read_bytes()),
    }


def _summarize(trials):
    selected = [candidate for trial in trials for candidate in trial["selected"]]
    counts = {case: Counter() for case in CASES}
    labels = Counter()
    for trial in trials:
        case, picks = trial["case"], trial["selected"]
        counts[case].update(
            {
                "searches": 1,
                "selected": len(picks),
                "direct_recoveries": int(any(pick["direct_recovery"] for pick in picks)),
                "regime_proxy_screens": int(any(pick["regime_proxy_screen"] for pick in picks)),
                "false_leads": sum(pick["false_lead"] for pick in picks),
            }
        )
        for anchor in trial["anchors"]:
            labels["probes"] += 1
            labels["matched"] += int(anchor["match"])
            labels["abstained"] += int(anchor["observed"] == "unresolved")
    return {
        "searches": len(trials),
        "raw_proposals": sum(trial["proposals"] for trial in trials),
        "unique_per_search_sum": sum(trial["unique"] for trial in trials),
        "duplicates": sum(trial["duplicates"] for trial in trials),
        "rejected": sum(trial["rejected"] for trial in trials),
        "numerical_failures": sum(trial["numerical_failures"] for trial in trials),
        "selected_classes": dict(Counter(pick["class"] for pick in selected)),
        "case_counts": {case: dict(count) for case, count in counts.items()},
        "anchor_counts": dict(labels),
        "ledger_events": sum(t["anchor"]["events"] for t in trials),
    }


def main():
    git = git_state(ROOT)
    if git["dirty"] is not False or not git["commit"]:
        raise ValueError("pilot requires a clean committed checkout")
    if git["commit"][:7] not in {"4d646ac", "3fa2b05"}:
        raise ValueError("historical M5 pilot: reproduce from its original commit and protocol")
    registration = subprocess.check_output(["git", "show", f"HEAD:{REGISTRATION}"], cwd=ROOT)
    opts = tomllib.loads(registration.decode())
    if (
        (ROOT / REGISTRATION).read_bytes().replace(b"\r\n", b"\n") != registration
        or opts["partition"] != "synthetic_ground_truth"
        or opts["classification"] != "exploratory"
    ):
        raise ValueError("the registered synthetic experiment is required")
    for setting in ("OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "OMP_NUM_THREADS"):
        if os.getenv(setting) != str(opts["blas_threads"]):
            raise ValueError("use the registered single-thread environment")
    stamp = utc_now()
    run_id = f"{stamp.strftime('%Y%m%dT%H%M%S%fZ')}_{opts['id']}"
    store = ROOT / "experiments/codex_m5"
    run = store / run_id
    stage = run / "trials"
    stage.mkdir(parents=True, exist_ok=False)
    head = dict(
        run_id=run_id,
        code=git["commit"],
        registration_sha256=sha256(registration),
        partition=opts["partition"],
        created_at=stamp.isoformat(),
    )
    publish_once(run / "registration.json", canonical(head) + b"\n")
    _append(store / "ledger.jsonl", {**head, "event": "registered"})
    started, started_cpu = time.perf_counter(), time.process_time()
    design, search = opts["design"], opts["search"]
    trials, failures = [], []
    try:
        for i, case in enumerate(CASES):
            for repetition in range(design["replications"]):
                seed = design["seed_root"] + 100 * i + repetition
                cfg, data, probe, version, hashes = _generate(case, design, seed)
                prefix = data.prefix(design["search_prefix"])
                for algorithm in search["algorithms"]:
                    for penalty in search["complexity_penalties"]:
                        if time.perf_counter() - started > opts["max_wall_seconds"]:
                            raise TimeoutError("registered pilot wall budget exceeded")
                        try:
                            trials.append(
                                _trial(
                                    stage=stage,
                                    case=case,
                                    seed=seed,
                                    algorithm=algorithm,
                                    penalty=penalty,
                                    opts=search,
                                    screen=opts["screen"],
                                    anchors=opts["anchors"],
                                    cfg=cfg,
                                    data=data,
                                    prefix=prefix,
                                    probe=probe,
                                    run_id=run_id,
                                    version=version,
                                    hashes=hashes,
                                    commit=git["commit"],
                                )
                            )
                        except (
                            ValueError,
                            RuntimeError,
                            ArithmeticError,
                            np.linalg.LinAlgError,
                        ) as exc:
                            failures.append(
                                dict(
                                    case=case,
                                    seed=seed,
                                    algorithm=algorithm,
                                    penalty=penalty,
                                    error=str(exc),
                                )
                            )
    except (TimeoutError, ValueError, RuntimeError, ArithmeticError) as exc:
        failures.append({"error": str(exc), "type": type(exc).__name__})
    summary = _summarize(trials)
    manifest = {
        **head,
        "trial_results": trials,
        "failures": failures,
        "summary": summary,
        "git": git,
        "environment": environment_snapshot(),
        "wall_seconds": time.perf_counter() - started,
        "cpu_seconds": time.process_time() - started_cpu,
    }
    payload = canonical(manifest) + b"\n"
    publish_once(run / "manifest.json", payload)
    _append(
        store / "ledger.jsonl",
        {
            "event": "completed",
            "run_id": run_id,
            "failures": len(failures),
            "manifest_sha256": sha256(payload),
        },
    )
    print(
        json.dumps(
            {
                "run_id": run_id,
                "summary": summary,
                "failures": failures,
                "wall_seconds": manifest["wall_seconds"],
                "cpu_seconds": manifest["cpu_seconds"],
            },
            indent=2,
        )
    )
    print("M5 PILOT RECORDED" if not failures else "M5 PILOT RECORDED WITH EXECUTION FAILURES")
    return int(bool(failures))


if __name__ == "__main__":
    raise SystemExit(main())
