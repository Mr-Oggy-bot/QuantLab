"""A bounded observable-only M1 to M2 recipe for integration fixtures."""

from datetime import UTC, datetime, timedelta
from itertools import pairwise

import numpy as np

from quantlab.data.features import Freshness
from quantlab.data.records import (
    ActionCoverage,
    Clock,
    CorporateAction,
    ExchangeCalendar,
    InstrumentMetadata,
    MacroObservation,
    PriceBar,
    Provenance,
    TotalReturn,
    TradingSession,
    UniverseMembership,
)
from quantlab.data.storage import DatasetStore, RawSnapshot, canonical, sha256
from quantlab.discovery.language import ValueType
from quantlab.discovery.market import M2Input
from quantlab.observations import Observations

VENUE, CALENDAR, UNIVERSE = "synthetic-venue", "weekday-fixture-v1", "fixed-fixture"


def fixture_sources(instruments, count):
    predictors = tuple(
        M2Input(
            name,
            "macro",
            tuple(f"{asset}:{name}" for asset in instruments),
            ValueType("score", "panel"),
            "score",
        )
        for name in (f"signal{i}" for i in range(count))
    )
    control = M2Input(
        "return",
        "return",
        instruments,
        ValueType("return", "panel"),
        freshness=Freshness("carry", timedelta(days=7)),
    )
    return (control, *predictors)


def calendar_dates(count):
    day = datetime(2024, 1, 2, 16, tzinfo=UTC)
    dates = []
    while len(dates) < count:
        if day.weekday() < 5 and not (day.month == 1 and day.day == 15):
            dates.append(day)
        day += timedelta(days=1)
    return tuple(dates)


def observable_fixture(
    data: Observations,
    *,
    bar_hours=0,
    signal_hours=0,
    label_hours=0,
    action_period=None,
):
    """Translate observed returns into raw marks with separately chosen publications."""
    if type(data) is not Observations:
        raise TypeError("synthetic integration requires the M1 observable-only export")
    returns, signals = data.returns, data.signals
    if returns.size + signals.size > 20_000:
        raise ValueError("synthetic fixture exceeds its bounded size")
    periods, assets = returns.shape
    if action_period is not None and not 0 <= action_period < periods:
        raise ValueError("action period is outside the synthetic calendar")
    instruments = tuple(f"asset-{i:03d}" for i in range(assets))
    dates = calendar_dates(periods + 1)
    announced = dates[0] - timedelta(days=7)
    ingested = dates[-1] + timedelta(days=365)
    raw = canonical(
        {
            "returns": returns.tolist(),
            "signals": signals.tolist(),
            "hours": [bar_hours, signal_hours, label_hours],
            "corporate_action_period": action_period,
        }
    )
    provenance = Provenance(
        source="QuantLab observable fixture",
        raw_sha256=sha256(raw),
        locator="M1 observable export",
        terms="synthetic",
    )

    def clock(when, hours=0, *, effective=None):
        available = when + timedelta(hours=hours)
        return Clock(
            observation=when,
            availability=available,
            publication=available,
            ingestion=ingested,
            event=when,
            effective=effective,
        )

    receipt = RawSnapshot(
        source=provenance.source,
        resource="fixture:observable-m1",
        retrieved_at=ingested,
        terms=provenance.terms,
        payload_sha256=provenance.raw_sha256,
    )
    rows = [
        ExchangeCalendar(
            series=VENUE,
            clock=clock(announced),
            provenance=provenance,
            version=CALENDAR,
            zone="UTC",
        )
    ]
    for close in dates:
        opened = close - timedelta(hours=6)
        rows.append(
            TradingSession(
                series=VENUE,
                clock=clock(announced, effective=opened),
                provenance=provenance,
                session_id=close.date().isoformat(),
                calendar_version=CALENDAR,
                opens=opened,
                closes=close,
            )
        )
    for instrument in instruments:
        base = {"series": instrument, "provenance": provenance}
        rows.extend(
            (
                InstrumentMetadata(
                    **base,
                    clock=clock(announced, effective=announced),
                    currency="USD",
                    venue=VENUE,
                    active=True,
                ),
                UniverseMembership(
                    series=UNIVERSE,
                    clock=clock(announced, effective=announced),
                    provenance=provenance,
                    instrument=instrument,
                    member=True,
                ),
                PriceBar(
                    **base,
                    clock=clock(dates[0], bar_hours),
                    start=dates[0] - timedelta(hours=6),
                    currency="USD",
                    venue=VENUE,
                    open=100.0,
                    close=100.0,
                    low=100.0,
                    high=100.0,
                ),
            )
        )

    marks = np.full(assets, 100.0)
    for period, (previous, close) in enumerate(pairwise(dates)):
        opened = close - timedelta(hours=6)
        for j, instrument in enumerate(instruments):
            dividend, split = (0.25, 2.0) if period == action_period and j == 0 else (0.0, 1.0)
            before = float(marks[j])
            value = float(returns[period, j])
            after = (before * (1 + value) - dividend) / split
            opening = (before - dividend) / split
            base = {"series": instrument, "provenance": provenance}
            rows.extend(
                (
                    PriceBar(
                        **base,
                        clock=clock(close, bar_hours),
                        start=opened,
                        previous_close=previous,
                        currency="USD",
                        venue=VENUE,
                        open=opening,
                        close=after,
                        low=min(opening, after),
                        high=max(opening, after),
                    ),
                    ActionCoverage(**base, clock=clock(close), start=previous),
                    TotalReturn(
                        **base,
                        clock=clock(close, label_hours),
                        start=previous,
                        value=value,
                        basis="synthetic",
                    ),
                )
            )
            if split != 1:
                rows.extend(
                    (
                        CorporateAction(
                            **base,
                            clock=clock(opened, effective=opened),
                            action_id="dividend",
                            action="cash_dividend",
                            amount=dividend,
                            currency="USD",
                        ),
                        CorporateAction(
                            **base,
                            clock=clock(opened, effective=opened),
                            action_id="split",
                            action="split",
                            amount=split,
                        ),
                    )
                )
            for k, score in enumerate(signals[period, j]):
                rows.append(
                    MacroObservation(
                        series=f"{instrument}:signal{k}",
                        clock=clock(close, signal_hours),
                        provenance=provenance,
                        units="score",
                        vintage="original",
                        value=float(score),
                    )
                )
            marks[j] = after
    return instruments, raw, receipt, tuple(rows)


def publish_fixture(store: DatasetStore, raw, receipt, rows):
    parent = store.put_raw(raw, receipt)
    return store.publish(
        name="M1-to-M2 integrated synthetic fixture",
        partition="synthetic_ground_truth",
        transform="unadjusted synthetic prices with independent publication clocks v1",
        raw_parents=(parent,),
        rows=tuple(rows),
    )
