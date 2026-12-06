"""Run and preserve the preregistered synthetic integration campaign."""

import argparse
import json
import platform
import subprocess
import tempfile
import time
import tomllib
from dataclasses import asdict
from datetime import UTC, datetime, timedelta
from pathlib import Path

import numpy as np

from quantlab.backtest.contracts import ExecutionConditions, ExecutionConfig, InfeasibleAllocation
from quantlab.backtest.intents import DecisionView, TargetAllocation, validate_allocation
from quantlab.data.storage import DatasetStore, canonical, publish_once, sha256
from quantlab.data.temporal import TemporalIndex
from quantlab.discovery.evaluator import evaluate
from quantlab.discovery.language import Hypothesis
from quantlab.discovery.ledger import Ledger, verify_ledger
from quantlab.discovery.search import Budget, discover
from quantlab.evaluation.accounting_oracle import oracle_backtest
from quantlab.evaluation.oracle import export_observations
from quantlab.integration.economics import run_economic_comparison
from quantlab.integration.market import panel_from_temporal
from quantlab.integration.strategy import ExpressionStrategy, TemporalInputs
from quantlab.integration.synthetic import (
    CALENDAR,
    UNIVERSE,
    VENUE,
    fixture_sources,
    observable_fixture,
    publish_fixture,
)
from quantlab.reproducibility.config import NullMarketConfig, PlantedSignalConfig
from quantlab.reproducibility.manifest import git_state, require_tracked_executables
from quantlab.simulation import generate

ROOT = Path(__file__).resolve().parents[1]
REGISTRATION = "campaigns/m2_m5_integration_v1/prereg.toml"
ORACLE_TOLERANCE = 1e-12


def comparable(actual, expected):
    actual, expected = np.asarray(actual, dtype=float), np.asarray(expected, dtype=float)
    difference = np.abs(actual - expected) / np.maximum(1, np.abs(expected))
    if not np.all(difference <= ORACLE_TOLERANCE):
        raise ValueError(f"independent oracle disagreement: {difference.max()}")
    return float(difference.max())


def accounting_oracle(panel, result, conditions):
    schedule = {
        row.period: row.allocation.submitted
        for row in result.instructions
        if row.allocation is not None
    }
    config = result.config
    reference = oracle_backtest(
        panel.close,
        schedule,
        fixed_fee=conditions.fixed_fee,
        proportional_rate=conditions.proportional_rate,
        half_spread_rate=conditions.half_spread_rate,
        volatility_rate=conditions.volatility_rate,
        impact_coefficient=conditions.impact_coefficient,
        liquidity_notional=conditions.liquidity_notional,
        initial_cash=config.initial_cash,
        timing=config.timing,
        delay=config.delay,
        open_=panel.open,
        dividend=panel.dividend,
        split_factor=panel.split_factor,
        reference_close=panel.reference_close,
    )
    return {
        name: comparable(actual, reference[name])
        for name, actual in {
            "nav": result.nav,
            "positions": result.positions,
            "cash": result.cash,
            "fees": np.cumsum(result.fees),
            "dividends": np.cumsum(result.dividends_received),
        }.items()
    }


def fit_oracle(fit, sample, winner):
    horizon = winner.program.horizon
    origin, response = sample.predictive_rows(horizon)
    scores = evaluate(Hypothesis(winner.program.root, horizon), sample).values[origin]
    eligible = np.isin(sample.origins[origin], fit.training_origins)
    x, y = scores[eligible], response[eligible]
    xc, yc = x - x.mean(axis=0), y - y.mean(axis=0)
    slope = (xc * yc).sum(axis=0) / (xc * xc).sum(axis=0)
    intercept = y.mean(axis=0) - slope * x.mean(axis=0)
    return comparable(fit.coefficients, np.column_stack((intercept, slope)))


def build_panel(store, version, instruments):
    return panel_from_temporal(
        store,
        version,
        venue=VENUE,
        calendar_version=CALENDAR,
        universe=UNIVERSE,
        instruments=instruments,
    )


