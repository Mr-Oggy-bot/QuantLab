"""Experiment manifests: what was run, with which configuration, seed, code and environment.

Integrity rules enforced here:
* A manifest file is created with exclusive mode ("x"): an existing manifest is never
  overwritten. Re-running an experiment creates a new run_id.
* Every run is appended to ``<experiments_dir>/ledger.jsonl`` (append-only).
* Output arrays are identified by content hashes (dtype + shape + bytes), which are
  independent of file-format details.
"""

from __future__ import annotations

import datetime as _dt
import hashlib
import importlib.metadata as _md
import json
import os
import platform
import subprocess
import sys
import sysconfig
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict

import quantlab
from quantlab.reproducibility.config import canonical_json

SCHEMA_VERSION = "2"
_TRACKED_PACKAGES = ("numpy", "scipy", "pydantic")


class OutputRecord(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")
    content_sha256: str
    shape: list[int]
    dtype: str
    path: str | None = None  # relative to the run directory; None if not persisted


class ExperimentManifest(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    schema_version: Literal["1", "2"] = SCHEMA_VERSION
    run_id: str
    created_utc: str
    experiment_name: str
    description: str
    data_partition: str
    config: dict[str, Any]
    config_sha256: str
    seed: int
    generator: str
    generator_version: str
    ground_truth: dict[str, Any]
    outputs: dict[str, OutputRecord]
    summary_statistics: dict[str, Any]
    environment: dict[str, Any]
    git: dict[str, Any]
    status: Literal["completed"] = "completed"
    execution_seconds: float | None = None
    cpu_seconds: float | None = None
    dataset_sha256: str | None = None
    rng: str | None = None
    classification: Literal["legacy", "exploratory", "official"] = "legacy"


def utc_now() -> _dt.datetime:
    return _dt.datetime.now(_dt.UTC)


def environment_snapshot() -> dict[str, Any]:
    pkgs = {}
    for name in _TRACKED_PACKAGES:
        try:
            pkgs[name] = _md.version(name)
        except _md.PackageNotFoundError:  # pragma: no cover
            pkgs[name] = None
    return {
        "quantlab_version": quantlab.__version__,
        "python": sys.version.split()[0],
        "python_implementation": platform.python_implementation(),
        "platform": platform.platform(),
        "machine": platform.machine(),
        "packages": pkgs,
        "all_distributions": dict(
            sorted(
                (d.metadata["Name"], d.version) for d in _md.distributions() if d.metadata["Name"]
            )
        ),
        "thread_environment": {
            k: os.environ.get(k)
            for k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS")
        },
    }


def git_state(start: Path) -> dict[str, Any]:
    """Commit hash and dirty flag, or an explicit record that they are unavailable."""

    def _git(*args: str) -> str | None:
        try:
            out = subprocess.run(
                ["git", *args], cwd=start, capture_output=True, text=True, timeout=10, check=False
            )
        except (OSError, subprocess.SubprocessError):
            return None
        return out.stdout.strip() if out.returncode == 0 else None

    commit = _git("rev-parse", "HEAD")
    status = _git("status", "--porcelain")
    root = _git("rev-parse", "--show-toplevel")
    inventory = {}
    if root:
        proc = subprocess.run(
            ["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard"],
            cwd=root,
            capture_output=True,
            check=True,
        )
        for name in sorted(set(proc.stdout.decode("utf-8").split("\0")) - {""}):
            if name.split("/")[0] in {"experiments", "results"}:
                continue
            path = Path(root) / name
            if path.is_symlink():
                raise ValueError("source symlinks are not supported for provenance")
            inventory[name] = (
                hashlib.sha256(path.read_bytes()).hexdigest() if path.is_file() else None
            )
    source_hash = hashlib.sha256(canonical_json(inventory).encode()).hexdigest() if root else None
    return {
        "source_sha256": source_hash,
        "source_files": inventory,
        "commit": commit,
        "dirty": None if status is None else bool(status),
        "note": None if commit else "no git commit available: code state is NOT pinned",
    }


def require_tracked_executables(root: Path, *inputs: Path) -> None:
    """Refuse untracked project code, entrypoints and declared executable inputs."""
    root = root.resolve()
    tracked = set(
        subprocess.check_output(["git", "ls-files", "-z", "--cached"], cwd=root)
        .decode("utf-8")
        .split("\0")
    )
    environment = tuple(
        Path(sysconfig.get_path(key)).resolve()
        for key in ("stdlib", "platstdlib", "purelib", "platlib")
    )

    def check(path: Path, *, dependency: bool = False) -> None:
        resolved = path.resolve()
        if resolved.is_relative_to(root):
            relative = resolved.relative_to(root)
            if relative.parts[0] in {"experiments", "results"}:
                raise ValueError(f"executable input outside the source inventory: {path}")
            if relative.as_posix() in tracked and resolved.is_file():
                return
        elif dependency and any(resolved.is_relative_to(base) for base in environment):
            return
        raise ValueError(f"untracked or external executable experiment input: {path}")

    for path in inputs:
        check(path)
    for module in tuple(sys.modules.values()):
        path = getattr(module, "__file__", None)
        if path and not path.startswith("<"):
            check(Path(path), dependency=True)
    frame = sys._getframe(1)
    while frame is not None:
        path = frame.f_code.co_filename
        if not path.startswith("<"):
            check(Path(path), dependency=True)
        frame = frame.f_back


def write_manifest(manifest: ExperimentManifest, run_dir: Path) -> Path:
    run_dir.mkdir(parents=True, exist_ok=True)
    path = run_dir / "manifest.json"
    with path.open("x", encoding="utf-8") as fh:  # refuse to overwrite
        json.dump(manifest.model_dump(mode="json"), fh, indent=2, sort_keys=True, allow_nan=False)
        fh.write("\n")
    return path


def append_ledger(experiments_dir: Path, manifest: ExperimentManifest, event: str) -> None:
    experiments_dir.mkdir(parents=True, exist_ok=True)
    entry = {
        "event": event,
        "run_id": manifest.run_id,
        "logged_utc": utc_now().isoformat(),
        "experiment_name": manifest.experiment_name,
        "config_sha256": manifest.config_sha256,
        "seed": manifest.seed,
        "generator": f"{manifest.generator}@{manifest.generator_version}",
        "outputs": {k: v.content_sha256 for k, v in manifest.outputs.items()},
    }
    with (experiments_dir / "ledger.jsonl").open("a", encoding="utf-8") as fh:
        fh.write(canonical_json(entry) + "\n")


def load_manifest(path: str | Path) -> ExperimentManifest:
    with Path(path).open(encoding="utf-8") as fh:
        return ExperimentManifest.model_validate(json.load(fh))
