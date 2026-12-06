"""Observable discovery input from M1 arrays or synthetic M2 dataset versions."""

from dataclasses import asdict, dataclass
from datetime import datetime
from types import MappingProxyType

import numpy as np

from quantlab.data.features import Freshness, source_freshness
from quantlab.data.records import utc
from quantlab.data.storage import DatasetStore, canonical, sha256
from quantlab.data.temporal import TemporalIndex, Unavailable
from quantlab.discovery.language import ValueType
from quantlab.discovery.partitions import (
    ObservationLineage,
    PartitionBoundary,
    PartitionPlan,
    PartitionRole,
)
from quantlab.observations import Observations, immutable_array

MAX_CELLS = 200_000
MAX_INPUTS = 24
MISSING_REFERENCE = np.iinfo(np.int64).min
_OBSERVABLE_BUILD = object()


@dataclass(frozen=True, slots=True)
class Field:
    spec: ValueType
    values: np.ndarray
    references: np.ndarray | None = None
    availability: np.ndarray | None = None
    freshness: Freshness | None = None


@dataclass(frozen=True, slots=True)
class M2Input:
    name: str
    kind: str
    series: tuple[str, ...]
    spec: ValueType
    dimension: str = ""
    freshness: Freshness | None = None


def _check_size(rows, instruments, fields):
    if not 1 <= rows * instruments <= MAX_CELLS or not 1 <= fields <= MAX_INPUTS:
        raise ValueError("observable panel exceeds bounded discovery dimensions")