def boundary_check(instruments):
    outcomes = []
    for gross in (1 - 1e-9, 1 + 1e-9):
        target = TargetAllocation(instruments, (0.5, gross - 0.5), 0, (0.5, 0.0), (0.5, 1.0))
        audit = validate_allocation(target, instruments)
        if not audit.constraints_valid or audit.submitted != (0.5, 0.5):
            raise ValueError("boundary repair changed a fixed position or failed the budget")
        outcomes.append(asdict(audit))
    invalid = (
        TargetAllocation(instruments, (0.5, 0.500000002), 0, (0.0, 0.0), (1.0, 1.0)),
        TargetAllocation(instruments, (0.5, 0.5), -1e-14, (0.0, 0.0), (1.0, 1.0)),
    )
    for target in invalid:
        try:
            validate_allocation(target, instruments)
        except InfeasibleAllocation as exc:
            outcomes.append({"refused": str(exc), "requested": asdict(target)})
        else:
            raise ValueError("materially infeasible boundary case was accepted")
    return outcomes


def leakage_check(
    store, fixture, market, inputs, cutoff, selection, config, strategy, settings, case
):
    instruments, raw, receipt, rows = fixture
    decision = market.decisions[cutoff]
    series = fixture_sources(instruments, 1)[1].series[0]
    original = next(
        row for row in rows if row.series == series and row.clock.observation == decision
    )
    available = decision + timedelta(minutes=1)
    changed = original.model_copy(
        update={
            "clock": original.clock.model_copy(
                update={
                    "revision": available,
                    "publication": available,
                    "availability": available,
                }
            ),
            "value": case["future_pulse"],
            "vintage": "revised",
        }
    )
    version = publish_fixture(store, raw, receipt, (*rows, changed))
    modified = build_panel(store, version, market.instruments)
    changed_inputs = TemporalInputs.from_execution(store, modified, inputs.sources)
    other = ExpressionStrategy(
        changed_inputs,
        modified,
        selection,
        cutoff,
        config,
        risk_aversion=settings["risk_aversion"],
    )
    before = strategy.receipts[0]
    other.decide(DecisionView(cutoff, market.instruments))
    after = other.receipts[0]
    if (
        before.fit != after.fit
        or before.forecast != after.forecast
        or before.allocation != after.allocation
    ):
        raise ValueError("publication after the decision changed a frozen decision")
    index = TemporalIndex(store.read(version).records)
    early = index.at(decision).require("macro", series, decision)
    late = index.at(available).require("macro", series, decision)
    if early.value == late.value or late.value != case["future_pulse"]:
        raise ValueError("shifted-cutoff leakage control failed to expose the injected revision")
    return {"as_of_score": early.value, "leaked_score": late.value, "decision_unchanged": True}


