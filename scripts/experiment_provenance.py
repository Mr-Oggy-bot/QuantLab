"""Verify the read-only cross-campaign provenance index against its source commits."""

import json
import subprocess
import tomllib
from pathlib import Path

from quantlab.data.storage import sha256
from quantlab.discovery.ledger import Anchor, verify_ledger

ROOT = Path(__file__).resolve().parents[1]


def main():
    entries = tomllib.loads((ROOT / "docs/EXPERIMENT_PROVENANCE.toml").read_text(encoding="utf-8"))
    chains = 0
    for item in entries["ledger"]:
        commit, source = item["checkpoint"], item["source_path"]
        archived = subprocess.check_output(["git", "show", f"{commit}:{source}"], cwd=ROOT)
        current = (ROOT / item["retained_path"]).read_bytes()
        if current != archived or sha256(current) != item["sha256"]:
            raise ValueError(f"historical ledger changed: {item['name']}")
        for line in current.splitlines():
            event = json.loads(line)
            folder = ROOT / item["run_root"] / event["run_id"]
            manifest = folder / "manifest.json"
            if not manifest.exists() and not (folder / "failure.json").exists():
                raise ValueError(f"missing run receipt: {folder}")
            if "manifest_sha256" in event:
                if sha256(manifest.read_bytes()) != event["manifest_sha256"]:
                    raise ValueError(f"manifest hash disagreement: {manifest}")
                for trial in json.loads(manifest.read_bytes()).get("trial_results", ()):
                    target = folder / "trials" / trial["ledger"]
                    if sha256(target.read_bytes()) != trial["ledger_sha256"]:
                        raise ValueError(f"trial file differs: {target}")
                    verify_ledger(target, Anchor(**trial["anchor"]))
                    chains += 1
        print(item["name"], "VERIFIED", item["checkpoint"], len(current.splitlines()))
    print(
        f"PROVENANCE INDEX VERIFIED: {len(entries['ledger'])} historical ledgers, {chains} chains"
    )


if __name__ == "__main__":
    main()