class MarketData:
    __slots__ = (
        "_eligible_identity",
        "_fields",
        "_identity",
        "_instruments",
        "_labels",
        "_lineage",
        "_origins",
        "_owned_start",
        "_partition",
        "_plan",
        "_source",
    )

    def __init__(
        self,
        instruments,
        origins,
        fields,
        source,
        *,
        labels=None,
        partition=PartitionRole.DISCOVERY,
        plan=None,
        lineage=None,
        owned_start=0,
        _permit=None,
    ):
        if _permit is not _OBSERVABLE_BUILD:
            raise TypeError("use a registered observable data adapter")
        rows, width = len(origins), len(instruments)
        _check_size(rows, width, len(fields))
        self._instruments = tuple(instruments)
        self._origins = immutable_array(np.asarray(origins, dtype=np.int64))
        self._fields = MappingProxyType(fields.copy())
        self._labels = labels
        self._lineage = lineage
        self._partition = PartitionRole(partition)
        self._plan = plan
        self._owned_start = owned_start
        self._source = source
        receipts = {}
        for name, field in fields.items():
            receipts[name] = [
                field.spec.dimension,
                field.spec.axis,
                sha256(field.values.tobytes()),
                None if field.references is None else sha256(field.references.tobytes()),
                None if field.availability is None else sha256(field.availability.tobytes()),
                _freshness_receipt(field.freshness),
            ]
        identity = [self._instruments, self._origins.tolist(), source, receipts]
        if labels is not None:
            identity.append([sha256(a.tobytes()) for a in labels])
        self._eligible_identity = sha256(canonical([*identity[:2], *identity[3:]]))
        if lineage is not None or owned_start:
            identity.append([None if lineage is None else asdict(lineage), owned_start])
        self._identity = sha256(canonical(identity))

    @classmethod
    def from_observations(
        cls,
        data: Observations,
        *,
        partition=PartitionRole.DISCOVERY,
        lineage: ObservationLineage | None = None,
        signal_names: tuple[str, ...] | None = None,
    ):
        if type(data) is not Observations:
            raise TypeError("discovery requires the observable-only M1 contract")
        rows, width = data.returns.shape
        _check_size(rows, width, data.signals.shape[2] + 1)
        times = np.arange(rows, dtype=np.int64)
        if not (
            np.array_equal(times, data.return_available)
            and np.array_equal(times, data.signal_available)
        ):
            raise ValueError("synthetic availability differs from its declared origin")
        if not np.isfinite(data.returns).all() or not np.isfinite(data.signals).all():
            raise ValueError("synthetic observable fields must be finite")
        if lineage is not None and (
            type(lineage) is not ObservationLineage
            or len(lineage.instruments) != width
            or len(lineage.timestamps) != rows
        ):
            raise ValueError("observable lineage dimensions differ from the panel")
        names = (
            signal_names
            if signal_names is not None
            else tuple(f"signal{i}" for i in range(data.signals.shape[2]))
        )
        if (
            type(names) is not tuple
            or len(names) != data.signals.shape[2]
            or any(
                type(name) is not str or not 1 <= len(name) <= 64 or name == "return"
                for name in names
            )
            or len(set(names)) != len(names)
        ):
            raise ValueError("signal names must uniquely describe the observable predictor columns")

        def field(spec, values):
            return Field(spec, immutable_array(np.asarray(values, dtype=float)))

        fields = {"return": field(ValueType("excess", "panel"), data.returns)}
        for i, name in enumerate(names):
            fields[name] = field(ValueType("score", "panel"), data.signals[:, :, i])
        return cls(
            lineage.instruments if lineage else tuple(f"asset{i}" for i in range(width)),
            times,
            fields,
            "M1 synchronous observables",
            partition=partition,
            lineage=lineage,
            _permit=_OBSERVABLE_BUILD,
        )

    @classmethod
    def from_m2(
        cls,
        store: DatasetStore,
        version: str,
        dates: tuple[datetime, ...],
        instruments: tuple[str, ...],
        sources: tuple[M2Input, ...],
        *,
        as_of_labels: bool = False,
    ):
        if type(store) is not DatasetStore:
            raise TypeError("discovery accepts only the M2 version store")
        _check_size(len(dates), len(instruments), len(sources))
        if len(set(instruments)) != len(instruments) or not all(instruments):
            raise ValueError("instrument identifiers must be nonempty and unique")
        dates = tuple(utc(day) for day in dates)
        if tuple(sorted(set(dates))) != dates:
            raise ValueError("calendar decisions must be unique and increasing")
        dataset = store.read(version)
        if dataset.manifest.partition != "synthetic_ground_truth":
            raise PermissionError("M5 discovery currently admits only synthetic M2 datasets")
        index = TemporalIndex(dataset.records)
        positions = {day: i for i, day in enumerate(dates)}
        values = {}
        for source in sources:
            spec = source.spec
            freshness = source.freshness or source_freshness(source.kind)
            if freshness.expected_reference is not None and len(dates) != 1:
                raise ValueError("a fixed expected reference requires a single decision date")
            expected = {
                "bar": ("price", "panel"),
                "return": ("return", "panel"),
                "treasury_yield": ("yield", "shared"),
                "macro": ("score", "shared"),
            }
            if source.kind == "macro" and spec.axis == "panel" and as_of_labels:
                expected["macro"] = ("score", "panel")
            if (
                source.kind not in expected
                or (spec.unit, spec.axis) != expected[source.kind]
                or len(source.series) != (len(instruments) if spec.axis == "panel" else 1)
                or source.name in values
                or (source.name == "return" and source.kind != "return")
            ):
                raise ValueError("invalid M2 observable binding")
            if spec.axis == "panel" and source.kind != "macro" and source.series != instruments:
                raise ValueError("panel source series must match instrument order")
            if (
                source.kind == "macro"
                and spec.axis == "panel"
                and source.series
                != tuple(f"{instrument}:{source.name}" for instrument in instruments)
            ):
                raise ValueError("panel signal source must be keyed by stable instrument identity")
            if source.kind == "macro" and source.dimension not in {
                "index",
                "sign",
                "score",
                "dimensionless",
            }:
                raise ValueError(
                    "shared macro score inputs require an explicitly dimensionless unit"
                )
            matrix = np.full((len(dates), len(source.series)), np.nan)
            refs = np.full(matrix.shape, MISSING_REFERENCE, dtype=np.int64)
            publication = np.full(matrix.shape, MISSING_REFERENCE, dtype=np.int64)
            for i, day in enumerate(dates):
                view = index.at(day)
                for j, series in enumerate(source.series):
                    if spec.axis == "panel" and freshness.mode == "exact":
                        reference_time = freshness.expected_reference or day
                        try:
                            row = view.require(source.kind, series, reference_time)
                        except Unavailable:
                            continue
                        if row.clock.observation != reference_time:
                            raise ValueError("panel values require an exact same-origin reference")
                    else:
                        dimension = source.dimension if source.kind == "treasury_yield" else ""
                        history = view.history(source.kind, series, dimension)
                        if not history:
                            continue
                        row = history[-1]
                    try:
                        freshness.require(row.clock.observation, day)
                    except Unavailable:
                        continue
                    if source.kind == "bar" and row.currency != spec.currency:
                        raise ValueError("price currency differs from the declared type")
                    if source.kind == "macro" and row.units != source.dimension:
                        raise ValueError("macro unit change violates the score binding")
                    if source.kind == "return":
                        reference = positions.get(row.clock.observation)
                        if reference is None or (
                            reference > 0 and row.start != dates[reference - 1]
                        ):
                            raise ValueError("return interval must start at the preceding decision")
                        if row.basis != "synthetic":
                            raise ValueError("synthetic discovery requires synthetic return basis")
                    value = row.close if source.kind == "bar" else row.value
                    if value is not None:
                        matrix[i, j] = value
                        refs[i, j] = _micros(row.clock.observation)
                        publication[i, j] = _micros(row.clock.availability)
            values[source.name] = Field(
                spec,
                immutable_array(matrix),
                immutable_array(refs),
                immutable_array(publication),
                freshness,
            )
        labels = _m2_labels(dataset.records, dates, instruments) if as_of_labels else None
        if as_of_labels and "return" not in values:
            raise ValueError("point-in-time training requires an independent return binding")
        origins = tuple(_micros(t) for t in dates)
        return cls(
            instruments,
            origins,
            values,
            f"M2:{version}",
            labels=labels,
            lineage=ObservationLineage(
                "M2 content-addressed dataset", version, tuple(instruments), origins
            ),
            _permit=_OBSERVABLE_BUILD,
        )

    @property
    def instruments(self):
        return self._instruments

    @property
    def origins(self):
        return self._origins

    @property
    def identity(self):
        return self._identity

    @property
    def eligible_identity(self):
        """Fingerprint the exact available input cohort, independent of unused source suffixes."""
        return self._eligible_identity

    @property
    def partition(self) -> PartitionRole:
        return self._partition

    def partition_boundary(self, horizon=1, *, start=0) -> PartitionBoundary:
        if type(horizon) is not int or horizon < 1 or type(start) is not int or start < 0:
            raise ValueError("invalid prediction interval for the partition boundary")
        clock = "utc_microseconds" if self._source.startswith("M2:") else "ordinal"
        first = max(start, self._owned_start)
        _, label_index = self._matched_indices(horizon, start)
        coordinates = self._lineage.timestamps if self._lineage else self.origins.tolist()
        intervals = tuple((int(coordinates[i - 1]), int(coordinates[i])) for i in label_index)
        tape = self._lineage.tape if self._lineage else None
        source = self._lineage.source if self._lineage else self._source
        labels = self._labels[0] if self._labels is not None else self._fields.get("return")
        if isinstance(labels, Field):
            labels = labels.values
        rows = frozenset()
        if labels is not None and clock == "ordinal" and self._plan is None:
            values = np.sort(labels[label_index], axis=1).astype("<f8", copy=False)
            values[values == 0] = 0.0
            rows = frozenset(sha256(row.tobytes()) for row in values)
        events = frozenset()
        if tape is not None and clock == "ordinal" and self._plan is None:
            events = frozenset(
                sha256(canonical((tape, instrument, left, right)))
                for left, right in intervals
                for instrument in self.instruments
            )
        return PartitionBoundary(
            self.partition,
            self._plan,
            clock,
            int(self.origins[min(first, len(self.origins) - 1)]),
            int(self.origins[-1]),
            rows,
            source,
            tape,
            self.instruments,
            sha256(canonical(intervals)),
            events,
            (intervals[0][0], intervals[-1][1]) if intervals else None,
            self._owned_start,
        )

    @property
    def information_set(self):
        info = {
            "source": self._source,
            "first_origin": int(self.origins[0]),
            "last_origin": int(self.origins[-1]),
            "instruments": self.instruments,
            "inputs": tuple(sorted(self._fields)),
            "partition": "synthetic_ground_truth",
            "research_role": self.partition.value,
            "partition_plan": None if self._plan is None else asdict(self._plan),
        }
        if self._labels is not None:
            info["labels"] = "first-release returns published by cutoff"
        if self._lineage is not None:
            info["observation_lineage"] = {
                "source": self._lineage.source,
                "tape": self._lineage.tape,
                "timestamps_sha256": sha256(canonical(self._lineage.timestamps)),
            }
        if self._owned_start:
            info["feature_context_rows"] = self._owned_start
        if any(field.freshness is not None for field in self._fields.values()):
            info["feature_freshness"] = {
                name: _freshness_receipt(field.freshness) for name, field in self._fields.items()
            }
        return info

    @property
    def schema(self):
        return {name: field.spec for name, field in self._fields.items()}

    def field(self, name):
        return self._fields[name]

    def prefix(self, count):
        if type(count) is not int or not 1 <= count <= len(self.origins):
            raise ValueError("invalid chronological prefix")
        if count <= self._owned_start:
            raise ValueError("prefix cannot consist solely of historical feature context")
        return self._subset(0, count, self.partition, self._plan, owned_start=self._owned_start)

    def _subset(self, start, stop, partition, plan, *, owned_start=0):
        subset = slice(start, stop)
        fields = {
            name: Field(
                f.spec,
                immutable_array(f.values[subset]),
                None if f.references is None else immutable_array(f.references[subset]),
                None if f.availability is None else immutable_array(f.availability[subset]),
                f.freshness,
            )
            for name, f in self._fields.items()
        }
        labels = None
        if self._labels is not None:
            outcomes, availability = (array[subset] for array in self._labels)
            known = availability <= self.origins[stop - 1]
            labels = (
                immutable_array(np.where(known, outcomes, np.nan)),
                immutable_array(np.where(known, availability, np.iinfo(np.int64).max)),
            )
        return MarketData(
            self.instruments,
            self.origins[subset],
            fields,
            self._source,
            labels=labels,
            partition=partition,
            plan=plan,
            lineage=(
                None
                if self._lineage is None
                else ObservationLineage(
                    self._lineage.source,
                    self._lineage.tape,
                    self.instruments,
                    self._lineage.timestamps[subset],
                )
            ),
            owned_start=owned_start,
            _permit=_OBSERVABLE_BUILD,
        )

    def chronological_partitions(
        self,
        *,
        discovery_stop,
        validation_stop,
        horizon,
        embargo,
        dependence_horizon=0,
        feature_context=0,
    ):
        """Split an owned observable tape. Endpoint labels are confined to their own view."""
        args = (
            discovery_stop,
            validation_stop,
            horizon,
            embargo,
            dependence_horizon,
            feature_context,
        )
        if (
            self.partition != PartitionRole.DISCOVERY
            or self._plan is not None
            or any(type(value) is not int for value in args)
            or horizon < 1
            or dependence_horizon < 0
            or feature_context < 0
            or embargo < max(horizon, dependence_horizon)
        ):
            raise ValueError("partition embargo must cover the forecast and dependence horizons")
        ranges = (
            (0, discovery_stop),
            (discovery_stop + embargo, validation_stop),
            (validation_stop + embargo, len(self.origins)),
        )
        if any(stop - start <= horizon for start, stop in ranges):
            raise ValueError("each partition needs a complete prediction interval after embargo")
        source = self._lineage.tape if self._lineage else self._source
        returns = self.field("return").values[:discovery_stop]
        tape = sha256(np.sort(returns, axis=1).astype("<f8", copy=False).tobytes())
        identity = sha256(canonical([source, tape, self.origins.tolist(), args]))
        plan = PartitionPlan(identity, horizon, embargo, dependence_horizon)
        return tuple(
            self._subset(
                max(0, start - feature_context),
                stop,
                role,
                plan,
                owned_start=min(start, feature_context),
            )
            for (start, stop), role in zip(ranges, PartitionRole, strict=True)
        )

    def predictive_rows(self, horizon, *, start=0):
        if (
            type(horizon) is not int
            or horizon < 1
            or type(start) is not int
            or start < 0
            or max(start, self._owned_start) + horizon >= len(self.origins)
        ):
            raise ValueError("no admissible predictive rows for this horizon and origin range")
        if "return" not in self._fields:
            raise ValueError("dataset lacks a matched return label series")
        # Join by declared decision-grid positions. All labels end at their indexed decision.
        origin_index, label_index = self._matched_indices(horizon, start)
        values = self.field("return").values if self._labels is None else self._labels[0]
        return origin_index, values[label_index]

    def predictive_availability(self, horizon, *, start=0):
        if self._labels is None:
            raise ValueError("dataset does not record independent label availability")
        self.predictive_rows(horizon, start=start)  # Validate the declared horizon.
        _, label_index = self._matched_indices(horizon, start)
        return self._labels[1][label_index]

    def _matched_indices(self, horizon, start):
        origin_index = np.arange(max(start, self._owned_start), len(self.origins) - horizon)
        return origin_index, np.searchsorted(self.origins, self.origins[origin_index + horizon])


