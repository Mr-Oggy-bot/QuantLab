"""Calibration campaign runner with provenance.

Usage:
    python -m calibration_lab.harness CONFIG.toml            # registered run (clean tree)
    python -m calibration_lab.harness CONFIG.toml --smoke    # development smoke only

Registered runs:
* refuse to start unless every executed source file (``calibration_lab/**/*.py`` and the
  config) is tracked by git and unmodified. This closes, for this runner, the F18 gap where
  untracked or git-ignored code is unpinned;
* append ``run_started`` and then ``run_finished`` or ``run_failed`` to
  ``experiments/claude_m6_calibration/ledger.jsonl``. These are separate ledgers: nothing is
  written to any other ledger;
* write ``experiments/claude_m6_calibration/<run_id>/`` with ``records.jsonl`` (one line per
  environment and replication, all arms), ``summary.json`` and ``manifest.json`` (config,
  seeds, source hashes, git commit, versions, timings, sha256 of every output).

Smoke runs write to ``results/claude_m6_calibration/smoke/<run_id>/`` and set
``"confirmatory": false``. Every run sets that field to false unless its config declares
``stage = "confirmatory"``. The runner also refuses that stage for now, because no
preregistration is frozen.

Seeds: replication r of environment e uses SeedSequence([root_seed, crc32(e), r]), spawned
into (market, bootstrap) streams. Results therefore do not depend on the order of
environments in the config or on the number of workers.
"""

from __future__ import annotations

import hashlib
import json
import multiprocessing as mp
import os
import platform
import subprocess
import sys
import time
import tomllib
import zlib
from dataclasses import asdict
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import scipy

from . import LAB_VERSION
from .arms import ARMS, PRODUCTION_ARMS, ArmConfig, run_arms
from .environments import ENVIRONMENTS
from .metrics import score_outcome, summarize

ROOT = Path(__file__).resolve().parent.parent
LEDGER = ROOT / "experiments" / "claude_m6_calibration" / "ledger.jsonl"


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def seeds_for(root_seed: int, env: str, rep: int):
    ss = np.random.SeedSequence([root_seed, zlib.crc32(env.encode()), rep])
    market, boot = ss.spawn(2)
    return np.random.default_rng(market), np.random.default_rng(boot)


def replicate(task):
    env_name, rep, cfg_dict, root_seed, instruments, pool, arms = task
    cfg = ArmConfig(**cfg_dict)
    env = ENVIRONMENTS[env_name]
    rng_m, rng_b = seeds_for(root_seed, env_name, rep)
    t0 = time.process_time()
    market = env(rng_m, cfg.periods, instruments, pool)
    gen_seconds = time.process_time() - t0
    lookback = np.array([c.lookback for c in market.candidates])
    fixed = np.array([c.fixed_direction for c in market.candidates])
    outcomes = run_arms(market.scores, lookback, cfg, rng_b, arms, fixed)
    return {
        "environment": env_name,
        "replication": rep,
        "generation_seconds": gen_seconds,
        "representable": len(market.representable),
        "arms": {
            a: score_outcome(o, market.theta, market.candidates, market.representable)
            for a, o in outcomes.items()
        },
    }


def executed_sources(config_path: Path) -> dict[str, str]:
    files = [*sorted((ROOT / "calibration_lab").rglob("*.py")), config_path.resolve()]

    def key(f: Path) -> str:  # a config outside the repository can never pass the clean check
        return (
            str(f.relative_to(ROOT)).replace("\\", "/")
            if f.is_relative_to(ROOT)
            else f"external:{f}"
        )

    return {key(f): sha256(f.read_bytes()) for f in files}


def git(*args) -> str:
    return subprocess.run(
        ["git", "-C", str(ROOT), *args], check=True, capture_output=True, text=True
    ).stdout


def provenance_check(sources: dict[str, str]) -> dict:
    internal = [s for s in sources if not s.startswith("external:")]
    tracked = set(git("ls-files", "--", *internal).split())
    untracked = sorted(set(sources) - tracked)
    modified = sorted(set(git("diff", "--name-only", "HEAD", "--", *internal).split()))
    return {
        "commit": git("rev-parse", "HEAD").strip(),
        "untracked_sources": untracked,
        "modified_sources": modified,
        "clean": not untracked and not modified,
    }


def subject_provenance(expected_commit: str | None) -> dict:
    """Pin the production subject for configs that request production arms.

    The subject is the checkout whose ``src`` is ``QUANTLAB_SUBJECT_SRC`` (it must also be on
    PYTHONPATH). Clean means: HEAD equals the config's ``subject_commit``; no modified or
    untracked files; no git-ignored ``.py`` under ``src`` (the F18 gap); and the imported
    ``quantlab.falsification.testing`` resolves inside that ``src``."""
    src = os.environ.get("QUANTLAB_SUBJECT_SRC")
    info: dict = {"subject_src": src, "subject_commit_expected": expected_commit}
    problems = []
    if not src or not expected_commit:
        problems.append("QUANTLAB_SUBJECT_SRC and config subject_commit are both required")
    else:
        repo = Path(src).resolve().parent

        def sg(*args):
            return subprocess.run(
                ["git", "-C", str(repo), *args], check=True, capture_output=True, text=True
            ).stdout

        head = sg("rev-parse", "HEAD").strip()
        dirty = sg("status", "--porcelain", "--untracked-files=all").splitlines()
        ignored_py = [
            f
            for f in sg(
                "ls-files", "--others", "--ignored", "--exclude-standard", "--", "src"
            ).splitlines()
            if f.endswith(".py")
        ]
        tracked = sorted(f for f in sg("ls-files", "--", "src").splitlines() if f)
        digest = hashlib.sha256()
        for f in tracked:
            digest.update(f.encode() + b"\0" + (repo / f).read_bytes() + b"\0")
        from .adapters.production import load_subject

        module = Path(load_subject().__file__).resolve()
        info.update(
            subject_commit=head,
            subject_dirty_paths=[d for d in dirty if d],
            subject_ignored_py=ignored_py,
            subject_src_sha256=digest.hexdigest(),
            subject_module=str(module),
        )
        if head != expected_commit:
            problems.append(f"subject HEAD {head} != subject_commit {expected_commit}")
        if info["subject_dirty_paths"] or ignored_py:
            problems.append("subject checkout is not clean")
        if not module.is_relative_to(Path(src).resolve()):
            problems.append(f"imported production module {module} is outside {src}")
    info["subject_problems"] = problems
    info["subject_clean"] = not problems
    return info


