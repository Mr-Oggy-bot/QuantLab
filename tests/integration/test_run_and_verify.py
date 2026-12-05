"""End-to-end: config file -> run -> immutable manifest + ledger -> independent verification."""

import json

import numpy as np
import pytest

from quantlab.__main__ import main
from quantlab.reproducibility.manifest import load_manifest, write_manifest
from quantlab.reproducibility.runner import run_from_file, verify_run
from tests.conftest import REPO_ROOT

CFG = REPO_ROOT / "configs" / "m0_planted_signal_smoke.toml"


def test_run_writes_manifest_and_ledger(tmp_path):
    res = run_from_file(CFG, tmp_path)
    m = load_manifest(res.run_dir / "manifest.json")
    assert m.seed == 20261207 and m.generator == "planted_signal"
    assert m.config_sha256 and len(m.config_sha256) == 64
    assert set(m.outputs) == {"returns", "signals"}
    assert m.environment["packages"]["numpy"]
    assert "commit" in m.git  # may be None: then git.note explains the code is unpinned
    ledger = (tmp_path / "ledger.jsonl").read_text().strip().splitlines()
    assert len(ledger) == 1 and json.loads(ledger[0])["run_id"] == m.run_id


def test_manifest_cannot_be_overwritten(tmp_path):
    res = run_from_file(CFG, tmp_path, persist_data=False)
    with pytest.raises(FileExistsError):
        write_manifest(res.manifest, res.run_dir)


def test_rerun_appends_not_replaces(tmp_path):
    a = run_from_file(CFG, tmp_path, persist_data=False)
    b = run_from_file(CFG, tmp_path, persist_data=False)
    assert a.manifest.run_id != b.manifest.run_id
    assert a.manifest.outputs == b.manifest.outputs  # same config+seed -> same data
    assert len((tmp_path / "ledger.jsonl").read_text().strip().splitlines()) == 2


def test_verify_passes_on_untouched_run(tmp_path):
    res = run_from_file(CFG, tmp_path)
    rep = verify_run(res.run_dir / "manifest.json")
    assert rep.ok, rep.checks
    assert rep.checks["on_disk_returns_hash_matches"]


def test_verify_detects_tampered_data(tmp_path):
    res = run_from_file(CFG, tmp_path)
    p = res.run_dir / "data" / "returns.npy"
    arr = np.load(p).copy()
    arr[10, 3] += 1e-12
    np.save(p, arr)
    rep = verify_run(res.run_dir / "manifest.json")
    assert not rep.ok and not rep.checks["on_disk_returns_hash_matches"]


def test_verify_detects_tampered_config(tmp_path):
    res = run_from_file(CFG, tmp_path, persist_data=False)
    mp = res.run_dir / "manifest.json"
    d = json.loads(mp.read_text())
    d["config"]["market"]["signal_ic"] = 0.05
    mp.write_text(json.dumps(d))
    rep = verify_run(mp)
    assert not rep.ok and not rep.checks["config_hash_matches"]


def test_cli_run_and_verify(tmp_path, capsys):
    assert main(["run", str(CFG), "--experiments-dir", str(tmp_path), "--no-data"]) == 0
    manifest = next(tmp_path.glob("*/manifest.json"))
    assert main(["verify", str(manifest)]) == 0
    assert "VERIFIED" in capsys.readouterr().out