def run_case(store, output, settings, case, commit, comparison):
    case_id = case["id"]
    base = {
        "n_periods": settings["periods"],
        "n_assets": settings["assets"],
        "n_signals": settings["signals"],
        "volatility": 0.02,
        "signal_persistence": case.get("signal_persistence", 0.0),
    }
    cfg = (
        PlantedSignalConfig(**base, signal_ic=case["signal_ic"])
        if case["generator"] == "planted_signal"
        else NullMarketConfig(**base)
    )
    observations = export_observations(generate(cfg, settings["seed"]))
    fixture = observable_fixture(
        observations,
        **{name: case.get(name, 0) for name in ("bar_hours", "signal_hours", "label_hours")},
    )
    instruments, raw, receipt, rows = fixture
    if case_id == "missing_execution_price":
        removed = next(row for row in rows if row.kind == "bar" and row.previous_close is not None)
        version = publish_fixture(store, raw, receipt, tuple(row for row in rows if row != removed))
        try:
            build_panel(store, version, instruments)
        except ValueError as exc:
            if "missing or off-calendar execution price" not in str(exc):
                raise
            return {"status": "expected_refusal", "reason": str(exc), "dataset_version": version}
        raise ValueError("missing executable price was accepted")

    version = publish_fixture(store, raw, receipt, rows)
    if case_id == "instrument_permutation":
        instruments = instruments[::-1]
    market = build_panel(store, version, instruments)
    expected = (
        observations.returns[:, ::-1]
        if case_id == "instrument_permutation"
        else observations.returns
    )
    actual = market.panel.total_returns()
    difference = np.abs(actual - expected)
    if not np.all(difference <= 16 * np.finfo(float).eps * (1 + np.abs(expected))):
        raise ValueError("economic period mapping disagrees with the M1 observable return grid")
    inputs = TemporalInputs.from_execution(
        store, market, fixture_sources(instruments, settings["signals"])
    )
    cutoff = settings["fit_cutoff_period"]
    sample = inputs.through(cutoff)
    search_args = dict(settings["search"])
    algorithm = search_args.pop("algorithm")
    trial = output / "trials" / f"{case_id}.jsonl"
    with Ledger(trial) as ledger:
        selection = discover(
            sample,
            ledger,
            algorithm=algorithm,
            seed=settings["seed"],
            code_version=commit,
            budget=Budget(**search_args),
            horizon=settings["forecast_horizon"],
        )
        anchor = ledger.anchor
    verify_ledger(trial, anchor)
    config = ExecutionConfig(
        timing="close",
        delay=1,
        initial_cash=settings["initial_cash"],
        first_decision=cutoff,
    )
    cost = {
        name: case.get(name, 0.0) for name in ("fixed_fee", "proportional_rate", "half_spread_rate")
    }
    conditions = ExecutionConditions.constant(
        len(market.periods),
        len(instruments),
        **cost,
        provenance={
            "source": "registered constant synthetic schedule",
            **{k: str(v) for k, v in cost.items()},
        },
    )
    strategy = ExpressionStrategy(
        inputs,
        market,
        selection,
        cutoff,
        config,
        risk_aversion=settings["risk_aversion"],
    )
    result, economic = run_economic_comparison(
        market.panel, strategy, config, conditions, settings["forecast_horizon"]
    )
    winner = selection.ranked[0] if selection.ranked else None
    fit = strategy.fit
    if fit is None and case_id in ("planted_direct", "persistent_predictor"):
        raise ValueError("required predictive fit abstained")
    if fit is not None and winner is not None:
        fit_error = fit_oracle(fit, sample, winner)
    else:
        fit_error = None
    checks = {"accounting_oracle_scaled_error": accounting_oracle(market.panel, result, conditions)}
    if case_id == "delayed_publication":
        refs = sample.field("signal0").references
        valid = np.isfinite(sample.field("signal0").values)
        _, label = sample.predictive_rows(settings["forecast_horizon"])
        if not refs[valid].size or np.any(
            refs[valid] >= np.broadcast_to(sample.origins[:, None], refs.shape)[valid]
        ):
            raise ValueError("delayed feature entered before its publication")
        if not np.isnan(label[-1]).all() or not np.isfinite(label[-2]).all():
            raise ValueError("delayed label was admitted too early or lost after publication")
        checks["delayed_clock_assertions"] = True
    if case_id == "planted_direct":
        comparison["direct"] = (result, strategy.receipts, winner)
    if case_id == "transaction_cost_disturbance":
        direct, decisions, _ = comparison["direct"]
        if [row.forecast for row in decisions] != [row.forecast for row in strategy.receipts]:
            raise ValueError("environment-side costs entered forecasts")
        total_cost = float(sum(result.fees) + sum(result.implicit_costs))
        if total_cost <= 0.0:
            raise ValueError("cost disturbance produced no charges")
        checks["total_charged_cost"] = total_cost
        checks["terminal_nav_difference"] = float(result.nav[-1] - direct.nav[-1])
    if case_id == "instrument_permutation":
        direct, _, direct_choice = comparison["direct"]
        if winner is None or winner.program.key != direct_choice.program.key:
            raise ValueError("instrument permutation changed candidate selection")
        checks["permutation_position_error"] = comparable(
            result.positions[:, ::-1], direct.positions
        )
        checks["permutation_nav_error"] = comparable(result.nav, direct.nav)
    if case_id == "model_abstention":
        if fit is not None or result.trades or not np.all(result.cash == config.initial_cash):
            raise ValueError("abstention changed portfolio exposure")
    if case_id == "portfolio_boundary":
        checks["allocation_boundaries"] = boundary_check(instruments)
    if case_id == "injected_cross_component_leakage":
        checks["leakage"] = leakage_check(
            store,
            fixture,
            market,
            inputs,
            cutoff,
            selection,
            config,
            strategy,
            settings,
            case,
        )
    return {
        "status": "completed",
        "configured_generator": cfg.model_dump(mode="json"),
        "dataset_version": version,
        "panel": market.panel.provenance,
        "trial": {
            "file": str(trial.relative_to(output)),
            "anchor": asdict(anchor),
            "sha256": sha256(trial.read_bytes()),
        },
        "proposals": selection.proposals,
        "ranked": len(selection.ranked),
        "selected": None
        if winner is None
        else {
            "expression": winner.program.key,
            "descriptive_score": asdict(winner.score),
        },
        "fit": None
        if fit is None
        else {
            "identity": fit.identity,
            "cutoff_us": fit.cutoff,
            "latest_label_available_us": fit.latest_label_available,
            "training_origins_us": fit.training_origins,
            "coefficient_error": fit_error,
        },
        "execution_instructions": [asdict(row) for row in result.instructions],
        "model_decisions": [asdict(row) for row in strategy.receipts],
        "terminal_nav": float(result.nav[-1]),
        "economic_edge_vs_zero_yield_cash": asdict(economic),
        "max_source_return_abs_error": float(difference.max()),
        "checks": checks,
    }


