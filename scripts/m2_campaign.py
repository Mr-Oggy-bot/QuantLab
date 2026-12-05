"""Run the preregistered deterministic alignment comparison and append receipts."""

import itertools
import json
import math
import os
import platform
import subprocess
import time
import tomllib
import tracemalloc
from datetime import UTC, datetime, timedelta
from pathlib import Path
from statistics import fmean

from quantlab.data.records import Clock, MacroObservation, Provenance, TotalReturn
from quantlab.data.storage import DatasetStore, RawSnapshot, canonical, publish_once, sha256
from quantlab.data.temporal import validate_label

ROOT = Path(__file__).resolve().parents[1]
REGISTRATION = "campaigns/m2_alignment_v1/prereg.toml"


def append(path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("ab", buffering=0) as handle:
        for row in rows:
            handle.write(canonical(row) + b"\n")
        os.fsync(handle.fileno())


def fixture(design):
    start = datetime(2000, 1, 1, tzinfo=UTC)
    day = timedelta(days=1)
    received = start + 20 * day
    raw = canonical(design)
    raw_receipt = RawSnapshot(
        source="synthetic_alignment",
        resource="registered-design",
        retrieved_at=received,
        terms="quantlab-synthetic-v1",
        payload_sha256=sha256(raw),
    )
    decisions = []
    labels = {}
    macro = []
    entries = zip(design["return_sign"], design["original"], design["benchmark"], strict=True)
    for offset, (label, original, benchmark) in enumerate(entries):
        decision = start + offset * day
        decisions.append(decision)
        realized = decision + day

        def provenance(field, offset=offset):
            return Provenance(
                source=raw_receipt.source,
                raw_sha256=raw_receipt.payload_sha256,
                terms=raw_receipt.terms,
                locator=f"{offset}/{field}",
            )

        for series, value, available, vintage in (
            ("candidate", original, decision, "original"),
            ("candidate", label, realized, "revised"),
            ("benchmark", benchmark, decision, "original"),
        ):
            macro.append(
                MacroObservation(
                    series=series,
                    units="sign",
                    value=value,
                    vintage=vintage,
                    clock=Clock(
                        observation=decision,
                        availability=available,
                        publication=available,
                        revision=available if vintage == "revised" else None,
                        ingestion=received,
                    ),
                    provenance=provenance(f"{series}/{vintage}"),
                )
            )
        labels[decision] = TotalReturn(
            series="synthetic_asset",
            basis="synthetic",
            start=decision,
            value=label * design["return_scale"],
            clock=Clock(observation=realized, availability=realized, ingestion=received),
            provenance=provenance("label"),
        )
    return raw_receipt, raw, decisions, labels, tuple(macro)


def statistic(signal, label):
    return abs(sum(x * y for x, y in zip(signal, label, strict=True)))


def assignment_distribution(signal):
    width = len(signal)
    return tuple(
        statistic(signal, tuple(1 if i in group else -1 for i in range(width)))
        for group in itertools.combinations(range(width), width // 2)
    )


def exact_p(observed, distribution):
    return sum(value >= observed for value in distribution) / len(distribution)


def measure(signal, labels, scale):
    products = [x * y for x, y in zip(signal, labels, strict=True)]
    if len(set(signal)) != 2 or sum(signal) != 0 or sum(labels) != 0:
        raise ValueError("paired comparison requires balanced binary signs")
    association = fmean(products)
    return {
        "pearson_ic": association,
        "ols_intercept": 0.0,
        "ols_slope": scale * association,
        "mean_signed_return": scale * association,
        "conditional_p": exact_p(abs(sum(products)), assignment_distribution(signal)),
    }


def evaluate(config, local):
    scale = config["design"]["return_scale"]
    receipt, raw, decisions, labels, macro = fixture(config["design"])
    parent = local.put_raw(raw, receipt)
    version = local.publish(
        name="paired_alignment",
        partition=config["partition"],
        transform="m2_alignment_v1",
        raw_parents=(parent,),
        rows=(*macro, *labels.values()),
    )
    index = local.index(version)
    pairs = {}
    for decision in decisions:
        label = labels[decision]
        validate_label(label, decision, receipt.retrieved_at)
        pairs[decision] = {
            "label": label.value / scale,
            "point_in_time": index.at(decision).require("macro", "candidate", decision).value,
            "naive": index.at(receipt.retrieved_at).require("macro", "candidate", decision).value,
            "benchmark": index.at(decision).require("macro", "benchmark", decision).value,
        }
    y = [row["label"] for row in pairs.values()]
    measurements = {}
    for mode in ("naive", "point_in_time", "benchmark"):
        measurements[mode] = measure([row[mode] for row in pairs.values()], y, scale)
    ranking = {
        mode: sorted((mode, "benchmark"), key=lambda k: -abs(measurements[k]["pearson_ic"]))
        for mode in ("naive", "point_in_time")
    }
    alpha = config["criteria"]["alpha"]
    original = config["design"]["original"]
    distribution = assignment_distribution(original)
    n = len(original) // 2
    oracle = sorted(
        score for k in range(n + 1) for score in [abs(4 * k - 2 * n)] * math.comb(n, k) ** 2
    )
    rejects = sum(exact_p(value, distribution) <= alpha for value in distribution)
    oracle_rejects = sum(exact_p(value, oracle) <= alpha for value in oracle)
    extreme_rejects = sum(
        exact_p(statistic(original, candidate), distribution) <= alpha
        for candidate in (original, [-x for x in original])
    )
    passed = (
        measurements["point_in_time"]["pearson_ic"] == 0
        and measurements["naive"]["pearson_ic"] == 1
        and ranking
        == {"naive": ["naive", "benchmark"], "point_in_time": ["benchmark", "point_in_time"]}
        and sorted(distribution) == oracle
        and rejects == oracle_rejects
        and rejects / len(distribution) <= alpha
        and extreme_rejects == 2
    )
    return {
        "dataset_version": version,
        "raw_receipt": parent,
        "measurements": measurements,
        "rankings": ranking,
        "null_assignments": len(distribution),
        "null_rejections": rejects,
        "extreme_alternative_rejections": extreme_rejects,
        "extreme_alternatives": 2,
        "oracle_matches": sorted(distribution) == oracle,
        "passed": passed,
    }


def main():
    reg_bytes = (ROOT / REGISTRATION).read_bytes()
    config = tomllib.loads(reg_bytes.decode())
    commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    registered = subprocess.check_output(["git", "show", f"{commit}:{REGISTRATION}"], cwd=ROOT)
    if reg_bytes.replace(b"\r\n", b"\n") != registered:
        raise ValueError("registration differs from the committed design")
    if subprocess.check_output(["git", "status", "--porcelain"], cwd=ROOT):
        raise ValueError("run the campaign with a clean committed analysis checkout")
    time_started = datetime.now(UTC)
    run_id = time_started.strftime("%Y%m%dT%H%M%S%fZ_m2_alignment_v1")
    ledger = ROOT / "experiments/codex_m2/ledger.jsonl"
    out = ROOT / "experiments/codex_m2" / run_id
    prereg = {
        "run_id": run_id,
        "commit": commit,
        "registration_sha256": sha256(registered),
        "partition": config["partition"],
        "registered_at": time_started.isoformat(),
    }
    publish_once(out / "registration.json", canonical(prereg) + b"\n")
    append(ledger, [{**prereg, "event": "registered"}])
    start = time.perf_counter()
    tracemalloc.start()
    try:
        results = evaluate(config, DatasetStore(ROOT / "datasets/cache/codex_m2"))
    except Exception as exc:
        append(ledger, [{"run_id": run_id, "event": "failed", "error": type(exc).__name__}])
        raise
    elapsed = time.perf_counter() - start
    _, peak = tracemalloc.get_traced_memory()
    manifest = {
        **prereg,
        **results,
        "elapsed_seconds": elapsed,
        "python_peak_bytes": peak,
        "python": platform.python_version(),
        "command": "python scripts/m2_campaign.py",
    }
    manifest["passed"] &= elapsed <= config["budget_seconds"]
    hypothesis_rows = [
        {
            "run_id": run_id,
            "event": "evaluated",
            "mode": mode,
            "partition": config["partition"],
            "statistics": stats,
            "rejects": stats["conditional_p"] <= config["criteria"]["alpha"],
            "inference_eligible": mode != "naive",
        }
        for mode, stats in manifest["measurements"].items()
    ]
    append(ledger, hypothesis_rows)
    publish_once(out / "manifest.json", canonical(manifest) + b"\n")
    append(
        ledger,
        [
            {
                "run_id": run_id,
                "event": "completed",
                "passed": manifest["passed"],
                "manifest_sha256": sha256((out / "manifest.json").read_bytes()),
            }
        ],
    )
    print(json.dumps(manifest, indent=2))
    print("M2 ALIGNMENT PILOT ACCEPTED" if manifest["passed"] else "M2 ALIGNMENT PILOT FAILED")
    return 0 if manifest["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
