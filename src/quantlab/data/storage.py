"""Local content-addressed snapshots and validated point-in-time datasets."""

import hashlib
import json
import os
import tempfile
from collections import Counter, defaultdict
from itertools import pairwise
from pathlib import Path
from typing import Literal, Self
from urllib.parse import urlsplit

from pydantic import model_validator

from quantlab.data.records import (
    Contract,
    Digest,
    FinancialRecord,
    Instant,
    MacroObservation,
    Text,
)
from quantlab.data.temporal import TemporalIndex

MAX_OBJECT_BYTES = 32 * 1024**2
MAX_RECORDS = 50_000


def sha256(payload: bytes) -> str:
    return hashlib.sha256(payload).hexdigest()


def canonical(value: object) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def publish_once(path: Path, payload: bytes) -> None:
    """Publish atomically on a local hard-link-capable filesystem, without replacement."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(dir=path.parent)
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(payload)
            handle.flush()
            os.fsync(handle.fileno())
        os.link(temporary, path)
    finally:
        Path(temporary).unlink()


def read_bounded(path: Path) -> bytes:
    with path.open("rb") as handle:
        payload = handle.read(MAX_OBJECT_BYTES + 1)
    if len(payload) > MAX_OBJECT_BYTES:
        raise ValueError("object exceeds the local storage size limit")
    return payload


class RawSnapshot(Contract):
    source: Text
    resource: Text
    retrieved_at: Instant
    terms: Text
    payload_sha256: Digest

    @model_validator(mode="after")
    def safe_resource(self) -> Self:
        ref = urlsplit(self.resource)
        if ref.query or ref.fragment or ref.username is not None or ref.password is not None:
            raise ValueError("resource identifiers must exclude queries and credentials")
        return self


class QualityReport(Contract):
    rows: int
    missing: tuple[tuple[str, int], ...]
    irregular_intervals: tuple[tuple[str, int], ...]
    outside_bounds: tuple[tuple[str, int], ...]
    unit_changes: tuple[str, ...]


class QualityPolicy(Contract):
    missing: Literal["preserve", "reject"] = "preserve"
    expected_interval_seconds: int | None = None
    bounds: tuple[float, float] | None = None

    @model_validator(mode="after")
    def validate_policy(self) -> Self:
        if self.expected_interval_seconds is not None and self.expected_interval_seconds <= 0:
            raise ValueError("expected interval must be positive")
        if self.bounds is not None and self.bounds[0] > self.bounds[1]:
            raise ValueError("quality bounds must be ordered")
        return self


class DatasetManifest(Contract):
    schema_version: Literal[1] = 1
    name: Text
    partition: Literal["synthetic_ground_truth", "macro_snapshot"]
    transform: Text
    raw_parents: tuple[Digest, ...]
    records_sha256: Digest
    quality_policy: QualityPolicy
    quality: QualityReport


class Dataset(Contract):
    manifest: DatasetManifest
    records: tuple[FinancialRecord, ...]

    @model_validator(mode="after")
    def validate_partition(self) -> Self:
        if self.manifest.partition == "macro_snapshot" and any(
            row.kind not in {"treasury_yield", "macro"} for row in self.records
        ):
            raise ValueError(
                "macro snapshots can contain only macro observations and Treasury yields"
            )
        return self


def assess_quality(rows: tuple[FinancialRecord, ...], policy: QualityPolicy) -> QualityReport:
    missing, irregular, outliers = Counter(), Counter(), Counter()
    units, dates = defaultdict(set), defaultdict(set)
    for row in rows:
        name = "/".join((row.kind, row.series, row.dimension))
        dates[name].add(row.clock.observation)
        if isinstance(row, MacroObservation):
            units[name].add(row.units)
        if not hasattr(row, "value"):
            continue
        value = row.value
        if value is None:
            missing[name] += 1
        elif policy.bounds is not None and not policy.bounds[0] <= value <= policy.bounds[1]:
            outliers[name] += 1
    if missing and policy.missing == "reject":
        raise ValueError("quality policy rejects missing observations")
    if policy.expected_interval_seconds is not None:
        for name, observations in dates.items():
            ordered = sorted(observations)
            irregular[name] = sum(
                (right - left).total_seconds() != policy.expected_interval_seconds
                for left, right in pairwise(ordered)
            )
    return QualityReport(
        rows=len(rows),
        missing=tuple(sorted(missing.items())),
        irregular_intervals=tuple(sorted((k, v) for k, v in irregular.items() if v)),
        outside_bounds=tuple(sorted(outliers.items())),
        unit_changes=tuple(sorted(k for k, values in units.items() if len(values) > 1)),
    )


class DatasetStore:
    """Raw provider bytes and raw receipts are independent content-addressed objects."""

    def __init__(self, root: Path):
        self.root = Path(root)

    def _put(self, category: str, payload: bytes) -> str:
        if len(payload) > MAX_OBJECT_BYTES:
            raise ValueError("object exceeds the local storage size limit")
        digest = sha256(payload)
        path = self.root / category / digest
        try:
            publish_once(path, payload)
        except FileExistsError:
            if read_bounded(path) != payload:
                raise ValueError("existing immutable object failed verification") from None
        return digest

    def _get(self, category: str, digest: str) -> bytes:
        if len(digest) != 64 or any(c not in "0123456789abcdef" for c in digest):
            raise ValueError("invalid object digest")
        payload = read_bounded(self.root / category / digest)
        if sha256(payload) != digest:
            raise ValueError("immutable object hash mismatch")
        return payload

    def put_raw(self, payload: bytes, receipt: RawSnapshot) -> str:
        if receipt.payload_sha256 != sha256(payload):
            raise ValueError("raw payload disagrees with its receipt")
        self._put("raw", payload)
        return self._put("receipts", canonical(receipt.model_dump(mode="json")))

    def read_raw(self, receipt_id: str) -> tuple[RawSnapshot, bytes]:
        receipt = RawSnapshot.model_validate_json(self._get("receipts", receipt_id))
        return receipt, self._get("raw", receipt.payload_sha256)

    def _check_lineage(self, parents: tuple[str, ...], rows: tuple[FinancialRecord, ...]) -> None:
        raw_sources = set()
        for parent in parents:
            receipt, _ = self.read_raw(parent)
            raw_sources.add(
                (receipt.source, receipt.payload_sha256, receipt.terms, receipt.retrieved_at)
            )
        for row in rows:
            p = row.provenance
            if (p.source, p.raw_sha256, p.terms, row.clock.ingestion) not in raw_sources:
                raise ValueError("record lacks a matching raw parent receipt")

    def publish(
        self,
        *,
        name: str,
        partition: Literal["synthetic_ground_truth", "macro_snapshot"],
        transform: str,
        raw_parents: tuple[str, ...],
        rows: tuple[FinancialRecord, ...],
        policy: QualityPolicy | None = None,
    ) -> str:
        policy = policy if policy is not None else QualityPolicy()
        if len(rows) > MAX_RECORDS:
            raise ValueError("dataset row limit exceeded")
        self._check_lineage(raw_parents, rows)
        TemporalIndex(rows)
        rows = tuple(sorted(rows, key=lambda row: canonical(row.model_dump(mode="json"))))
        manifest = DatasetManifest(
            name=name,
            partition=partition,
            transform=transform,
            raw_parents=tuple(sorted(set(raw_parents))),
            records_sha256=sha256(canonical([row.model_dump(mode="json") for row in rows])),
            quality_policy=policy,
            quality=assess_quality(rows, policy),
        )
        dataset = Dataset(manifest=manifest, records=rows)
        return self._put("versions", canonical(dataset.model_dump(mode="json")))

    def read(self, version: str) -> Dataset:
        dataset = Dataset.model_validate_json(self._get("versions", version))
        self._check_lineage(dataset.manifest.raw_parents, dataset.records)
        if sha256(canonical([row.model_dump(mode="json") for row in dataset.records])) != (
            dataset.manifest.records_sha256
        ):
            raise ValueError("dataset rows disagree with the manifest hash")
        return dataset

    def index(self, version: str) -> TemporalIndex:
        return TemporalIndex(self.read(version).records)
