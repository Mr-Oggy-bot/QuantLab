"""Availability-filtered observations with a fixed research decision cutoff."""

from collections import defaultdict
from collections.abc import Iterable
from datetime import datetime

from quantlab.data.records import (
    ActionCoverage,
    CorporateAction,
    FinancialRecord,
    InstrumentMetadata,
    PriceBar,
    TotalReturn,
    TradingSession,
    UniverseMembership,
    utc,
)


class Unavailable(ValueError):
    """The requested input is missing from the eligible information set."""


class TemporalIndex:
    def __init__(self, records: Iterable[FinancialRecord]):
        series = defaultdict(list)
        versions = set()
        for record in records:
            key = (record.kind, record.series, record.dimension)
            reference = (
                None
                if isinstance(record, (CorporateAction, TradingSession))
                else record.clock.observation
            )
            version = (*key, reference, record.clock.availability)
            if version in versions:
                raise ValueError("duplicate or conflicting observation version")
            versions.add(version)
            series[key].append(record)
        self._series = {
            key: tuple(
                sorted(rows, key=lambda row: (row.clock.observation, row.clock.availability))
            )
            for key, rows in series.items()
        }

    def at(self, decision: datetime) -> "TemporalView":
        return TemporalView(self._series, decision)


class TemporalView:
    """Research API. No future rows, oracle state or mutable decision parameter."""

    def __init__(self, series, decision: datetime):
        self._decision = utc(decision)
        self._series = series

    @property
    def decision(self) -> datetime:
        return self._decision

    def history(
        self, kind: str, series: str, dimension: str = "", *, end: datetime | None = None
    ) -> tuple[FinancialRecord, ...]:
        """One known vintage per reference observation, in observation order."""
        end = self.decision if end is None else utc(end)
        if end > self.decision:
            raise Unavailable("requested observation is beyond the decision")
        known = {}
        for row in self._series.get((kind, series, dimension), ()):
            if row.clock.observation > end:
                break
            if row.clock.availability <= self.decision:
                known[row.clock.observation] = row
        return tuple(known.values())

    def require(
        self, kind: str, series: str, observation: datetime, dimension: str = ""
    ) -> FinancialRecord:
        """Request a specific reference instant without falling back to a prior row."""
        observation = utc(observation)
        rows = self.history(kind, series, dimension, end=observation)
        if not rows or rows[-1].clock.observation != observation:
            raise Unavailable("requested observation is missing or unavailable at the decision")
        return rows[-1]

    def _effective(self, kind: str, series: str, dimension: str) -> FinancialRecord | None:
        eligible = [
            row
            for row in self.history(kind, series, dimension)
            if row.clock.effective is not None and row.clock.effective <= self.decision
        ]
        return max(
            eligible,
            key=lambda row: (row.clock.effective, row.clock.availability, row.clock.observation),
            default=None,
        )

    def universe(self, universe: str) -> tuple[UniverseMembership, ...]:
        dimensions = sorted(key[2] for key in self._series if key[:2] == ("membership", universe))
        states = (self._effective("membership", universe, key) for key in dimensions)
        return tuple(row for row in states if isinstance(row, UniverseMembership))

    def instrument(self, series: str) -> InstrumentMetadata:
        row = self._effective("instrument", series, "")
        if not isinstance(row, InstrumentMetadata):
            raise Unavailable("instrument metadata unavailable at decision")
        return row

    def session(self, venue: str, session_id: str) -> TradingSession:
        """Return the known schedule, including an announced future opening or cancellation."""
        rows = self.history("session", venue, session_id)
        row = max(rows, key=lambda item: item.clock.availability, default=None)
        if not isinstance(row, TradingSession):
            raise Unavailable("session schedule unavailable at decision")
        return row

    def actions(
        self, instrument: str, start: datetime, end: datetime
    ) -> tuple[CorporateAction, ...]:
        start, end = utc(start), utc(end)
        if start >= end or end > self.decision:
            raise Unavailable("corporate action interval unavailable at decision")
        actions = []
        for kind, series, action_id in self._series:
            if (kind, series) != ("action", instrument):
                continue
            rows = self.history(kind, series, action_id)
            latest = max(rows, key=lambda row: row.clock.availability, default=None)
            if isinstance(latest, CorporateAction) and start < latest.clock.effective <= end:
                actions.append(latest)
        return tuple(sorted(actions, key=lambda row: (row.clock.effective, row.action_id)))


def realized_return(
    previous: PriceBar, current: PriceBar, view: TemporalView
) -> tuple[float, tuple[FinancialRecord, ...]]:
    """Close-to-close split and cash return in a single currency, without reinvestment."""
    start, end = previous.clock.observation, current.clock.observation
    if (previous.series, previous.currency, previous.venue) != (
        current.series,
        current.currency,
        current.venue,
    ) or current.preceding_close != start:
        raise ValueError("return requires consecutive raw bars of the same instrument and currency")
    for bar in (previous, current):
        if view.require("bar", bar.series, bar.clock.observation) != bar:
            raise Unavailable("price bar version is unavailable at the decision")
    coverage = [
        row
        for row in view.history("action_coverage", current.series)
        if isinstance(row, ActionCoverage) and row.start <= start and row.clock.observation >= end
    ]
    if not coverage:
        raise Unavailable("corporate action coverage is unavailable for the return interval")
    shares, cash = 1.0, 0.0
    actions = view.actions(current.series, start, end)
    effective_dates = sorted({row.clock.effective for row in actions})
    for when in effective_dates:
        actions_today = [row for row in actions if row.clock.effective == when]
        for action in actions_today:
            if action.action == "cash_dividend":
                if action.currency != current.currency:
                    raise ValueError("currency conversion for dividends is unspecified")
                cash += shares * action.amount
        for action in actions_today:
            if action.action == "split":
                shares *= action.amount
    return (shares * current.close + cash) / previous.close - 1, (
        previous,
        current,
        coverage[0],
        *actions,
    )


def validate_label(label: TotalReturn, decision: datetime, training_cutoff: datetime) -> None:
    """Keep realized labels out of the feature view and enforce their training availability."""
    decision, training_cutoff = utc(decision), utc(training_cutoff)
    if label.start < decision:
        raise ValueError("label starts before decision")
    if label.clock.availability > training_cutoff:
        raise Unavailable("label is unavailable at the training cutoff")