def _m2_labels(records, dates, instruments):
    lookup = {key: i for i, key in enumerate(dates)}
    columns = {key: i for i, key in enumerate(instruments)}
    outcomes = np.full((len(dates), len(instruments)), np.nan)
    availability = np.full(outcomes.shape, np.iinfo(np.int64).max, dtype=np.int64)
    for row in records:
        if (
            row.kind != "return"
            or row.series not in columns
            or row.clock.observation not in lookup
            or row.clock.availability > dates[-1]
            or row.clock.revision is not None
        ):
            continue
        i, j = lookup[row.clock.observation], columns[row.series]
        if i == 0:  # The anchor's origin precedes the decision grid.
            continue
        if row.basis != "synthetic" or row.start != dates[i - 1]:
            raise ValueError("label must span consecutive closes with synthetic return semantics")
        timestamp = _micros(row.clock.availability)
        if timestamp < availability[i, j]:
            outcomes[i, j], availability[i, j] = row.value, timestamp
    return immutable_array(outcomes), immutable_array(availability)


def _micros(value):
    return int(np.datetime64(value.replace(tzinfo=None), "us").astype(np.int64))


def _freshness_receipt(policy):
    if policy is None:
        return None
    receipt = [policy.mode, None if policy.max_age is None else policy.max_age.total_seconds()]
    if policy.expected_reference is not None:
        receipt.append(policy.expected_reference.isoformat())
    return receipt
