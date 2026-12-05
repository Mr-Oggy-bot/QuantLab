"""Run the preregistered Phantom Alpha pilot (configs/m3_phantom_alpha.json).

Usage: python scripts/m3_phantom_alpha.py [--replications R] [--tag TAG]

The default replication count is the preregistered one. A smaller --replications run
is a *smoke* run: it is still manifested and ledgered, classified "smoke", and cannot
support or contradict any hypothesis. Results are never deleted; failures are recorded.
"""

import os

for _name in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[_name] = "1"

import argparse  # noqa: E402
import hashlib  # noqa: E402
import json  # noqa: E402
import sys  # noqa: E402
import time  # noqa: E402
import tracemalloc  # noqa: E402
from pathlib import Path  # noqa: E402

from quantlab.backtest import ENGINE_VERSION  # noqa: E402
from quantlab.evaluation.phantom_alpha import analyse, run_seed  # noqa: E402
from quantlab.reproducibility.config import canonical_json  # noqa: E402
from quantlab.reproducibility.manifest import environment_snapshot, git_state, utc_now  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--replications", type=int, default=None)
    ap.add_argument("--tag", default="")
    args = ap.parse_args()
    spec = json.loads((ROOT / "configs/m3_phantom_alpha.json").read_text(encoding="utf-8"))
    spec_sha = hashlib.sha256(canonical_json(spec).encode()).hexdigest()
    reps = args.replications or spec["replications"]
    official = reps == spec["replications"]
    run_id = (
        utc_now().strftime("%Y%m%dT%H%M%S%fZ")
        + "_"
        + spec["preregistration_id"]
        + ("" if official else "_smoke")
        + (f"_{args.tag}" if args.tag else "")
    )
    provenance = git_state(ROOT)  # checked BEFORE anything is written to the repository
    if official and (provenance["dirty"] or not provenance["commit"]):
        raise SystemExit("preregistered run requires a clean committed working tree")
    d = ROOT / "experiments" / run_id
    d.mkdir(exist_ok=False)
    ledger = ROOT / "experiments/ledger.jsonl"
    with ledger.open("a", encoding="utf-8") as f:
        f.write(
            canonical_json(
                dict(
                    event="phantom_alpha_started",
                    run_id=run_id,
                    preregistration_sha256=spec_sha,
                    commit=provenance["commit"],
                    replications=reps,
                    logged_utc=utc_now().isoformat(),
                )
            )
            + "\n"
        )
    start, cpu = time.perf_counter(), time.process_time()
    tracemalloc.start()
    records = []
    try:
        with (d / "backtests.jsonl").open("x", encoding="utf-8") as out:
            for rep in range(reps):
                if time.perf_counter() - start > spec["budget"]["max_wall_seconds"]:
                    raise TimeoutError("preregistered wall-clock budget exceeded")
                for rec in run_seed(spec, spec["seed_root"] + rep):
                    out.write(canonical_json(rec) + "\n")
                    records.append(rec)
                if rep % 20 == 0:
                    print(f"rep {rep} done, {time.perf_counter() - start:.0f}s", flush=True)
        if git_state(ROOT)["source_sha256"] != provenance["source_sha256"]:
            raise RuntimeError("source changed during the campaign")
        results = analyse(spec, records)
        _, peak = tracemalloc.get_traced_memory()
        manifest = dict(
            schema_version="campaign-1",
            run_id=run_id,
            status="completed",
            classification="exploratory" if official else "smoke",
            preregistration_sha256=spec_sha,
            configuration=spec,
            replications=reps,
            engine_version=ENGINE_VERSION,
            dataset_sha256=hashlib.sha256((d / "backtests.jsonl").read_bytes()).hexdigest(),
            git=provenance,
            environment=environment_snapshot(),
            results=results,
            wall_seconds=time.perf_counter() - start,
            cpu_seconds=time.process_time() - cpu,
            peak_traced_python_bytes=peak,
        )
        with (d / "manifest.json").open("x", encoding="utf-8") as f:
            json.dump(manifest, f, indent=2, allow_nan=True, default=str)
        with ledger.open("a", encoding="utf-8") as f:
            f.write(
                canonical_json(
                    dict(
                        event="phantom_alpha_completed",
                        run_id=run_id,
                        decisions={
                            p["hypothesis"]["id"]: p["decision"] for p in results["primary"]
                        },
                    )
                )
                + "\n"
            )
        print("RUN_ID:", run_id)
        for p in results["primary"]:
            print(p["hypothesis"]["id"], p["decision"], f"mean={p['mean']:.6g}", f"t={p['t']:.3g}")
        return 0
    except Exception as error:
        with (d / "failure.json").open("x", encoding="utf-8") as f:
            json.dump(dict(run_id=run_id, error=repr(error)), f)
        with ledger.open("a", encoding="utf-8") as f:
            f.write(
                canonical_json(dict(event="phantom_alpha_failed", run_id=run_id, error=repr(error)))
                + "\n"
            )
        raise


if __name__ == "__main__":
    sys.exit(main())
