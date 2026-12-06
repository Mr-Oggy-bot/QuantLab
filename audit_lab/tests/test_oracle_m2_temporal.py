"""Oracle lab, M2 temporal semantics (scenarios 1-3 and missing-data policy).

Every expectation is computed by the brute-force oracle in ``reference.temporal`` or stated
by hand. Fixtures are tiny and explicit so a failure points at one rule.
"""

from datetime import UTC, datetime, timedelta

import pytest

pytest.importorskip("quantlab.data.temporal", reason="M2 not present in this subject")
from reference.temporal import known_value, latest_known, trainable_pairs

from quantlab.data.features import FeatureCompiler, Freshness, Input, Window
from quantlab.data.records import (
    ActionCoverage,
    Clock,
    CorporateAction,
    MacroObservation,
    PriceBar,
    Provenance,
    TotalReturn,
)
from quantlab.data.temporal import TemporalIndex, Unavailable, realized_return

P = Provenance(source="audit", raw_sha256="0" * 64, locator="fixture", terms="synthetic")
H = timedelta(hours=1)


def day(d, hour=21):
    return datetime(2026, 1, d, hour, tzinfo=UTC)


def clock(obs, avail, **kw):
    return Clock(observation=obs, availability=avail, ingestion=avail, **kw)


def macro(obs, avail, value, vintage="original"):
    kw = {"revision": avail} if vintage == "revised" else {}
    return MacroObservation(
        series="CPI",
        clock=clock(obs, avail, **kw),
        provenance=P,
        units="index",
        vintage=vintage,
        value=value,
    )


# 1. Delayed macroeconomic observations ---------------------------------------------------------
MACRO = [
    (day(1), day(5), 100.0),  # January print released four days late
    (day(8), day(12), 101.0),
    (day(15), day(19), 102.0),
]


@pytest.mark.parametrize("decision", [day(4), day(5), day(11), day(12, 22), day(20)])
def test_s01_delayed_macro_known_value_matches_brute_force(decision):
    idx = TemporalIndex([macro(o, a, v) for o, a, v in MACRO])
    rows = idx.at(decision).history("macro", "CPI")
    expected = latest_known(MACRO, decision)
    if expected is None:
        assert rows == ()
    else:
        assert (rows[-1].clock.observation, rows[-1].value) == expected


# 2. Revised historical observations --------------------------------------------------------------
REVISED = [
    (day(1), day(5), 100.0),
    (day(1), day(20), 99.0),  # revision of the January print
    (day(8), day(12), 101.0),
]


@pytest.mark.parametrize("decision", [day(6), day(13), day(20), day(25)])
def test_s02_revision_is_used_only_after_it_is_available(decision):
    recs = [
        macro(day(1), day(5), 100.0),
        macro(day(1), day(20), 99.0, "revised"),
        macro(day(8), day(12), 101.0),
    ]
    view = TemporalIndex(recs).at(decision)
    if decision < day(12):
        got = view.require("macro", "CPI", day(1)).value
    else:
        got = {r.clock.observation: r.value for r in view.history("macro", "CPI")}[day(1)]
    assert got == known_value(REVISED, day(1), decision)


def test_s02_point_in_time_history_differs_from_final_vintage():
    recs = [macro(day(1), day(5), 100.0), macro(day(1), day(20), 99.0, "revised")]
    idx = TemporalIndex(recs)
    assert idx.at(day(10)).require("macro", "CPI", day(1)).value == 100.0
    assert idx.at(day(21)).require("macro", "CPI", day(1)).value == 99.0


# 3. Predictive regression label availability -----------------------------------------------------
def test_s03_trainable_pairs_reference():
    # feature i observed at day i close; its label is r over (day i, day i+1], known at day i+1 + 6h
    feats = [(day(d), day(d)) for d in range(1, 6)]
    labels = [(day(d), day(d + 1), day(d + 1) + 6 * H) for d in range(1, 6)]
    assert trainable_pairs(feats, labels, day(4)) == [
        0,
        1,
    ]  # label of day-3 feature known 4th 03:00 UTC
    assert trainable_pairs(feats, labels, day(5, 23)) == [0, 1, 2]


