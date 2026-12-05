"""Read-only verification of frozen integration evidence and deterministic replay."""

import argparse
import hashlib
import json
import subprocess
from pathlib import Path

from quantlab.data.storage import sha256
from quantlab.discovery.ledger import Anchor, verify_ledger
from quantlab.reproducibility.config import canonical_json
from quantlab.reproducibility.runner import verify_run

ROOT = Path(__file__).resolve().parents[1]
M3_LEDGER = "experiments/claude_m3/ledger-at-8e5a451.jsonl"


def read(path):
    return json.loads(path.read_bytes())


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT)


def historical():
    checked, trials, markets = set(), 0, 0
    replay_failures = []
    for checkpoint in ("c158af4", "e5f7866", "8e5a451", "0986e77", "29787c5"):
        blobs = git("ls-tree", "-rz", checkpoint, "--", "experiments", "results", "campaigns")
        for entry in blobs.decode().strip("\0").split("\0"):
            info, name = entry.split("\t")
            if name == "experiments/ledger.jsonl" and checkpoint == "8e5a451":
                name = M3_LEDGER
            digest = info.split()[2]
            if (name, digest) in checked:
                continue
            data = (ROOT / name).read_bytes()
            if name.startswith("campaigns/"):
                data = data.replace(b"\r\n", b"\n")
            actual = hashlib.sha1(f"blob {len(data)}\0".encode() + data).hexdigest()
            if actual != digest:
                raise ValueError(f"{checkpoint} blob differs: {name}")
            checked.add((name, digest))
    for name, _ in sorted(checked):
        if not name.endswith("/manifest.json"):
            continue
        path = ROOT / name
        manifest = read(path)
        if manifest.get("schema_version") in {"1", "2"}:
            report = verify_run(path)
            if not report.ok:
                replay_failures.append(manifest["run_id"])
                print(f"HISTORICAL REPLAY DIFFERS {manifest['run_id']}: {report.checks}")
            else:
                markets += 1
        if manifest.get("schema_version") == "campaign-1":
            if sha256((path.parent / "backtests.jsonl").read_bytes()) != manifest["dataset_sha256"]:
                raise ValueError(f"M3 backtest digest mismatch: {path}")
            config = canonical_json(manifest["configuration"]).encode()
            if sha256(config) != manifest["preregistration_sha256"]:
                raise ValueError(f"M3 preregistration digest mismatch: {path}")
        for receipt in manifest.get("trial_results", ()):
            ledger = path.parent / "trials" / receipt["ledger"]
            if sha256(ledger.read_bytes()) != receipt["ledger_sha256"]:
                raise ValueError(f"M5 trial digest mismatch: {ledger}")
            verify_ledger(ledger, Anchor(**receipt["anchor"]))
            trials += 1
    print(
        f"HISTORICAL EVIDENCE CHECKED: {len(checked)} exact blobs, "
        f"{markets} matching M1 replays, {len(replay_failures)} differing, {trials} M5 chains"
    )
    return not replay_failures


def campaign(path):
    manifest = read(path / "manifest.json")
    registration = read(path / "registration.json")
    commit = manifest["git"]["commit"]
    content = git("show", f"{commit}:campaigns/m2_m5_integration_v1/prereg.toml")
    if sha256(content) != manifest["preregistration_sha256"] or any(
        manifest[k] != registration[k] for k in ("run_id", "git", "preregistration_sha256")
    ):
        raise ValueError(f"invalid integrated campaign registration: {path}")
    ledger = path / "events.jsonl"
    if sha256(ledger.read_bytes()) != manifest["events_sha256"]:
        raise ValueError(f"invalid integrated campaign ledger: {path}")
    verify_ledger(ledger, Anchor(**manifest["events"]))
    for case, receipt in manifest["case_evidence"].items():
        item = path / "cases" / f"{case}.json"
        detail = read(item)
        if sha256(item.read_bytes()) != receipt["sha256"] or detail["status"] != receipt["status"]:
            raise ValueError(f"invalid case evidence: {item}")
        trial = detail.get("trial")
        if trial:
            file = path / trial["file"]
            if sha256(file.read_bytes()) != trial["sha256"]:
                raise ValueError(f"invalid trial evidence: {file}")
            verify_ledger(file, Anchor(**trial["anchor"]))
    case_count = len(manifest["case_evidence"])
    print(f"INTEGRATION EVIDENCE VERIFIED: {manifest['run_id']} {case_count} cases")
    return commit, manifest["case_evidence"]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runs", type=Path, nargs="*")
    parser.add_argument("--historical", action="store_true")
    args = parser.parse_args()
    history_ok = historical() if args.historical else True
    if args.runs:
        records = [campaign(path) for path in args.runs]
        if len(records) > 1:
            if any(item != records[0] for item in records[1:]):
                raise SystemExit("INTEGRATION REPLAY DIFFERS")
            print("INTEGRATION REPLAY MATCHES ALL CASE HASHES")
    raise SystemExit(0 if history_ok else 1)