def write(path, value):
    compatible = json.loads(json.dumps(value, default=datetime.isoformat, allow_nan=False))
    publish_once(path, canonical(compatible) + b"\n")
    return sha256(path.read_bytes())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="directory for new immutable runs")
    output = parser.parse_args().output.resolve()
    git = git_state(ROOT)
    if not git["commit"] or git["dirty"]:
        raise SystemExit("campaign requires a clean pinned Git checkout")
    executable_start = require_tracked_executables(ROOT, Path(__file__), ROOT / REGISTRATION)
    registration = subprocess.check_output(["git", "show", f"HEAD:{REGISTRATION}"], cwd=ROOT)
    settings = tomllib.loads(registration.decode())
    now = datetime.now(UTC)
    run_id = now.strftime("%Y%m%dT%H%M%S%fZ") + "_" + settings["id"]
    run = output / run_id
    (run / "trials").mkdir(parents=True, exist_ok=False)
    registered = {"run_id": run_id, "preregistration_sha256": sha256(registration), "git": git}
    write(run / "registration.json", registered)
    failures, cases, comparison = [], {}, {}
    started = time.perf_counter()
    events = run / "events.jsonl"
    with Ledger(events) as ledger, tempfile.TemporaryDirectory() as scratch:
        ledger.append(
            "registered", run_id=run_id, **{k: v for k, v in registered.items() if k != "run_id"}
        )
        store = DatasetStore(Path(scratch))
        for case in settings["cases"]:
            case_id = case["id"]
            ledger.append("case_started", case=case_id)
            try:
                detail = run_case(store, run, settings, case, git["commit"], comparison)
            except Exception as exc:  # A failed case remains part of the registered family.
                detail = {"status": "failed", "error": f"{type(exc).__name__}: {exc}"}
                failures.append(case_id)
            path = run / "cases" / f"{case_id}.json"
            cases[case_id] = {"status": detail["status"], "sha256": write(path, detail)}
            ledger.append("case_finished", case=case_id, **cases[case_id])
            print(case_id, detail["status"], detail.get("error", ""), flush=True)
        ledger.append("campaign_finished", failures=failures)
        anchor = ledger.anchor
    executable_provenance = require_tracked_executables(
        ROOT, Path(__file__), ROOT / REGISTRATION, previous=executable_start
    )
    if git_state(ROOT)["source_sha256"] != git["source_sha256"]:
        raise RuntimeError("source changed during integration campaign; receipts retained")
    verify_ledger(events, anchor)
    write(
        run / "manifest.json",
        {
            **registered,
            "case_evidence": cases,
            "failures": failures,
            "events": asdict(anchor),
            "events_sha256": sha256(events.read_bytes()),
            "status": "failed" if failures else "completed",
            "partition": settings["partition"],
            "wall_seconds": time.perf_counter() - started,
            "environment": platform.python_version(),
            "executable_provenance": executable_provenance,
        },
    )
    print(run_id, "FAILED" if failures else "INTEGRATION CAMPAIGN RECORDED")
    return int(bool(failures))


if __name__ == "__main__":
    raise SystemExit(main())
