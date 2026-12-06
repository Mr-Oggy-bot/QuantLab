from pathlib import Path

import numpy as np
import pytest
from calibration_lab.adapters.production import ProductionEngineUnavailable, load_subject
from calibration_lab.arms import ArmConfig, run_arms
from calibration_lab.environments import ENVIRONMENTS
from calibration_lab.harness import subject_provenance


@pytest.fixture(scope="module")
def subject_src():
    try:
        mod = load_subject()
    except ProductionEngineUnavailable:
        pytest.skip("production subject not on PYTHONPATH")
    return Path(mod.__file__).resolve().parents[2]  # .../src


def _market(seed=5):
    cfg = ArmConfig(discovery=300, gap=5, assessment=300, frozen=8, draws=99)
    m = ENVIRONMENTS["A1_moderate"](np.random.default_rng(seed), cfg.periods, 3, 20)
    lookback = np.array([c.lookback for c in m.candidates])
    fixed = np.array([c.fixed_direction for c in m.candidates])
    return cfg, m, lookback, fixed


def test_production_arms_do_not_perturb_reference_arms(subject_src):
    cfg, m, lb, fx = _market()
    base = run_arms(m.scores, lb, cfg, np.random.default_rng(9), ("C", "D", "E"), fx)
    both = run_arms(m.scores, lb, cfg, np.random.default_rng(9), ("C", "D", "E", "P", "P_HOLM"), fx)
    for arm in ("C", "D", "E"):
        assert np.array_equal(base[arm].rejected, both[arm].rejected)
        assert np.array_equal(base[arm].selected, both[arm].selected)
    for arm in ("P", "P_HOLM"):
        assert np.array_equal(both[arm].selected, both["D"].selected)
        assert both[arm].status == "ok"
    # Holm on the same bootstrap marginal p-values never rejects more than the stepdown.
    assert both["P_HOLM"].rejected.sum() <= both["P"].rejected.sum()


def test_production_arm_reports_family_abstention(subject_src):
    cfg, m, lb, fx = _market()
    scores = m.scores.copy()
    a0 = cfg.discovery + cfg.gap
    scores[a0:, :] = 0.0  # every assessment column degenerate -> numerical failure
    out = run_arms(scores, lb, cfg, np.random.default_rng(9), ("P",), fx)
    assert out["P"].abstained.all() and out["P"].status.startswith("production_")
    assert not out["P"].rejected.any()


def test_subject_provenance_refuses_a_wrong_commit(subject_src, monkeypatch):
    monkeypatch.setenv("QUANTLAB_SUBJECT_SRC", str(subject_src))
    info = subject_provenance("0" * 40)
    assert not info["subject_clean"]
    assert any("!= subject_commit" in p for p in info["subject_problems"])
    head = info["subject_commit"]
    if not info["subject_dirty_paths"] and not info["subject_ignored_py"]:
        assert subject_provenance(head)["subject_clean"]


def test_subject_provenance_requires_declaration(monkeypatch):
    monkeypatch.delenv("QUANTLAB_SUBJECT_SRC", raising=False)
    assert not subject_provenance(None)["subject_clean"]
