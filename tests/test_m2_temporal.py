"""Deterministic fixtures, independent vintage oracle and leakage challenges."""

from datetime import UTC, datetime, timedelta

import pytest
from hypothesis import given
from hypothesis import strategies as st

from quantlab.data.features import (
    CrossSection,
    FeatureCompiler,
    HistoricalZScore,
    Input,
    Spread,
    Window,
)
from quantlab.data.records import (
    ActionCoverage,
    Clock,
    CorporateAction,
    DecisionExecution,
    InstrumentMetadata,
    MacroObservation,
    PriceBar,
    Provenance,
    TotalReturn,
    TradingSession,
    TreasuryYield,
    UniverseMembership,
    parse_local,
)
from quantlab.data.temporal import TemporalIndex, Unavailable, realized_return, validate_label

BASE = datetime(2020, 1, 1, tzinfo=UTC)
SOURCE = Provenance(source="synthetic", raw_sha256="a" * 64, locator="fixture", terms="synthetic")


def date(day):
    return BASE + timedelta(days=day)


def clock(observation, available, effective=None, revised=False):
    return Clock(
        observation=date(observation),
        publication=date(available),
        availability=date(available),
        ingestion=date(100),
        effective=None if effective is None else date(effective),
        revision=date(available) if revised else None,
    )


def macro(observation, available, value, revised=False, series="macro", units="index"):
    return MacroObservation(
        series=series,
        units=units,
        value=value,
        provenance=SOURCE,
        clock=clock(observation, available, revised=revised),
        vintage="revised" if revised else "original",
    )


def bar(instrument, day, close):
    return PriceBar(
        series=instrument,
        start=date(day - 1),
        clock=clock(day, day),
        provenance=SOURCE,
        venue="SYNTH",
        currency="USD",
        open=close,
        low=close,
        high=close,
        close=close,
    )


def label(day, value, delay=0):
    return TotalReturn(
        series="A",
        start=date(day - 1),
        clock=clock(day, day + delay),
        provenance=SOURCE,
        basis="synthetic",
        value=value,
    )


def member(instrument, observation, available, effective, value):
    return UniverseMembership(
        series="example",
        instrument=instrument,
        member=value,
        clock=clock(observation, available, effective),
        provenance=SOURCE,
    )


def test_future_return_leakage():
    result = label(3, 0.2)
    view = TemporalIndex([result]).at(date(2))
    assert view.history("return", "A") == ()
    with pytest.raises(Unavailable):
        view.require("return", "A", date(3))
    assert TemporalIndex([result]).at(date(3)).require("return", "A", date(3)) == result
    with pytest.raises(ValueError, match="label starts"):
        validate_label(result, date(3), date(3))


def test_centered_rolling_window():
    source = Input("return")
    compiler = FeatureCompiler(TemporalIndex([label(1, 0.1), label(2, 0.2), label(3, 0.9)]))
    assert compiler.evaluate(
        Window(source, "rolling_return", 2), date(2), "A"
    ).value == pytest.approx(0.32)
    with pytest.raises(ValueError, match="noncausal"):
        Window(source, "centered", 3)
    with pytest.raises(ValueError, match="nonnegative"):
        Input("return", lag=-1)


def test_full_sample_normalization():
    rows = [macro(0, 0, 0), macro(1, 1, 2), macro(2, 2, 4), macro(3, 3, 100)]
    compiler = FeatureCompiler(TemporalIndex(rows))
    inp = Input("macro")
    with pytest.raises(Unavailable, match="normalization fit"):
        compiler.evaluate(HistoricalZScore(inp, (date(0), date(3))), date(2), "macro")
    value = compiler.evaluate(HistoricalZScore(inp, (date(0), date(1))), date(2), "macro")
    assert value.value == 3
    assert tuple(child.decision for child in value.witness.children) == (date(2), date(0), date(1))


def test_retrospective_revision():
    original, revised = macro(1, 3, 1), macro(1, 4, 99, revised=True)
    index = TemporalIndex([revised, original])
    assert index.at(date(3)).require("macro", "macro", date(1)) == original
    assert index.at(date(4)).require("macro", "macro", date(1)) == revised


