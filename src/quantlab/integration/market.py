"""Reconstruct economic execution marks from a pinned M2 synthetic version."""

from dataclasses import dataclass
from datetime import datetime
from itertools import pairwise

import numpy as np

from quantlab.backtest.contracts import MarketPanel
from quantlab.data.records import ExchangeCalendar, PriceBar, TradingSession
from quantlab.data.storage import DatasetStore, canonical, sha256
from quantlab.data.temporal import TemporalIndex, realized_return
from quantlab.discovery.market import MAX_CELLS

RETURN_ROUNDING = 16 * np.finfo(float).eps


@dataclass(frozen=True, slots=True)
class SessionPeriod:
    period: int
    session_id: str
    opens: datetime
    closes: datetime


@dataclass(frozen=True, slots=True)
class ExecutionMarket:
    panel: MarketPanel
    periods: tuple[SessionPeriod, ...]
    dataset_version: str
    instruments: tuple[str, ...]

    @property
    def decisions(self) -> tuple[datetime, ...]:
        return tuple(row.closes for row in self.periods)


def panel_from_temporal(
    store: DatasetStore,
    version: str,
    *,
    venue: str,
    calendar_version: str,
    universe: str,
    instruments: tuple[str, ...],
) -> ExecutionMarket:
    """Use the first registered session as the previous-close accounting anchor."""
    if type(store) is not DatasetStore:
        raise TypeError("execution requires the M2 synthetic version store")
    dataset = store.read(version)
    if dataset.manifest.partition != "synthetic_ground_truth":
        raise PermissionError("execution bridge accepts only synthetic versions")
    if not instruments or len(set(instruments)) != len(instruments) or not all(instruments):
        raise ValueError("a fixed, nonempty, unique instrument roster is required")
    records = dataset.records
    sessions = sorted(
        (row for row in records if isinstance(row, TradingSession) and row.series == venue),
        key=lambda row: row.opens,
    )
    calendars = [
        row for row in records if isinstance(row, ExchangeCalendar) and row.series == venue
    ]
    if (
        len(calendars) != 1
        or calendars[0].version != calendar_version
        or len(sessions) < 2
        or len({row.session_id for row in sessions}) != len(sessions)
        or any(row.cancelled or row.calendar_version != calendar_version for row in sessions)
        or any(left.closes >= right.opens for left, right in pairwise(sessions))
        or calendars[0].clock.availability > sessions[0].opens
    ):
        raise ValueError("verified, fixed, ordered trading-calendar alignment is required")
    if len(sessions) * len(instruments) > MAX_CELLS:
        raise ValueError("execution exceeds the bounded integration panel size")

    index = TemporalIndex(records)
    final = index.at(max(row.clock.availability for row in records))
    bars = {}
    for row in records:
        if isinstance(row, PriceBar) and row.series in instruments:
            key = row.series, row.clock.observation
            if key in bars or row.clock.revision is not None:
                raise ValueError("raw execution marks require unrevised first-release bars")
            bars[key] = row
    expected = {(instrument, session.closes) for session in sessions for instrument in instruments}
    if set(bars) != expected:
        raise ValueError("missing or off-calendar execution price; forward filling is unsupported")
    currencies = {bar.currency for bar in bars.values()}
    if len(currencies) != 1 or any(bar.venue != venue for bar in bars.values()):
        raise ValueError("execution prices require one declared venue and currency")
    if any(bar.clock.event not in (None, bar.clock.observation) for bar in bars.values()):
        raise ValueError("execution bar event must match its economic close")
    currency = next(iter(currencies))
    for session in sessions:
        for instant in (session.opens, session.closes):
            view = index.at(instant)
            if view.session(venue, session.session_id) != session:
                raise ValueError("trading-calendar version unavailable at its event")
            if {row.instrument for row in view.universe(universe) if row.member} != set(
                instruments
            ):
                raise ValueError("execution requires the complete fixed eligible universe")
            for instrument in instruments:
                meta = view.instrument(instrument)
                if not meta.active or (meta.currency, meta.venue) != (currency, venue):
                    raise ValueError("execution requires active instruments in one venue/currency")
        if any(bars[i, session.closes].start != session.opens for i in instruments):
            raise ValueError("execution bar open differs from the verified calendar")

    periods = tuple(
        SessionPeriod(period, row.session_id, row.opens, row.closes)
        for period, row in enumerate(sessions[1:])
    )
    shape = len(periods), len(instruments)
    close, opened, expected_return = (np.empty(shape) for _ in range(3))
    dividend, split = np.zeros(shape), np.ones(shape)
    reference = np.array([bars[i, sessions[0].closes].close for i in instruments])
    for period, (previous, current) in enumerate(pairwise(sessions)):
        for j, instrument in enumerate(instruments):
            before, after = bars[instrument, previous.closes], bars[instrument, current.closes]
            expected_return[period, j], (_, _, _, *actions) = realized_return(before, after, final)
            if any(action.clock.effective != current.opens for action in actions) or len(
                {action.action for action in actions}
            ) != len(actions):
                raise ValueError("execution requires at most one dividend and split at the open")
            for action in actions:
                if action.action == "cash_dividend":
                    dividend[period, j] = action.amount
                else:
                    split[period, j] = action.amount
            opened[period, j], close[period, j] = after.open, after.close
    clock_receipt = [
        [p.period, p.session_id, p.opens.isoformat(), p.closes.isoformat()] for p in periods
    ]
    provenance = {
        "adapter": "m2-temporal-to-m3-v1",
        "dataset_version": version,
        "records_sha256": dataset.manifest.records_sha256,
        "raw_parents": canonical(dataset.manifest.raw_parents).decode(),
        "venue": venue,
        "currency": currency,
        "calendar_version": calendar_version,
        "calendar_zone": calendars[0].zone,
        "calendar_sha256": sha256(canonical(clock_receipt)),
        "calendar_periods": canonical(clock_receipt).decode(),
        "universe": universe,
        "instruments": canonical(instruments).decode(),
        "reference_session": sessions[0].session_id,
        "vintage_policy": "first-release raw venue marks; decision-time research vintages",
        "execution_assumptions": "synthetic venue marks and zero cash yield; ex-open actions",
    }
    panel = MarketPanel(
        close=close,
        open=opened,
        features=np.empty((*shape, 0)),
        reference_close=reference,
        dividend=dividend,
        split_factor=split,
        instrument_ids=instruments,
        provenance=provenance,
        execution_marks_only=True,
    )
    actual_return = panel.total_returns()
    if (
        not np.isfinite(expected_return).all()
        or not np.isfinite(actual_return).all()
        or not np.all(
            np.abs(actual_return - expected_return)
            <= RETURN_ROUNDING * (1 + np.abs(expected_return))
        )
    ):
        raise ValueError("M2 and M3 return accounting disagree")
    return ExecutionMarket(panel, periods, version, instruments)
