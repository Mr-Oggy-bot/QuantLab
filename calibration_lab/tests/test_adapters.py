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


def test_production_adapter_refuses_until_api_exists():
    with pytest.raises(ProductionEngineUnavailable):
        ProductionEngine()