def test_s03_research_regression_excludes_labels_unavailable_at_cutoff():
    alpha = pytest.importorskip("quantlab.research.alpha")
    from quantlab.data.features import FeatureValue, Witness

    rows = []
    for d in range(2, 12):
        dec = day(d)
        w = Witness("input", dec, dec, provenance=P)
        x = FeatureValue(float(d % 3), dec, w, "score")
        label = TotalReturn(
            series="X",
            clock=clock(day(d + 1), day(d + 1) + 6 * H),
            provenance=P,
            start=dec,
            value=0.001 * d,
            basis="synthetic",
        )
        rows.append(alpha.TemporalPredictor(x, (), label))
    cutoff = day(7)
    res = alpha.temporal_predictability(tuple(rows), cutoff)
    feats = [(day(d), day(d)) for d in range(2, 12)]
    labels = [(day(d), day(d + 1), day(d + 1) + 6 * H) for d in range(2, 12)]
    assert res.fit_count == len(trainable_pairs(feats, labels, cutoff))


# Missing-data policy -----------------------------------------------------------------------------
def _returns(late_last=False):
    out = []
    for d in range(2, 7):
        delay = 6 * H if (late_last and d == 6) else timedelta(0)
        out.append(
            TotalReturn(
                series="X",
                clock=clock(day(d), day(d) + delay),
                provenance=P,
                start=day(d - 1),
                value=0.01 * d,
                basis="synthetic",
            )
        )
    return out


def test_missing_latest_return_can_be_explicitly_carried_with_witness():
    """AUD-M2-01 with the carry policy explicitly selected."""
    idx = TemporalIndex(_returns(late_last=True))
    policy = Freshness("carry", timedelta(days=1))
    node = Window(Input("return", freshness=policy), "rolling_return", 2)
    fv = FeatureCompiler(idx).evaluate(node, day(6), "X")
    assert fv.observation == fv.witness.latest_reference == day(5)
    assert fv.witness.freshness == policy


def test_missing_latest_return_is_rejected_or_flagged():
    idx = TemporalIndex(_returns(late_last=True))
    with pytest.raises(Unavailable):
        FeatureCompiler(idx).evaluate(Window(Input("return"), "rolling_return", 2), day(6), "X")


def test_exact_policy_for_away_from_close_decisions_uses_declared_schedule():
    compiler = FeatureCompiler(TemporalIndex(_returns(late_last=True)))
    before_close = day(6, 20)
    after_close = day(6, 22)
    known_close = Freshness("exact", expected_reference=day(5))
    scheduled_close = Freshness("exact", expected_reference=day(6))
    got = compiler.evaluate(
        Window(Input("return", freshness=known_close), "rolling_return", 2), before_close, "X"
    )
    assert got.observation == day(5)
    assert got.witness.freshness == known_close
    with pytest.raises(Unavailable, match="freshness"):
        compiler.evaluate(
            Window(Input("return", freshness=scheduled_close), "rolling_return", 2),
            after_close,
            "X",
        )


def test_gap_inside_window_is_rejected():
    recs = [r for r in _returns() if r.clock.observation != day(4)]
    with pytest.raises(Unavailable):
        FeatureCompiler(TemporalIndex(recs)).evaluate(
            Window(Input("return"), "rolling_return", 3), day(6), "X"
        )


# Corporate actions in the M2 return --------------------------------------------------------------
def _bar(d, close, prev=None):
    return PriceBar(
        series="X",
        clock=clock(day(d), day(d)),
        provenance=P,
        start=day(d, 14),
        previous_close=prev,
        venue="XNYS",
        currency="USD",
        open=close,
        high=close,
        low=close,
        close=close,
    )


def test_m2_return_dividend_before_same_day_split_matches_hand_value():
    # P_{t-1}=100; same day: dividend 1.0 per pre-split share, then 2:1 split; P_t = 49.
    # r = (2*49 + 1)/100 - 1 = -0.01
    prev, cur = _bar(5, 100.0), _bar(6, 49.0, prev=day(5))
    eff = day(6, 14)
    recs = [
        prev,
        cur,
        ActionCoverage(series="X", clock=clock(day(6), day(6)), provenance=P, start=day(5)),
        CorporateAction(
            series="X",
            clock=clock(day(4), day(4), effective=eff),
            provenance=P,
            action_id="d1",
            action="cash_dividend",
            amount=1.0,
            currency="USD",
        ),
        CorporateAction(
            series="X",
            clock=clock(day(4), day(4), effective=eff),
            provenance=P,
            action_id="s1",
            action="split",
            amount=2.0,
        ),
    ]
    value, _ = realized_return(prev, cur, TemporalIndex(recs).at(day(6, 22)))
    assert value == pytest.approx(-0.01, abs=1e-15)


def test_m2_return_refuses_interval_without_action_coverage():
    prev, cur = _bar(5, 100.0), _bar(6, 101.0, prev=day(5))
    with pytest.raises(Unavailable):
        realized_return(prev, cur, TemporalIndex([prev, cur]).at(day(6, 22)))
