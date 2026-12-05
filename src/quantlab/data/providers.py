"""Replaceable parsers for approved local snapshots and synthetic API fixtures."""

import csv
import io
import json
import re
from datetime import date, datetime, time, timedelta
from typing import Protocol
from zoneinfo import ZoneInfo

from quantlab.data.records import (
    Clock,
    FinancialRecord,
    MacroObservation,
    Provenance,
    TreasuryYield,
)
from quantlab.data.storage import MAX_OBJECT_BYTES, MAX_RECORDS, RawSnapshot, sha256

TREASURY_TERMS = "us-treasury-par-yield-v1"
ALFRED_FIXTURE_TERMS = "quantlab-synthetic-v1"
_TENOR = re.compile(r"[1-9][0-9]*(?:\.[0-9]+)? (?:Mo|Yr)")


class SnapshotAdapter(Protocol):
    def parse(self, snapshot: RawSnapshot, payload: bytes) -> tuple[FinancialRecord, ...]: ...


def _check(snapshot: RawSnapshot, payload: bytes, source: str, terms: str) -> None:
    if (snapshot.source, snapshot.terms) != (source, terms):
        raise ValueError("unexpected provider or terms identifier")
    if len(payload) > MAX_OBJECT_BYTES or snapshot.payload_sha256 != sha256(payload):
        raise ValueError("snapshot payload failed size or digest verification")


def _day_end(day: date) -> datetime:
    return datetime.combine(day + timedelta(days=1), time.min, ZoneInfo("America/New_York"))


def _provenance(snapshot: RawSnapshot, locator: str) -> Provenance:
    return Provenance(
        source=snapshot.source,
        raw_sha256=snapshot.payload_sha256,
        terms=snapshot.terms,
        locator=locator,
    )


class TreasuryCSV:
    """Daily par curve CSV. Availability is the snapshot receipt time."""

    def parse(self, snapshot: RawSnapshot, payload: bytes) -> tuple[TreasuryYield, ...]:
        _check(snapshot, payload, "us_treasury", TREASURY_TERMS)
        reader = csv.DictReader(io.StringIO(payload.decode("utf-8-sig"), newline=""))
        fields = reader.fieldnames or []
        if not fields or fields[0] != "Date" or len(fields) != len(set(fields)):
            raise ValueError("invalid Treasury CSV header")
        tenors = fields[1:]
        if not tenors or any(not _TENOR.fullmatch(field) for field in tenors):
            raise ValueError("unknown Treasury tenor column")
        rows = []
        dates = set()
        for row in reader:
            if len(rows) + len(tenors) > MAX_RECORDS:
                raise ValueError("Treasury row limit exceeded")
            if None in row or None in row.values():
                raise ValueError("irregular Treasury CSV row")
            if not re.fullmatch(r"[0-9]{2}/[0-9]{2}/[0-9]{4}", row["Date"]):
                raise ValueError("unexpected Treasury date format")
            day = datetime.strptime(row["Date"], "%m/%d/%Y").date()
            if day in dates:
                raise ValueError("duplicate Treasury source date")
            dates.add(day)
            observation = datetime.combine(day, time.min, ZoneInfo("America/New_York"))
            for field in tenors:
                value = row[field].strip()
                rows.append(
                    TreasuryYield(
                        series="daily_par_yield",
                        tenor=field,
                        value=None if value in ("", "N/A") else float(value),
                        clock=Clock(
                            observation=observation,
                            availability=snapshot.retrieved_at,
                            ingestion=snapshot.retrieved_at,
                        ),
                        provenance=_provenance(snapshot, f"{day.isoformat()}/{field}"),
                    )
                )
        return tuple(rows)


class AlfredVintageFixture:
    """Offline synthetic FRED JSON shape, ordered by real-time interval start per date."""

    def __init__(self, series: str, units: str):
        self.series = series
        self.units = units

    def parse(self, snapshot: RawSnapshot, payload: bytes) -> tuple[MacroObservation, ...]:
        _check(snapshot, payload, "synthetic_alfred", ALFRED_FIXTURE_TERMS)
        decoded = json.loads(payload)
        if decoded.get("output_type") != 1 or decoded.get("offset") != 0:
            raise ValueError("expected a complete output_type=1 vintage response")
        observations = decoded["observations"]
        if decoded.get("count") != len(observations):
            raise ValueError("incomplete vintage response")
        if len(observations) > MAX_RECORDS:
            raise ValueError("ALFRED row limit exceeded")
        intervals = []
        for item in observations:
            day = date.fromisoformat(item["date"])
            vintage = date.fromisoformat(item["realtime_start"])
            end = date.fromisoformat(item["realtime_end"])
            if day > vintage or vintage > end:
                raise ValueError("invalid ALFRED vintage interval")
            value = item["value"]
            if not isinstance(value, str):
                raise ValueError("unexpected ALFRED observation encoding")
            intervals.append((day, vintage, end, value))
        rows = []
        last_end = {}
        for day, vintage, end, value in sorted(intervals):
            revised = day in last_end
            if revised and (vintage - last_end[day]).days != 1:
                raise ValueError("ALFRED vintage intervals must be adjacent without overlap")
            last_end[day] = end
            available = _day_end(vintage)
            rows.append(
                MacroObservation(
                    series=self.series,
                    units=self.units,
                    vintage="revised" if revised else "earliest_archived",
                    value=None if value == "." else float(value),
                    clock=Clock(
                        observation=_day_end(day),
                        availability=available,
                        revision=available if revised else None,
                        ingestion=snapshot.retrieved_at,
                    ),
                    provenance=_provenance(snapshot, f"{day.isoformat()}/{vintage.isoformat()}"),
                )
            )
        retrieved_day = snapshot.retrieved_at.astimezone(ZoneInfo("America/New_York")).date()
        if any(end < retrieved_day for end in last_end.values()):
            raise ValueError("ALFRED vintage history is truncated before the snapshot date")
        return tuple(rows)
