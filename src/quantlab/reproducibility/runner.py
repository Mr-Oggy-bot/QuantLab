"""Run a configured synthetic-market experiment and verify a past run.

``run_experiment`` generates the market, computes descriptive diagnostics, persists
arrays (optional) and writes an immutable manifest plus a ledger entry.

``verify_run`` re-derives everything from the manifest alone (config + seed) and
checks: config hash, content hashes of regenerated arrays, on-disk array hashes,
and ground truth. It never modifies the run directory.
"""

from __future__ import annotations

import hashlib
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import numpy as np

import quantlab
from quantlab.reproducibility.config import ExperimentConfig, canonical_json, load_config
from quantlab.reproducibility.manifest import (
    ExperimentManifest,
    OutputRecord,
    append_ledger,
    environment_snapshot,
    git_state,
    load_manifest,
    require_tracked_executables,
    utc_now,
    write_manifest,
)
from quantlab.simulation import SyntheticMarket, generate
from quantlab.simulation.base import array_sha256


def predictive_ic_matrix(market: SyntheticMarket) -> np.ndarray:
    """Sample Pearson IC per (asset, signal): corr(signals[t,i,k], returns[t+1,i]), shape (N,K)."""
    result = np.empty((market.returns.shape[1], market.signals.shape[2]))
    for k in range(market.signals.shape[2]):
        s, r = market.predictive_pairs(k)
        sc, rc = s - s.mean(axis=0), r - r.mean(axis=0)
        num = np.einsum("tn,tn->n", sc, rc)
        den = np.sqrt(np.einsum("tn,tn->n", sc, sc) * np.einsum("tn,tn->n", rc, rc))
        result[:, k] = num / den
    return result


def describe_market(market: SyntheticMarket) -> dict[str, Any]:
    """Descriptive statistics only. These are NOT hypothesis tests and carry no inference."""
    r = market.returns
    t_len, n = r.shape
    ic = predictive_ic_matrix(market)
    mean_ic = ic.mean(axis=0)
    best = int(np.argmax(np.abs(mean_ic)))
    rc = r - r.mean(axis=0)
    lag1 = (rc[1:] * rc[:-1]).sum(axis=0) / (rc * rc).sum(axis=0)
    out: dict[str, Any] = {
        "kind": "descriptive_only",
        "n_periods": t_len,
        "n_assets": n,
        "n_signals": int(market.signals.shape[2]),
        "pooled_return_mean": float(r.mean()),
        "pooled_return_std": float(r.std(ddof=1)),
        "mean_lag1_return_autocorrelation": float(lag1.mean()),
        "mean_ic_by_signal_min": float(mean_ic.min()),
        "mean_ic_by_signal_max": float(mean_ic.max()),
        "largest_abs_mean_ic_signal": best,
        "largest_abs_mean_ic_value": float(mean_ic[best]),
        "approx_null_se_of_mean_ic": float(1.0 / np.sqrt((t_len - 1) * n)),
    }
    if n > 1:
        corr = np.corrcoef(r, rowvar=False)
        out["mean_pairwise_return_correlation"] = float(corr[np.triu_indices(n, 1)].mean())
    return out


@dataclass
class RunResult:
    run_dir: Path
    manifest: ExperimentManifest


