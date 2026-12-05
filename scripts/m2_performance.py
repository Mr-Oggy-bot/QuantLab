"""Measure local PIT storage and lookup on a deterministic synthetic workload."""

import json
import tempfile
import time
import tracemalloc
from datetime import UTC, datetime, timedelta
from pathlib import Path

from quantlab.data.records import Clock, MacroObservation, Provenance
from quantlab.data.storage import DatasetStore, RawSnapshot, canonical, sha256


def main():
    tracemalloc.start()
    width, height, requests = 20, 500, 1_000
    start = datetime(2000, 1, 1, tzinfo=UTC)
    dates = [start + timedelta(days=i) for i in range(height + 4)]
    payload = canonical({"series": width, "observations_per_series": height, "delay_days": 2})
    digest = sha256(payload)
    receipt = RawSnapshot(
        source="synthetic_benchmark",
        resource="fixed-macro-workload",
        retrieved_at=dates[-1],
        terms="quantlab-synthetic-v1",
        payload_sha256=digest,
    )
    with tempfile.TemporaryDirectory(prefix="quantlab-m2-performance-") as folder:
        start_time = time.perf_counter()
        rows = tuple(
            MacroObservation(
                series=str(series),
                units="index",
                vintage="original",
                value=i,
                provenance=Provenance(
                    source=receipt.source,
                    raw_sha256=digest,
                    locator=f"{series}/{i}",
                    terms=receipt.terms,
                ),
                clock=Clock(
                    observation=dates[i],
                    publication=dates[i + 2],
                    availability=dates[i + 2],
                    ingestion=dates[-1],
                ),
            )
            for series in range(width)
            for i in range(height)
        )
        constructed = time.perf_counter()
        store = DatasetStore(Path(folder))
        parent = store.put_raw(payload, receipt)
        version = store.publish(
            name="synthetic_benchmark",
            partition="synthetic_ground_truth",
            raw_parents=(parent,),
            transform="m2_performance@1",
            rows=rows,
        )
        published = time.perf_counter()
        index = store.index(version)
        ready = time.perf_counter()
        for k in range(requests):
            item = k % height
            got = index.at(dates[item + 2]).require("macro", str(k % width), dates[item])
            if got.value != item:
                raise ValueError("lookup disagrees with fixture oracle")
        finished = time.perf_counter()
        _, peak = tracemalloc.get_traced_memory()
        print(
            json.dumps(
                {
                    "rows": len(rows),
                    "lookups": requests,
                    "fixture_seconds": constructed - start_time,
                    "publish_seconds": published - constructed,
                    "index_seconds": ready - published,
                    "lookup_seconds": finished - ready,
                    "python_peak_bytes": peak,
                    "version_bytes": (Path(folder) / "versions" / version).stat().st_size,
                    "version": version,
                },
                indent=2,
            )
        )
        print("M2 PERFORMANCE LOOKUPS VERIFIED")


if __name__ == "__main__":
    main()
