"""Read-only final audit of registry contracts and immutable evidence receipts."""

import argparse
import hashlib
import importlib
import json
from pathlib import Path
import subprocess
from dataclasses import fields
from quantlab.reproducibility.runner import verify_run
from quantlab.evaluation.truth import SPECIFICATIONS
from quantlab.simulation import REGISTRY, GENERATOR_VERSIONS, REGISTRY_VERSION

root = Path(__file__).resolve().parents[1]
parser = argparse.ArgumentParser()
parser.add_argument("--original-copy", type=Path)
args = parser.parse_args()
assert set(REGISTRY) == set(GENERATOR_VERSIONS) == set(SPECIFICATIONS)
for name, factory in REGISTRY.items():
    assert (
        importlib.import_module(factory.__module__).GENERATOR_VERSION
        == GENERATOR_VERSIONS[name]
        == SPECIFICATIONS[name].version
    )
    assert all(getattr(SPECIFICATIONS[name], f.name) for f in fields(SPECIFICATIONS[name]))
single = []
calibration = []
comparison = []
records = 0
for path in sorted((root / "experiments").glob("*/manifest.json")):
    m = json.loads(path.read_text(encoding="utf-8"))
    if m.get("schema_version") in ("1", "2"):
        report = verify_run(path)
        assert report.ok, (path, report.checks)
        single.append(m["run_id"])
    elif m.get("schema_version") == "calibration-1":
        data = (path.parent / "hypotheses.jsonl").read_bytes()
        assert hashlib.sha256(data).hexdigest() == m["dataset_sha256"], path
        rows = [json.loads(line) for line in data.splitlines()]
        assert len({x["hypothesis_id"] for x in rows}) == len(rows), path
        records += len(rows)
        calibration.append(m["run_id"])
    elif m.get("schema_version") == "comparison-1":
        comparison.append(m["run_id"])
    else:
        raise ValueError("unknown immutable manifest schema")
entries = [
    json.loads(line)
    for line in (root / "experiments/ledger.jsonl").read_text(encoding="utf-8").splitlines()
]
for entry in entries:
    d = root / "experiments" / entry["run_id"]
    assert d.is_dir() and ((d / "manifest.json").exists() or (d / "failure.json").exists()), entry
arrays = subprocess.check_output(["git", "ls-files", "*.npy", "*.npz"], cwd=root).decode().strip()
assert not arrays
tracked = list(
    filter(
        None,
        subprocess.check_output(["git", "ls-files", "-z", "experiments", "results"], cwd=root)
        .decode()
        .split("\0"),
    )
)
for name in tracked:
    old = subprocess.check_output(["git", "show", "HEAD:" + name], cwd=root)
    current = (root / name).read_bytes()
    if name == "experiments/ledger.jsonl":
        assert current.startswith(old), name
    else:
        assert current == old, name
original = "NOT CHECKED: original copy not supplied"
if args.original_copy:
    source = args.original_copy
    for path in (source / "experiments").glob("*/manifest.json"):
        assert path.read_bytes() == (root / path.relative_to(source)).read_bytes()
    assert (
        (root / "experiments/ledger.jsonl")
        .read_bytes()
        .startswith((source / "experiments/ledger.jsonl").read_bytes())
    )
    original = "original manifests byte-identical; ledger exact prefix; original retained"
print(
    json.dumps(
        dict(
            status="VERIFIED",
            registry_version=REGISTRY_VERSION,
            generators=GENERATOR_VERSIONS,
            single_market_runs_verified=single,
            calibration_ledgers_verified=calibration,
            evaluation_records=records,
            comparison_records=comparison,
            ledger_events=len(entries),
            historical_git_objects_match_original_bytes=True,
            no_tracked_data_arrays=True,
            original_copy=original,
            failed_run_receipts=[
                str(p.relative_to(root)) for p in (root / "experiments").glob("*/failure.json")
            ],
        ),
        indent=2,
    )
)
