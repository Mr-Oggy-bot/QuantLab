"""Boundaries for observable research samples. This module has no holdout loader."""

from dataclasses import dataclass
from enum import StrEnum


class PartitionRole(StrEnum):
    DISCOVERY = "discovery"
    VALIDATION = "validation"
    ASSESSMENT = "assessment"


@dataclass(frozen=True, slots=True)
class PartitionPlan:
    identity: str
    horizon: int
    embargo: int
    dependence_horizon: int


@dataclass(frozen=True, slots=True)
class ObservationLineage:
    """Manifest-backed source coordinates carried through observable transformations."""

    source: str
    tape: str
    instruments: tuple[str, ...]
    timestamps: tuple[int, ...]

    def __post_init__(self):
        if (
            not self.source.strip()
            or not self.tape.strip()
            or type(self.instruments) is not tuple
            or not self.instruments
            or len(set(self.instruments)) != len(self.instruments)
            or any(type(name) is not str or not name.strip() for name in self.instruments)
            or type(self.timestamps) is not tuple
            or not self.timestamps
            or any(type(t) is not int for t in self.timestamps)
            or any(a >= b for a, b in zip(self.timestamps, self.timestamps[1:], strict=False))
        ):
            raise ValueError("observable lineage requires a source, tape, roster and ordered times")


@dataclass(frozen=True, slots=True)
class PartitionBoundary:
    role: PartitionRole
    plan: PartitionPlan | None
    clock: str
    first: int
    last: int
    observable_rows: frozenset[str]
    source: str
    tape: str | None
    instruments: tuple[str, ...]
    label_intervals_sha256: str
    label_events: frozenset[str]
    label_span: tuple[int, int] | None
    feature_context: int

    def require_disjoint(self, later: "PartitionBoundary") -> None:
        if self.plan != later.plan or self.clock != later.clock:
            raise ValueError("research partitions have incompatible plans or clocks")
        if not self.label_events.isdisjoint(later.label_events):
            raise ValueError("research partitions contain overlapping source label intervals")
        if (
            self.tape is not None
            and self.tape == later.tape
            and not set(self.instruments).isdisjoint(later.instruments)
            and self.label_span is not None
            and later.label_span is not None
            and max(self.label_span[0], later.label_span[0])
            < min(self.label_span[1], later.label_span[1])
        ):
            raise ValueError("research partitions contain overlapping source label intervals")
        if self.plan is not None or self.clock == "utc_microseconds":
            if self.last >= later.first:
                raise ValueError("research partition time ranges overlap or are out of order")
        elif not self.observable_rows.isdisjoint(later.observable_rows):
            raise ValueError("research partitions contain overlapping observable rows in labels")
