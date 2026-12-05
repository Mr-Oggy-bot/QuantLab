"""Cross-component checks with independently calculated cash and clock expectations."""

from dataclasses import replace
from datetime import timedelta
from math import fsum, inf, nextafter
from types import SimpleNamespace

import numpy as np
import pytest

from quantlab.backtest.contracts import (
    ExecutionConditions,
    ExecutionConfig,
    InfeasibleAllocation,
    MarketPanel,
)
from quantlab.backtest.engine import BacktestEngine
from quantlab.backtest.intents import (
    CancelPending,
    Liquidate,
    NoOrder,
    TargetAllocation,
    ZeroExposure,
    validate_allocation,
)
from quantlab.data.storage import DatasetStore
from quantlab.discovery.language import Expr, Hypothesis
from quantlab.discovery.ledger import Ledger, verify_ledger
from quantlab.discovery.market import MarketData
from quantlab.discovery.search import Budget, discover
from quantlab.integration.market import panel_from_temporal
from quantlab.integration.strategy import ExpressionStrategy, TemporalInputs, fit_expression
from quantlab.integration.synthetic import (
    CALENDAR,
    UNIVERSE,
    VENUE,
    fixture_sources,
    observable_fixture,
    publish_fixture,
)
from quantlab.observations import Observations

BUDGET = Budget(8, 10_000, 3, 0.6, 0.02)


def observations():
    x = np.array([-2.0, 1.0, -1.0, 3.0, 0.0, 2.0, -3.0, 4.0, -4.0, 1.5, 4.5, -0.5])
    y = np.column_stack((x, -x))
    r = np.vstack(([0.0, 0.0], 0.01 + 0.005 * y[:-1]))
    return Observations(r, y[:, :, None], np.arange(len(r)), np.arange(len(r)))


def build(store, fixture, *, rows=None, reverse=False):
    instruments, raw, receipt, original = fixture
    order = instruments[::-1] if reverse else instruments
    version = publish_fixture(store, raw, receipt, original if rows is None else rows)
    return panel_from_temporal(
        store,
        version,
        venue=VENUE,
        calendar_version=CALENDAR,
        universe=UNIVERSE,
        instruments=order,
    )


def allocation(ids, weights, *, cash=0.0, lower=None, upper=None):
    return TargetAllocation(
        ids,
        weights,
        cash,
        lower or (0.0,) * len(ids),
        upper or (1.0,) * len(ids),
    )


class Instructions:
    name = "explicit schedule"

    def __init__(self, decisions):
        self.decisions = decisions

    def decide(self, view):
        return self.decisions.get(view.period, NoOrder("fixture abstention"))


def test_event_clock_and_instrument_order(tmp_path):
    obs = observations()
    store = DatasetStore(tmp_path)
    fixture = observable_fixture(obs, bar_hours=18, action_period=3)
    normal, reverse = build(store, fixture), build(store, fixture, reverse=True)
    np.testing.assert_allclose(normal.panel.total_returns(), obs.returns, atol=2e-16, rtol=2e-14)
    np.testing.assert_array_equal(
        normal.panel.total_returns()[:, ::-1], reverse.panel.total_returns()
    )
    assert normal.periods[0].session_id == "2024-01-03"
    assert normal.panel.instrument_ids == normal.instruments
    assert reverse.panel.instrument_ids == reverse.instruments
    assert tuple(x.period for x in normal.periods) == tuple(range(len(obs.returns)))
    assert all(row.closes.date().isoformat() == row.session_id for row in normal.periods)
    assert any(
        right - left > timedelta(days=3)
        for left, right in zip(normal.decisions[:-1], normal.decisions[1:], strict=True)
    )
    assert normal.panel.dividend[3, 0] == 0.25
    assert normal.panel.split_factor[3, 0] == 2

    class Legacy:
        def target_weights(self, view):
            pytest.fail("legacy strategy received execution marks")

    with pytest.raises(ValueError, match="execution marks"):
        BacktestEngine(
            normal.panel, ExecutionConditions.constant(len(obs.returns), 2), ExecutionConfig()
        ).run(Legacy())


@pytest.mark.parametrize(
    "kind, message",
    [
        ("bar", "execution price"),
        ("action_coverage", "coverage"),
        ("session", "off-calendar"),
        ("membership", "fixed eligible universe"),
    ],
)
def test_missing_inputs_refused(tmp_path, kind, message):
    fixture = observable_fixture(observations())
    rows = list(fixture[-1])
    del rows[
        next(
            i
            for i, row in enumerate(rows)
            if row.kind == kind and i > 3 and (row.kind != "bar" or row.previous_close is not None)
        )
    ]
    with pytest.raises(ValueError, match=message):
        build(DatasetStore(tmp_path), fixture, rows=rows)


def test_invalid_previous_close_and_currency_refused(tmp_path):
    fixture = observable_fixture(observations())
    rows = fixture[-1]
    i = next(i for i, row in enumerate(rows) if row.kind == "bar" and row.previous_close)
    for change, message in [
        (dict(previous_close=None), "consecutive"),
        (dict(currency="EUR"), "currency"),
    ]:
        changed = (*rows[:i], rows[i].model_copy(update=change), *rows[i + 1 :])
        with pytest.raises(ValueError, match=message):
            build(DatasetStore(tmp_path), fixture, rows=changed)


