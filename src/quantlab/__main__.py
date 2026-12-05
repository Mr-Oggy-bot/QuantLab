"""Command line: ``python -m quantlab run CONFIG`` and ``python -m quantlab verify MANIFEST``."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path


def main(argv: list[str] | None = None) -> int:
    from quantlab.reproducibility.runner import run_from_file, verify_run

    p = argparse.ArgumentParser(prog="quantlab")
    sub = p.add_subparsers(dest="cmd", required=True)
    pr = sub.add_parser("run", help="run a synthetic experiment from a TOML config")
    pr.add_argument("config", type=Path)
    pr.add_argument("--experiments-dir", type=Path, default=Path("experiments"))
    pr.add_argument("--no-data", action="store_true", help="do not persist arrays (hashes only)")
    pr.add_argument("--official", action="store_true", help="require clean committed source")
    pv = sub.add_parser("verify", help="regenerate a run from its manifest and compare hashes")
    pv.add_argument("manifest", type=Path)
    a = p.parse_args(argv)

    if a.cmd == "run":
        res = run_from_file(
            a.config, a.experiments_dir, persist_data=not a.no_data, official=a.official
        )
        print(f"run_id: {res.manifest.run_id}")
        print(f"manifest: {res.run_dir / 'manifest.json'}")
        print("summary_statistics (descriptive only):")
        print(json.dumps(res.manifest.summary_statistics, indent=2))
        return 0

    rep = verify_run(a.manifest)
    for name, ok in rep.checks.items():
        print(f"[{'PASS' if ok else 'FAIL'}] {name}")
    for w in rep.warnings:
        print(f"[WARN] {w}")
    print("VERIFIED" if rep.ok else "VERIFICATION FAILED")
    return 0 if rep.ok else 1


if __name__ == "__main__":
    sys.exit(main())