def append_ledger(event: str, **payload):
    LEDGER.parent.mkdir(parents=True, exist_ok=True)
    row = {"event": event, "at": datetime.now(UTC).isoformat(), **payload}
    with LEDGER.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(row, sort_keys=True) + "\n")


def load_config(path: Path) -> dict:
    cfg = tomllib.loads(path.read_text(encoding="utf-8"))
    unknown = set(cfg["environments"]) - set(ENVIRONMENTS)
    if unknown:
        raise ValueError(f"unknown environments: {sorted(unknown)}")
    if cfg.get("stage") == "confirmatory":
        raise ValueError("confirmatory runs are refused until a preregistration is frozen")
    return cfg


def run(config_path: str, smoke: bool = False) -> Path:
    path = Path(config_path)
    cfg = load_config(path)
    sources = executed_sources(path)
    prov = provenance_check(sources)
    if not smoke and not prov["clean"]:
        raise SystemExit(f"refused: executed sources are not committed: {prov}")
    run_id = datetime.now(UTC).strftime("%Y%m%dT%H%M%S%fZ") + "_" + cfg["name"]
    base = ROOT / (
        "results/claude_m6_calibration/smoke" if smoke else "experiments/claude_m6_calibration"
    )
    out = base / run_id
    arm_cfg = ArmConfig(**cfg["arm"])
    arms = tuple(cfg.get("arms", ARMS))
    tasks = [
        (e, r, asdict(arm_cfg), cfg["root_seed"], cfg["instruments"], cfg["pool"], arms)
        for e in cfg["environments"]
        for r in range(cfg["replications"])
    ]
    header = {"run_id": run_id, "config_sha256": sha256(path.read_bytes()), "smoke": smoke, **prov}
    if set(PRODUCTION_ARMS) & set(arms):
        subject = subject_provenance(cfg.get("subject_commit"))
        if not smoke and not subject["subject_clean"]:
            raise SystemExit(f"refused: production subject is not pinned: {subject}")
        header["subject"] = subject
    if not smoke:
        append_ledger("run_started", **header, tasks=len(tasks))
    wall0, cpu0 = time.perf_counter(), time.process_time()
    try:
        workers = int(cfg.get("workers", 1))
        if workers > 1:
            with mp.get_context("spawn").Pool(workers) as pool:
                results = list(pool.imap(replicate, tasks, chunksize=4))
        else:
            results = [replicate(t) for t in tasks]
    except BaseException as exc:
        if not smoke:
            append_ledger("run_failed", run_id=run_id, error=repr(exc))
        raise
    wall, cpu_parent = time.perf_counter() - wall0, time.process_time() - cpu0
    out.mkdir(parents=True, exist_ok=False)
    records_bytes = "".join(json.dumps(r, sort_keys=True) + "\n" for r in results).encode()
    (out / "records.jsonl").write_bytes(records_bytes)
    summary = {}
    for e in cfg["environments"]:
        rows = [r for r in results if r["environment"] == e]
        env = ENVIRONMENTS[e]
        summary[e] = {
            "kind": env.kind,
            "assumption": env.assumption,
            "gates_error_control": env.gates_error_control,
            "confirmatory_evidence": False,
            "arms": {
                a: summarize([r["arms"][a] for r in rows], rows[0]["representable"]) for a in arms
            },
        }
    summary_bytes = json.dumps(summary, indent=1, sort_keys=True).encode()
    (out / "summary.json").write_bytes(summary_bytes)
    peak = None
    try:
        import resource

        peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        peak_children = resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss
    except ImportError:
        peak_children = None
    manifest = {
        **header,
        "lab_version": LAB_VERSION,
        "stage": cfg.get("stage", "exploratory"),
        "confirmatory": False,
        "config": cfg,
        "sources": sources,
        "python": sys.version,
        "platform": platform.platform(),
        "numpy": np.__version__,
        "scipy": scipy.__version__,
        "threads": {
            k: os.environ.get(k)
            for k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS")
        },
        "wall_seconds": wall,
        "parent_cpu_seconds": cpu_parent,
        "replication_cpu_seconds_total": sum(
            r["generation_seconds"] + sum(a["seconds"] for a in r["arms"].values()) for r in results
        ),
        "peak_rss_kb_self": peak,
        "peak_rss_kb_children": peak_children,
        "records_sha256": sha256(records_bytes),
        "summary_sha256": sha256(summary_bytes),
    }
    (out / "manifest.json").write_text(
        json.dumps(manifest, indent=1, sort_keys=True), encoding="utf-8"
    )
    if not smoke:
        append_ledger("run_finished", run_id=run_id, records_sha256=manifest["records_sha256"])
    print(
        f"RUN {run_id} {'SMOKE' if smoke else 'REGISTERED'} tasks={len(tasks)} "
        f"wall={wall:.1f}s -> {out}"
    )
    return out


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    run(args[0], smoke="--smoke" in sys.argv)