def test_causal_m5_fit_and_revision(tmp_path):
    store = DatasetStore(tmp_path)
    fixture = observable_fixture(observations(), label_hours=8)
    market = build(store, fixture)
    inputs = TemporalInputs.from_execution(store, market, fixture_sources(market.instruments, 1))
    before = inputs.through(7)
    fit = fit_expression(before, Hypothesis(Expr("input", (), "signal0")), "fixture-expression")
    np.testing.assert_allclose(fit.coefficients, [[0.01, 0.005], [0.01, 0.005]], atol=1e-16)
    assert tuple(before.origins[1:6]) == fit.training_origins
    assert fit.latest_label_available < before.origins[-1]
    _, full_labels = inputs.through(8).predictive_rows(1)
    assert np.isfinite(full_labels[-2]).all() and np.isnan(full_labels[-1]).all()

    rows = fixture[-1]
    signal = next(
        row for row in rows if row.kind == "macro" and row.clock.observation == market.decisions[7]
    )
    revised_at = market.decisions[8]
    revised = signal.model_copy(
        update={
            "value": 900.0,
            "vintage": "revised",
            "clock": signal.clock.model_copy(
                update={
                    "availability": revised_at,
                    "publication": revised_at,
                    "revision": revised_at,
                }
            ),
        }
    )
    perturbed = build(store, fixture, rows=(*rows, revised))
    changed = TemporalInputs.from_execution(store, perturbed, inputs.sources)
    np.testing.assert_array_equal(
        before.field("signal0").values, changed.through(7).field("signal0").values
    )
    changed_fit = fit_expression(
        changed.through(7), Hypothesis(Expr("input", (), "signal0")), "fixture-expression"
    )
    assert fit.identity == changed_fit.identity
    with Ledger(tmp_path / "search.jsonl") as ledger:
        search = discover(
            before,
            ledger,
            algorithm="exhaustive",
            seed=9,
            budget=BUDGET,
            code_version="fixture",
        )
        anchor = ledger.anchor
    verify_ledger(tmp_path / "search.jsonl", anchor)
    assert search.ranked
    config = ExecutionConfig(timing="close", delay=0, first_decision=7)
    condition = ExecutionConditions.constant(len(market.periods), 2)
    strategy = ExpressionStrategy(inputs, market, search, 7, config, risk_aversion=10.0)
    with pytest.raises(ValueError, match="fixed eligible fit-cutoff cohort"):
        ExpressionStrategy(inputs, market, search, 8, config, risk_aversion=10.0)
    perturbed_strategy = ExpressionStrategy(
        changed, perturbed, search, 7, config, risk_aversion=10.0
    )
    result = BacktestEngine(market.panel, condition, config).run_intents(strategy)
    other = BacktestEngine(perturbed.panel, condition, config).run_intents(perturbed_strategy)
    assert result.instructions[0] == other.instructions[0]
    assert strategy.receipts[0].forecast == perturbed_strategy.receipts[0].forecast
    assert strategy.receipts[0].execution_time == market.periods[7].closes
    assert strategy.receipts[0].label_end == market.periods[8].closes
    assert strategy.receipts[0].fit == strategy.fit.identity


def test_macro_snapshot_and_latent_inputs_refused(tmp_path):
    fixture = observable_fixture(observations())
    store = DatasetStore(tmp_path)
    ids, raw, receipt, rows = fixture
    version = store.publish(
        name="outside approved synthetic partition",
        partition="macro_snapshot",
        transform="test",
        raw_parents=(store.put_raw(raw, receipt),),
        rows=tuple(row for row in rows if row.kind == "macro"),
    )
    date = next(row.clock.observation for row in rows if row.kind == "macro")
    with pytest.raises(PermissionError, match="only synthetic"):
        MarketData.from_m2(store, version, (date,), ids, fixture_sources(ids, 1), as_of_labels=True)
    obs = observations()
    with pytest.raises(TypeError, match="observable-only"):
        observable_fixture(
            SimpleNamespace(ground_truth={"simulator": 1}, returns=obs.returns, signals=obs.signals)
        )

    class DeniedInput:
        partition = "sealed_final"

        def predictive_rows(self, horizon, *, start=0):
            pytest.fail("prohibited partition reached the discovery accessor")

    with (
        Ledger(tmp_path / "denied.jsonl") as ledger,
        pytest.raises(TypeError, match="typed observable"),
    ):
        discover(
            DeniedInput(),
            ledger,
            algorithm="exhaustive",
            seed=9,
            budget=BUDGET,
            code_version="fixture",
        )


