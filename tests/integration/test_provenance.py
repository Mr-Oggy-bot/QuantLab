"""Provenance checks with temporary Git repositories and legacy evidence."""

import json
import subprocess

import pytest

from quantlab.reproducibility.manifest import git_state, load_manifest
from quantlab.reproducibility.runner import run_from_file
from tests.conftest import REPO_ROOT


def test_source_state_includes_uncommitted_source(tmp_path):
    subprocess.run(["git", "init", str(tmp_path)], check=True, capture_output=True)
    p = tmp_path / "source.py"
    p.write_text("x=1")
    first = git_state(tmp_path)
    p.write_text("x=2")
    second = git_state(tmp_path)
    assert first["source_sha256"] != second["source_sha256"]
    assert second["dirty"] is True
    assert "source.py" in second["source_files"]


def test_official_rejects_dirty_before_generation(tmp_path):
    subprocess.run(["git", "init", str(tmp_path)], check=True, capture_output=True)
    with pytest.raises(ValueError, match="clean working tree"):
        run_from_file(
            REPO_ROOT / "configs/m0_null_market_smoke.toml",
            tmp_path / "runs",
            repo_root=tmp_path,
            official=True,
        )
    assert not (tmp_path / "runs").exists()


def test_legacy_manifests_still_readable():
    paths = list((REPO_ROOT / "experiments").glob("*/manifest.json"))
    legacy = [p for p in paths if json.loads(p.read_text()).get("schema_version") == "1"]
    assert legacy
    for path in legacy:
        assert load_manifest(path).schema_version == "1"


def test_manifest_v2_records_execution_and_source(tmp_path):
    result = run_from_file(
        REPO_ROOT / "configs/m0_null_market_smoke.toml",
        tmp_path,
        repo_root=REPO_ROOT,
        persist_data=False,
    )
    m = result.manifest
    assert m.schema_version == "2" and m.classification == "exploratory"
    assert m.execution_seconds > 0 and m.cpu_seconds >= 0
    assert len(m.dataset_sha256) == 64 and len(m.git["source_sha256"]) == 64
    assert m.environment["all_distributions"]["numpy"]
    assert "PCG64" in m.rng


def test_official_rejects_import_from_other_repository(tmp_path, monkeypatch):
    import quantlab.reproducibility.runner as runner

    monkeypatch.setattr(
        runner,
        "git_state",
        lambda root: {"commit": "test-commit", "dirty": False, "source_sha256": "test"},
    )
    with pytest.raises(ValueError, match="import source"):
        run_from_file(
            REPO_ROOT / "configs/m0_null_market_smoke.toml",
            tmp_path / "runs",
            repo_root=tmp_path,
            official=True,
        )
    assert not (tmp_path / "runs").exists()