def run_experiment(
    cfg: ExperimentConfig,
    experiments_dir: Path,
    *,
    persist_data: bool = True,
    repo_root: Path | None = None,
    official: bool = False,
    config_source: Path | None = None,
) -> RunResult:
    started, cpu_started = time.perf_counter(), time.process_time()
    root = repo_root or Path.cwd()
    inputs = (config_source,) if config_source else ()
    provenance = git_state(root)
    if official and (not provenance["commit"] or provenance["dirty"] is not False):
        raise ValueError("official campaigns require a committed, clean working tree")
    if official and not Path(quantlab.__file__).resolve().is_relative_to(
        (repo_root or Path.cwd()).resolve() / "src"
    ):
        raise ValueError("official campaigns must import source from the recorded repository")
    executable_start = require_tracked_executables(root, *inputs) if official else None
    market = generate(cfg.market, cfg.seed)
    created = utc_now()
    cfg_hash = cfg.sha256()
    run_id = f"{created.strftime('%Y%m%dT%H%M%S%fZ')}_{cfg.name}_{cfg_hash[:8]}"
    run_dir = experiments_dir / run_id
    run_dir.mkdir(parents=True, exist_ok=False)

    outputs: dict[str, OutputRecord] = {}
    for name, arr in (("returns", market.returns), ("signals", market.signals)):
        rel = None
        if persist_data:
            (run_dir / "data").mkdir(exist_ok=True)
            rel = f"data/{name}.npy"
            np.save(run_dir / rel, arr, allow_pickle=False)
        outputs[name] = OutputRecord(
            content_sha256=array_sha256(arr), shape=list(arr.shape), dtype=str(arr.dtype), path=rel
        )

    environment = environment_snapshot()
    manifest = ExperimentManifest(
        run_id=run_id,
        created_utc=created.isoformat(),
        experiment_name=cfg.name,
        description=cfg.description,
        data_partition=cfg.data_partition,
        config=cfg.model_dump(mode="json"),
        config_sha256=cfg_hash,
        seed=cfg.seed,
        generator=market.generator,
        generator_version=market.generator_version,
        ground_truth=market.ground_truth,
        outputs=outputs,
        summary_statistics=describe_market(market),
        environment=environment,
        git=provenance,
        execution_seconds=time.perf_counter() - started,
        cpu_seconds=time.process_time() - cpu_started,
        dataset_sha256=hashlib.sha256(canonical_json(market.content_hashes()).encode()).hexdigest(),
        rng=market.ground_truth.get(
            "rng_implementation",
            "numpy.random.Generator(PCG64); SeedSequence.spawn(4); roles in simulation/base.py",
        ),
        classification="official" if official else "exploratory",
    )
    if git_state(repo_root or Path.cwd())["source_sha256"] != provenance["source_sha256"]:
        raise RuntimeError("source changed during experiment; refusing completed manifest")
    if official:
        environment["executable_provenance"] = require_tracked_executables(
            root, *inputs, previous=executable_start
        )
        manifest = manifest.model_copy(update={"environment": environment})
    write_manifest(manifest, run_dir)
    append_ledger(experiments_dir, manifest, event="run_completed")
    return RunResult(run_dir=run_dir, manifest=manifest)


@dataclass
class VerificationReport:
    ok: bool
    checks: dict[str, bool] = field(default_factory=dict)
    warnings: list[str] = field(default_factory=list)


def verify_run(manifest_path: str | Path) -> VerificationReport:
    manifest_path = Path(manifest_path)
    m = load_manifest(manifest_path)
    rep = VerificationReport(ok=True)

    cfg = ExperimentConfig.model_validate(m.config)
    rep.checks["config_hash_matches"] = cfg.sha256() == m.config_sha256
    rep.checks["seed_matches_config"] = cfg.seed == m.seed

    market = generate(cfg.market, cfg.seed)
    rep.checks["generator_version_matches"] = market.generator_version == m.generator_version
    regenerated = market.content_hashes()
    for name, rec in m.outputs.items():
        rep.checks[f"regenerated_{name}_hash_matches"] = regenerated.get(name) == rec.content_sha256
        if rec.path is not None:
            p = manifest_path.parent / rec.path
            if p.exists():
                on_disk = np.load(p, allow_pickle=False)
                rep.checks[f"on_disk_{name}_hash_matches"] = (
                    array_sha256(on_disk) == rec.content_sha256
                )
            else:
                rep.warnings.append(f"{rec.path} not present on disk (not versioned); skipped")
    if m.schema_version == "2":
        rep.checks["dataset_hash_matches"] = (
            m.dataset_sha256
            == hashlib.sha256(
                canonical_json({k: v.content_sha256 for k, v in m.outputs.items()}).encode()
            ).hexdigest()
        )
    rep.checks["ground_truth_matches"] = market.ground_truth == m.ground_truth

    env_now = environment_snapshot()
    if env_now["packages"] != m.environment.get("packages"):
        rep.warnings.append(
            "package versions differ: "
            f"recorded={m.environment.get('packages')} now={env_now['packages']}"
        )
    rep.ok = all(rep.checks.values())
    return rep


def run_from_file(config_path: str | Path, experiments_dir: str | Path, **kw: Any) -> RunResult:
    return run_experiment(
        load_config(config_path), Path(experiments_dir), config_source=Path(config_path), **kw
    )
