"""A failed simulation leaves a durable failure receipt and event."""

import json

import pytest

from quantlab.evaluation import mean_pilot


def test_failure_retained_in_pilot_ledger(tmp_path, monkeypatch):
    config = dict(generator="null_market", n_periods=10, n_assets=1, n_signals=1, volatility=0.01)
    spec = dict(
        preregistration_id="failure_test",
        mc_confidence=0.95,
        mc_worst_halfwidth=0.05,
        alpha=0.05,
        binomial_quantiles=[0.0005, 0.9995],
        seed_root=1,
        per_configuration_limit_seconds=1800,
        cases=[dict(market=config, true_slope=0)],
    )
    path = tmp_path / "spec.json"
    path.write_text(json.dumps(spec))

    def broken_generator(*args):
        raise RuntimeError("deliberate simulator failure")

    monkeypatch.setattr(mean_pilot, "generate", broken_generator)
    with pytest.raises(RuntimeError, match="deliberate"):
        mean_pilot.run_mean_pilot(path, tmp_path)
    failures = list((tmp_path / "experiments").glob("*/failure.json"))
    assert len(failures) == 1
    assert "deliberate simulator failure" in json.loads(failures[0].read_text())["error"]
    entry = json.loads((tmp_path / "experiments/ledger.jsonl").read_text())
    assert entry["event"] == "mean_calibration_failed"
