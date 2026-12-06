import dataclasses

import numpy as np
import pytest
from calibration_lab.adapters import conformance
from calibration_lab.adapters.fixtures import HAND
from calibration_lab.adapters.production import ProductionEngine, ProductionEngineUnavailable
from calibration_lab.adapters.reference import ReferenceEngine


def test_reference_engine_is_conformant():
    assert conformance.check(ReferenceEngine()) == []


def test_hand_fixture_values_are_the_pencil_derivation():
    fx = HAND[0]
    assert fx.t.tolist() == [2.0, 0.5]
    assert fx.adjusted_p.tolist() == [0.25, 0.25]


class _TiesFavourRejection(ReferenceEngine):
    name = "broken_ties"

    def run(self, oriented, **kw):
        res = super().run(oriented, **kw)
        b = res.tstar.shape[0]
        p = np.where(np.isfinite(res.t), (1 + (res.tstar > res.t).sum(axis=0)) / (b + 1), np.nan)
        return dataclasses.replace(res, marginal_p=p)


class _Uncentred(ReferenceEngine):
    name = "broken_uncentred"

    def run(self, oriented, **kw):
        res = super().run(oriented, **kw)
        return dataclasses.replace(res, adjusted_p=np.minimum(res.adjusted_p * 0.5, 1.0))


class _NoIndices(ReferenceEngine):
    name = "no_indices"
    supports_external_indices = False


@pytest.mark.parametrize("engine", [_TiesFavourRejection(), _Uncentred(), _NoIndices()])
def test_conformance_detects_broken_engines(engine):
    assert conformance.check(engine) != []


def test_production_adapter_refuses_without_the_subject():
    import importlib.util

    if importlib.util.find_spec("quantlab") is not None:
        pytest.skip("production subject is importable")
    with pytest.raises(ProductionEngineUnavailable):
        ProductionEngine()


def _subject_or_skip():
    try:
        from calibration_lab.adapters.production import load_subject

        return load_subject()
    except ProductionEngineUnavailable:
        pytest.skip("production subject not on PYTHONPATH")


def test_production_matches_independent_recomputation_exactly():
    from calibration_lab.adapters import production_compare as pc

    _subject_or_skip()
    x = np.random.default_rng(3).normal(size=(120, 4)) + 0.1
    for method, block, lag in (("moving", 6, 2), ("stationary", 6, 2), ("iid", 1, 0)):
        eng = ProductionEngine(method=method, block=block, lag=lag)
        bad, _ = pc.compare(eng, x, alpha=0.05, draws=49, seed=11)
        assert bad == [], (method, bad)


def test_production_comparison_detects_wrong_law():
    from calibration_lab.adapters import production_compare as pc

    _subject_or_skip()
    x = np.random.default_rng(3).normal(size=(120, 4)) + 0.1
    eng = ProductionEngine(method="moving", block=6, lag=2)
    eng.lag = 3  # the recomputation now uses another lag than the plan that ran
    real_run = eng.run

    def run_with_lag2(*a, **k):
        eng.lag = 2
        try:
            return real_run(*a, **k)
        finally:
            eng.lag = 3

    eng.run = run_with_lag2
    bad, _ = pc.compare(eng, x, alpha=0.05, draws=49, seed=11)
    assert any("statistic" in b or "standard_error" in b for b in bad)
    # A different index law (circular successor instead of truncated moving blocks) fails
    # the digest check.
    eng2 = ProductionEngine(method="stationary", block=6, lag=2)
    idx = pc.regenerate_indices(120, "moving_block", 6, 49, 11)
    eng2.run(x, alpha=0.05, draws=49, seed=11)
    assert pc.digest(idx) != eng2.last.bootstrap_indices_sha256


def test_shared_index_comparison_detects_a_different_matrix():
    from calibration_lab.adapters import production_compare as pc
    from calibration_lab.adapters.production import load_calibration
    from calibration_lab.oracles import resampling as rs

    _subject_or_skip()
    if load_calibration() is None:
        pytest.skip("subject has no calibration API")
    rng = np.random.default_rng(4)
    x = rng.normal(size=(120, 4)) + 0.1
    idx = rs.stationary_bootstrap_indices(120, 6.0, 49, rng)
    for mode in ("hac_bartlett_per_draw", "iid_per_draw_experimental"):
        eng = ProductionEngine(method="stationary", block=6, lag=2, studentize=mode)
        bad, _ = pc.compare_shared(eng, x, idx, alpha=0.05)
        assert bad == [], (mode, bad)
    # Production fed idx, oracle fed another matrix: must be detected.
    eng = ProductionEngine(method="stationary", block=6, lag=2)
    other = rs.stationary_bootstrap_indices(120, 6.0, 49, rng)
    real_run = eng.run
    eng.run = lambda *a, **k: real_run(*a, **{**k, "indices": other})
    bad, _ = pc.compare_shared(eng, x, idx, alpha=0.05)
    assert any("digest" in b for b in bad) and any("tstar" in b for b in bad)
