"""Typed observable data contracts. All instants are normalized to UTC."""

from datetime import UTC, datetime
from typing import Annotated, Literal, Self
from zoneinfo import ZoneInfo

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, TypeAdapter, model_validator


def utc(value: datetime) -> datetime:
    if not isinstance(value, datetime) or value.utcoffset() is None:
        raise ValueError("an offset-aware timestamp is required")
    normalized = value.astimezone(UTC)
    if normalized.astimezone(value.tzinfo).replace(tzinfo=None) != value.replace(tzinfo=None):
        raise ValueError("timestamp does not exist in the supplied time zone")
    return normalized


def parse_local(text: str, zone: str) -> datetime:
    """Validate a provider's explicit offset against its named zone, including DST folds."""
    value = datetime.fromisoformat(text)
    normalized = utc(value)
    local = normalized.astimezone(ZoneInfo(zone))
    if local.replace(tzinfo=None) != value.replace(tzinfo=None):
        raise ValueError("timestamp offset disagrees with the declared time zone")
    return normalized


Instant = Annotated[datetime, AfterValidator(utc)]
Digest = Annotated[str, Field(pattern=r"^[a-f0-9]{64}$")]
Text = Annotated[str, Field(min_length=1)]
Currency = Annotated[str, Field(pattern=r"^[A-Z]{3}$")]
Positive = Annotated[float, Field(gt=0)]


class Contract(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True, allow_inf_nan=False)


class Provenance(Contract):
    source: Text
    raw_sha256: Digest
    locator: Text
    terms: Text


class Clock(Contract):
    observation: Instant
    availability: Instant
    ingestion: Instant
    event: Instant | None = None
    publication: Instant | None = None
    effective: Instant | None = None
    revision: Instant | None = None

    @model_validator(mode="after")
    def chronology(self) -> Self:
        if self.availability > self.ingestion:
            raise ValueError("availability follows ingestion")
        if self.publication is not None and self.publication > self.availability:
            raise ValueError("publication follows availability")
        if self.revision is not None:
            if not self.observation <= self.revision <= self.availability:
                raise ValueError("revision lies outside observation and availability")
            if self.publication is not None and self.revision > self.publication:
                raise ValueError("revision follows its publication")
        return self


class DecisionExecution(Contract):
    decision: Instant
    execution: Instant

    @model_validator(mode="after")
    def chronology(self) -> Self:
        if self.execution < self.decision:
            raise ValueError("execution precedes decision")
        return self


class Record(Contract):
    series: Text
    clock: Clock
    provenance: Provenance

    @model_validator(mode="after")
    def validate_observed(self) -> Self:
        clock = self.clock
        occurred = max(clock.observation, clock.event or clock.observation)
        if occurred > (clock.publication or clock.availability):
            raise ValueError("observed event follows its publication or availability")
        return self

    @property
    def dimension(self) -> str:
        return ""


class PriceBar(Record):
    kind: Literal["bar"] = "bar"
    start: Instant
    previous_close: Instant | None = None
    venue: Text
    currency: Currency
    open: Positive
    high: Positive
    low: Positive
    close: Positive
    volume: Annotated[float, Field(ge=0)] | None = None

    @model_validator(mode="after")
    def validate_bar(self) -> Self:
        if self.start >= self.clock.observation:
            raise ValueError("bar start must precede its end")
        if self.previous_close is not None and self.previous_close > self.start:
            raise ValueError("previous session close must be at or before bar start")
        if not self.low <= min(self.open, self.close) <= max(self.open, self.close) <= self.high:
            raise ValueError("inconsistent raw OHLC")
        return self

    @property
    def preceding_close(self) -> datetime:
        return self.previous_close if self.previous_close is not None else self.start


class TotalReturn(Record):
    kind: Literal["return"] = "return"
    start: Instant
    value: Annotated[float, Field(ge=-1)]
    basis: Literal["cash_and_splits", "provider_total_return", "synthetic"]

    @model_validator(mode="after")
    def validate_interval(self) -> Self:
        if self.start >= self.clock.observation:
            raise ValueError("return start must precede realization")
        return self


class EffectiveRecord(Record):
    @model_validator(mode="after")
    def require_effective(self) -> Self:
        if self.clock.effective is None:
            raise ValueError("effective timestamp is required")
        return self


class CorporateAction(EffectiveRecord):
    kind: Literal["action"] = "action"
    action_id: Text
    action: Literal["split", "cash_dividend"]
    amount: Annotated[float, Field(ge=0)]
    currency: Currency | None = None

    @property
    def dimension(self) -> str:
        return self.action_id

    @model_validator(mode="after")
    def validate_amount(self) -> Self:
        if self.action == "split" and (self.amount <= 0 or self.currency is not None):
            raise ValueError("a split requires a positive unitless share multiplier")
        if self.action == "cash_dividend" and self.currency is None:
            raise ValueError("a dividend requires a currency")
        return self


class ActionCoverage(Record):
    kind: Literal["action_coverage"] = "action_coverage"
    start: Instant

    @model_validator(mode="after")
    def interval(self) -> Self:
        if self.start >= self.clock.observation:
            raise ValueError("action coverage start must precede its end")
        return self


class TreasuryYield(Record):
    kind: Literal["treasury_yield"] = "treasury_yield"
    tenor: Text
    value: float | None

    @property
    def dimension(self) -> str:
        return self.tenor


class MacroObservation(Record):
    kind: Literal["macro"] = "macro"
    units: Text
    vintage: Literal["original", "revised", "earliest_archived", "snapshot"]
    value: float | None

    @model_validator(mode="after")
    def validate_vintage(self) -> Self:
        if (self.vintage == "revised") != (self.clock.revision is not None):
            raise ValueError("revision clock must match vintage classification")
        return self


class InstrumentMetadata(EffectiveRecord):
    kind: Literal["instrument"] = "instrument"
    currency: Currency
    venue: Text
    active: bool


class UniverseMembership(EffectiveRecord):
    kind: Literal["membership"] = "membership"
    instrument: Text
    member: bool

    @property
    def dimension(self) -> str:
        return self.instrument


class TradingSession(EffectiveRecord):
    kind: Literal["session"] = "session"
    session_id: Text
    calendar_version: Text
    opens: Instant
    closes: Instant
    cancelled: bool = False

    @property
    def dimension(self) -> str:
        return self.session_id

    @model_validator(mode="after")
    def validate_schedule(self) -> Self:
        if self.clock.effective != self.opens or self.opens >= self.closes:
            raise ValueError("invalid session interval or effective time")
        return self


class ExchangeCalendar(Record):
    kind: Literal["calendar"] = "calendar"
    version: Text
    zone: Text

    @model_validator(mode="after")
    def validate_zone(self) -> Self:
        try:
            ZoneInfo(self.zone)
        except KeyError as exc:
            raise ValueError("calendar zone is unavailable") from exc
        return self


FinancialRecord = Annotated[
    PriceBar
    | TotalReturn
    | CorporateAction
    | ActionCoverage
    | TreasuryYield
    | MacroObservation
    | InstrumentMetadata
    | UniverseMembership
    | TradingSession
    | ExchangeCalendar,
    Field(discriminator="kind"),
]
RECORDS = TypeAdapter(tuple[FinancialRecord, ...])