def test_timezone_fold_and_gap():
    zone = "America/New_York"
    a = parse_local("2020-11-01T01:30:00-04:00", zone)
    b = parse_local("2020-11-01T01:30:00-05:00", zone)
    assert a.isoformat() == "2020-11-01T05:30:00+00:00"
    assert b - a == timedelta(hours=1)
    with pytest.raises(ValueError, match="disagrees"):
        parse_local("2020-03-08T02:30:00-05:00", zone)
    with pytest.raises(ValueError, match="offset-aware"):
        parse_local("2020-11-01T01:30:00", zone)


def test_future_publication_and_explicit_missing():
    delayed = macro(2, 4, 7)
    missing = macro(4, 5, None)
    index = TemporalIndex([delayed, missing])
    assert index.at(date(3)).history("macro", "macro") == ()
    with pytest.raises(Unavailable):
        index.at(date(3)).require("macro", "macro", date(2))
    assert index.at(date(4)).require("macro", "macro", date(2)) == delayed
    with pytest.raises(Unavailable, match="explicitly missing"):
        FeatureCompiler(index).evaluate(Input("macro"), date(5), "macro")


def test_surviving_assets_do_not_replace_historical_members():
    rows = [
        member("A", 0, 0, 0, True),
        member("B", 0, 0, 0, True),
        member("B", 2, 2, 2, False),
        member("C", 2, 2, 2, True),
    ]
    index = TemporalIndex(rows)
    observed = [
        tuple(row.instrument for row in index.at(date(i)).universe("example") if row.member)
        for i in (1, 2)
    ]
    assert observed == [("A", "B"), ("A", "C")]
    assert len(index.at(date(2)).universe("example")) == 3


def test_corporate_action_return_and_momentum():
    previous, current = bar("A", 0, 100), bar("A", 1, 50)
    split = CorporateAction(
        series="A",
        action_id="split",
        action="split",
        amount=2,
        clock=clock(0, 0, 1),
        provenance=SOURCE,
    )
    cash = CorporateAction(
        series="A",
        action_id="cash",
        action="cash_dividend",
        amount=2,
        currency="USD",
        clock=clock(0, 0, 1),
        provenance=SOURCE,
    )
    coverage = ActionCoverage(series="A", start=date(0), clock=clock(1, 1), provenance=SOURCE)
    rows = [previous, current, split, cash, coverage]
    index = TemporalIndex(rows)
    value, lineage = realized_return(previous, current, index.at(date(1)))
    assert value == pytest.approx(0.02)
    assert lineage == (previous, current, coverage, cash, split)
    result = FeatureCompiler(index).evaluate(Window(Input("bar"), "momentum", 1), date(1), "A")
    assert result.value == pytest.approx(0.02)
    assert result.available == date(1)
    with pytest.raises(Unavailable, match="coverage"):
        realized_return(previous, current, TemporalIndex(rows[:-1]).at(date(1)))


def test_cross_section_timestamp_mismatch():
    from quantlab.data.features import Freshness

    rows = [member("A", 0, 0, 0, True), member("B", 0, 0, 0, True), bar("A", 1, 10), bar("B", 0, 5)]
    feature = CrossSection(Input("bar", freshness=Freshness("carry")), "example")
    with pytest.raises(Unavailable, match="different reference"):
        FeatureCompiler(TemporalIndex(rows)).evaluate(feature, date(1), "A")
    result = FeatureCompiler(TemporalIndex([*rows, bar("B", 1, 6)])).evaluate(feature, date(1), "A")
    assert result.value == 1
    assert len(result.witness.children) == 4


def test_overnight_bars_require_a_preceding_close_link():
    previous = bar("A", 0, 100)
    fields = previous.model_dump(exclude={"clock", "start", "previous_close"})
    current = PriceBar(
        **fields, start=date(1) - timedelta(hours=6), clock=clock(1, 1), previous_close=date(0)
    )
    unlinked = PriceBar(**fields, start=current.start, clock=current.clock)
    coverage = ActionCoverage(series="A", start=date(0), clock=clock(1, 1), provenance=SOURCE)
    assert (
        realized_return(
            previous, current, TemporalIndex([previous, current, coverage]).at(date(1))
        )[0]
        == 0
    )
    with pytest.raises(ValueError, match="consecutive"):
        realized_return(
            previous, unlinked, TemporalIndex([previous, unlinked, coverage]).at(date(1))
        )