def test_allocation_roundoff_repair_and_box():
    ids = ("B", "A")
    for gross in (1 - 1e-9, 1.0, 1 + 1e-13, 1 + 1e-9):
        requested = allocation(ids, (0.5, gross - 0.5), lower=(0.5, 0.3), upper=(0.5, 0.7))
        audit = validate_allocation(requested, ids[::-1])
        assert audit.requested is requested
        assert audit.submitted == (0.5, 0.5)
        assert audit.constraints_valid
        assert audit.repair_magnitude == abs(gross - 1)
    for gross in (nextafter(1 + 1e-9, inf), nextafter(1 - 1e-9, -inf)):
        with pytest.raises(InfeasibleAllocation, match="materially"):
            validate_allocation(allocation(ids, (0.5, gross - 0.5)), ids)
    assert fsum(validate_allocation(allocation(ids, (0.3, 0.4), cash=0.3), ids).submitted) == 0.7
    for invalid in (
        allocation(ids, (0.6, 0.4), lower=(0.61, 0.0)),
        allocation(ids, (0.6, 0.4), upper=(0.59, 1.0)),
        allocation(ids, (0.6, 0.4), cash=-1e-15),
        allocation(ids, (0.49, 0.51 + 1e-10), lower=(0.49, 0.51 + 1e-10)),
    ):
        with pytest.raises(InfeasibleAllocation):
            validate_allocation(invalid, ids)


def test_pending_instructions_distinct_and_cash_guard():
    marks = np.array([[100.0], [100.0], [55.0], [60.0], [60.0], [60.0]])
    panel = MarketPanel(marks, np.empty((6, 1, 0)), split_factor=[[1], [1], [2], [1], [1], [1]])
    config = ExecutionConfig(timing="close", delay=2, initial_cash=100.0)
    conditions = ExecutionConditions.constant(6, 1, fixed_fee=2.0)
    engine = BacktestEngine(panel, conditions, config)
    first = allocation(panel.instrument_ids, (1.0,))
    expected_units = 98 / 55  # Initial one share doubles; the $2 fee and $55 fill cap the buy.
    abstain = engine.run_intents(Instructions({0: first, 1: NoOrder("await model")}))
    assert abstain.instructions[1].reason == "await model"
    assert abstain.positions[2, 0] == pytest.approx(expected_units)
    assert abstain.cash[2] == pytest.approx(0.0, abs=1e-12)
    assert abstain.nav[2] == pytest.approx(98.0)
    assert abstain.fees[2] == 2.0
    assert abstain.positions[3, 0] == pytest.approx(expected_units)
    assert len(abstain.trades) == 1
    cancelled = engine.run_intents(Instructions({0: first, 1: CancelPending()}))
    assert cancelled.positions[2, 0] == 0
    assert cancelled.trades[0].cancellation_period == 1
    liquidated = engine.run_intents(Instructions({0: first, 3: Liquidate()}))
    assert liquidated.positions[-1, 0] == 0
    assert liquidated.cash[-1] == pytest.approx(expected_units * 60 - 2)
    zero = engine.run_intents(Instructions({0: first, 1: ZeroExposure()}))
    assert zero.positions[2, 0] > 0
    assert zero.positions[3, 0] == 0
    assert zero.instructions[1].instruction == "ZeroExposure"


def test_projected_pending_halt_fee_and_horizon():
    panel = MarketPanel(np.full((5, 1), 100.0), np.empty((5, 1, 0)))
    first = allocation(panel.instrument_ids, (1.0,))
    cfg = ExecutionConfig(initial_cash=100, timing="close", delay=2)
    conditions = ExecutionConditions.constant(5, 1)
    scheduled = Instructions({0: first, 1: first, 4: ZeroExposure()})
    result = BacktestEngine(panel, conditions, cfg).run_intents(scheduled)
    assert result.positions[:, 0].tolist() == [0, 0, 1, 1, 1]
    assert [(x.decision_period, x.fill_period, x.reason) for x in result.trades] == [
        (0, 2, "filled"),
        (4, 6, "beyond_horizon"),
    ]

    frozen = replace(panel, tradable=np.array([[True], [True], [False], [True], [True]]))
    blocked = BacktestEngine(frozen, conditions, cfg).run_intents(Instructions({0: first}))
    assert blocked.trades[0].reason == "not_tradable"
    assert (blocked.cash == 100).all()
    fee = ExecutionConditions.constant(5, 1, fixed_fee=101)
    expensive = BacktestEngine(panel, fee, cfg).run_intents(Instructions({0: first}))
    assert expensive.trades[0].reason == "insufficient_cash"
    assert (expensive.cash == 100).all()


def test_dividend_and_split_reconciled(tmp_path):
    market = build(DatasetStore(tmp_path), observable_fixture(observations(), action_period=3))
    panel = market.panel
    target = allocation(panel.instrument_ids, (0.5, 0.0), cash=0.5)
    result = BacktestEngine(
        panel,
        ExecutionConditions.constant(len(market.periods), 2),
        ExecutionConfig(initial_cash=100, timing="close", delay=0),
    ).run_intents(Instructions({0: target}))
    quantity = 50 / panel.close[0, 0]
    assert result.positions[3, 0] == pytest.approx(quantity * 2)
    assert result.cash[3] == pytest.approx(50 + quantity * 0.25)
    assert result.nav[3] == pytest.approx(50 + quantity * (0.25 + 2 * panel.close[3, 0]))
