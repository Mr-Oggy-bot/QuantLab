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
class PartitionBoundary:
    role: PartitionRole
    plan: PartitionPlan | None
    clock: str
    first: int
    last: int
    observable_rows: frozenset[str]

    def require_disjoint(self, later: "PartitionBoundary") -> None:
        if self.plan != later.plan or self.clock != later.clock:
            raise ValueError("research partitions have incompatible plans or clocks")
        if self.plan is not None or self.clock == "utc_microseconds":
            if self.last >= later.first:
                raise ValueError("research partition time ranges overlap or are out of order")
        elif not self.observable_rows.isdisjoint(later.observable_rows):
            raise ValueError("research partitions contain overlapping observable rows")
