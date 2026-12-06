"""Counterexamples from the independent re-audit, with typed observable inputs."""

import subprocess
from types import SimpleNamespace

import numpy as np
import pytest

from quantlab.discovery.ledger import Ledger
from quantlab.discovery.market import MarketData
from quantlab.discovery.partitions import PartitionRole
from quantlab.discovery.search import Budget, assess, discover
from quantlab.observations import Observations
from quantlab.reproducibility import manifest

BUDGET = Budget(4, 10_000, 3, 0.8, 0.01)


def _observations(returns, signals):
    origins = np.arange(len(returns))
    return Observations(returns, signals, origins, origins)


def _tape():
    times = np.arange(48, dtype=float)
    signal = ((times * 3 % 17) - 8)[:, None, None]
    returns = np.arange(48, dtype=float)[:, None] / 1_000
    return returns, signal


def _ranked(data, output, horizon=1):
    with Ledger(output) as ledger:
        result = discover(
            data,
            ledger,
            algorithm="exhaustive",
            seed=11,
            budget=BUDGET,
            code_version="fixture",
            horizon=horizon,
        )
    assert result.ranked
    return result.ranked[0]


def test_assessment_rejects_observable_superset_before_scoring(tmp_path):
    returns, signal = _tape()
    discovery = MarketData.from_observations(_observations(returns[:24], signal[:24]))
    candidate = _ranked(discovery, tmp_path / "discovery.jsonl")
    superset = MarketData.from_observations(
        _observations(returns, signal),
        partition=PartitionRole.ASSESSMENT,
    )
    assert discovery.identity != superset.identity
    with Ledger(tmp_path / "assess.jsonl") as ledger:
        with pytest.raises(ValueError, match="overlapping observable rows"):
            assess(candidate, superset, BUDGET, ledger, start=0)
        assert ledger.anchor.events == 0


def test_chronological_partitions_purge_label_endpoints_and_bind_embargo(tmp_path):
    returns, signal = _tape()
    base = MarketData.from_observations(_observations(returns, signal))
    split = dict(discovery_stop=14, validation_stop=29, horizon=2, dependence_horizon=3)
    with pytest.raises(ValueError, match="embargo"):
        base.chronological_partitions(embargo=2, **split)
    discovery, validation, assessment = base.chronological_partitions(embargo=3, **split)
    assert tuple(v.partition for v in (discovery, validation, assessment)) == tuple(PartitionRole)
    for view, first, last in ((discovery, 0, 13), (validation, 17, 28), (assessment, 32, 47)):
        origin, labels = view.predictive_rows(2)
        assert view.origins[0] == first and view.origins[-1] == last
        assert view.origins[origin[-1]] == last - 2 and labels[-1, 0] == returns[last, 0]
        assert not np.shares_memory(view.field("return").values, base.field("return").values)
    with (
        Ledger(tmp_path / "role.jsonl") as ledger,
        pytest.raises(ValueError, match="discovery partition"),
    ):
        discover(
            validation,
            ledger,
            algorithm="exhaustive",
            seed=1,
            budget=BUDGET,
            code_version="fixture",
        )
    candidate = _ranked(discovery, tmp_path / "search.jsonl", horizon=2)
    with Ledger(tmp_path / "assessment.jsonl") as ledger:
        with pytest.raises(ValueError, match="assessment partition"):
            assess(candidate, validation, BUDGET, ledger, start=0)
        result = assess(candidate, assessment, BUDGET, ledger, start=0)
        assert result.count == len(assessment.origins) - 2


def test_provenance_rejects_ignored_imports_and_external_entrypoints(tmp_path, monkeypatch):
    root = tmp_path / "repo"
    root.mkdir()
    subprocess.run(["git", "init", str(root)], check=True, capture_output=True)
    (root / ".gitignore").write_text("ignored.py\n", encoding="utf-8")
    ignored = root / "ignored.py"
    ignored.write_text("value = 1\n", encoding="utf-8")
    tracked = root / "tracked.py"
    tracked.write_text("value = 0\n", encoding="utf-8")
    archived = root / "experiments" / "program.py"
    archived.parent.mkdir()
    archived.write_text("value = 3\n", encoding="utf-8")
    subprocess.run(["git", "-C", str(root), "add", "tracked.py", "experiments"], check=True)
    monkeypatch.setattr(manifest, "sys", SimpleNamespace(modules={}, _getframe=lambda _: None))
    manifest.require_tracked_executables(root, tracked)
    with pytest.raises(ValueError, match="outside the source inventory"):
        manifest.require_tracked_executables(root, archived)
    outside = tmp_path / "outside.py"
    outside.write_text("value = 2\n", encoding="utf-8")
    with pytest.raises(ValueError, match=r"outside\.py"):
        manifest.require_tracked_executables(root, outside)
    manifest.sys.modules["unrecorded"] = SimpleNamespace(__file__=str(ignored))
    with pytest.raises(ValueError, match=r"ignored\.py"):
        manifest.require_tracked_executables(root, tracked)