def test_retrospective_index_membership():
    announced = member("A", 0, 0, 2, True)
    late = member("B", 0, 3, 1, True)
    index = TemporalIndex([announced, late])
    assert index.at(date(1)).universe("example") == ()
    assert index.at(date(2)).universe("example") == (announced,)
    assert index.at(date(3)).universe("example") == (announced, late)


def test_training_test_contamination():
    late_label = label(3, 0.4, delay=1)
    with pytest.raises(Unavailable, match="training cutoff"):
        validate_label(late_label, date(2), date(3))
    validate_label(late_label, date(2), date(4))


def test_window_oracles_and_yield_spread():
    yields = [
        TreasuryYield(
            series="curve", tenor=tenor, value=value, clock=clock(2, 2), provenance=SOURCE
        )
        for tenor, value in [("10 Yr", 5), ("2 Yr", 3)]
    ]
    rows = [label(1, 0.1), label(2, 0.3), macro(0, 0, 2), macro(1, 2, 6), *yields]
    compiler = FeatureCompiler(TemporalIndex(rows))
    assert compiler.evaluate(
        Window(Input("return"), "volatility", 2), date(2), "A"
    ).value == pytest.approx(0.1)
    assert (
        compiler.evaluate(Window(Input("macro"), "ew_mean", 2, 0.25), date(2), "macro").value == 3
    )
    assert compiler.evaluate(Input("macro", lag=1), date(2), "macro").value == 2
    tenors = [Input("treasury_yield", "curve", maturity) for maturity in ("10 Yr", "2 Yr")]
    assert compiler.evaluate(Spread(*tenors), date(2), "unused").value == 2


def test_invalid_chronology_and_conflicting_vintage():
    with pytest.raises(ValueError, match="publication follows"):
        Clock(observation=date(0), availability=date(1), ingestion=date(3), publication=date(2))
    with pytest.raises(ValueError, match="observed event follows"):
        macro(2, 1, 1)
    with pytest.raises(ValueError, match="conflicting observation"):
        TemporalIndex([macro(1, 2, 1), macro(1, 2, 2)])
    with pytest.raises(ValueError, match="execution precedes"):
        DecisionExecution(decision=date(2), execution=date(1))
    session = TradingSession(
        series="X",
        session_id="one",
        calendar_version="v1",
        opens=date(2),
        closes=date(2) + timedelta(hours=6),
        clock=clock(0, 0, 2),
        provenance=SOURCE,
    )
    assert TemporalIndex([session]).at(date(0)).require("session", "X", date(0), "one") == session
    cancelled = TradingSession(
        **session.model_dump(exclude={"clock", "cancelled"}), clock=clock(1, 1, 2), cancelled=True
    )
    sessions = TemporalIndex([session, cancelled])
    assert sessions.at(date(0)).session("X", "one") == session
    assert sessions.at(date(1)).session("X", "one") == cancelled
    metadata = InstrumentMetadata(
        series="A", venue="X", currency="USD", active=True, clock=clock(0, 0, 2), provenance=SOURCE
    )
    with pytest.raises(Unavailable):
        TemporalIndex([metadata]).at(date(1)).instrument("A")


@given(
    st.lists(st.tuples(st.integers(0, 6), st.integers(0, 8)), unique=True, max_size=20),
    st.integers(0, 15),
)
def test_as_of_matches_independent_selection(records, decision):
    rows = [macro(obs, obs + lag, obs * 10 + lag) for obs, lag in records]
    eligible = [row for row in rows if row.clock.availability <= date(decision)]
    expected = []
    for observation in sorted({row.clock.observation for row in eligible}):
        candidates = [row for row in eligible if row.clock.observation == observation]
        expected.append(max(candidates, key=lambda row: row.clock.availability))
    assert TemporalIndex(reversed(rows)).at(date(decision)).history("macro", "macro") == tuple(
        expected
    )
