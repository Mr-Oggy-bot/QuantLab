"""PRQ-01 carried into the M6 path: does ``assess_family`` refuse assessment data that reuses
the discovery (or validation) rows when they are presented with a rescaled or extra column?

Skipped when the subject has no ``quantlab.falsification`` (commits before the M6 engine).
The family is built with the subject's public API only; nothing here touches ground truth.
"""

from __future__ import annotations

import numpy as np
import pytest

family = pytest.importorskip("quantlab.falsification.family")
stats = pytest.importorskip("quantlab.falsification.testing")

from quantlab.discovery.partitions import PartitionRole  # noqa: E402

from quantlab.discovery.ledger import Ledger  # noqa: E402
from quantlab.discovery.market import MarketData  # noqa: E402
from quantlab.discovery.search import Budget, discover  # noqa: E402
from quantlab.observations import Observations  # noqa: E402

T = 72


def _tape(seed):
    rng = np.random.default_rng(seed)
    signal = rng.normal(size=(T, 2, 1))
    r = rng.normal(scale=0.2, size=(T, 2))
    r[1:] += signal[:-1, :, 0]
    return r, signal


def _md(r, s, role):
    clock = np.arange(T)
    return MarketData.from_observations(Observations(r, s, clock, clock), partition=role)


@pytest.fixture(scope="module")
def frozen(tmp_path_factory):
    path = tmp_path_factory.mktemp("m6") / "history.jsonl"
    disc, val = _tape(13), _tape(21)
    discovery = _md(*disc, PartitionRole.DISCOVERY)
    validation = _md(*val, PartitionRole.VALIDATION)
    with Ledger(path) as ledger:
        search = discover(
            discovery,
            ledger,
            algorithm="exhaustive",
            seed=55,
            budget=Budget(16, 100_000, 3, 0.8, 0.1),
            code_version="lab-probe",
            horizon=1,
            terminals_only=True,
        )
        anchor = ledger.anchor
    plan = stats.TestPlan(
        stats.Adjustment.ROMANO_WOLF,
        stats.Dependence.STATIONARY_WEAK,
        0.05,
        "lab probe: independent synthetic paths",
        family.ESTIMAND,
        bootstrap=stats.BootstrapPlan(stats.Resampling.STATIONARY, 1778, 79, 6, 2),
    )
    cohort = family.EvaluationCohort("probe", tuple(range(T - 1)), discovery.instruments)
    fam = family.freeze_family(
        search,
        path,
        anchor,
        discovery,
        validation,
        cohort,
        selected=1,
        dataset_id="probe",
        protocol_sha256="c" * 64,
        test_plan=plan,
        data_seed_roots=(13, 21, 34),
    )
    return fam, disc, val


def _decision(fam, r, s):
    return family.assess_family(fam, _md(r, s, PartitionRole.ASSESSMENT)).statistical.decision


def test_m6_fresh_assessment_is_evaluated(frozen):
    fam, _, _ = frozen
    assert _decision(fam, *_tape(34)) == stats.Decision.INCONCLUSIVE


@pytest.mark.parametrize("source", ["discovery", "validation"])
def test_m6_identical_reuse_is_refused(frozen, source):
    fam, disc, val = frozen
    r, s = disc if source == "discovery" else val
    assert _decision(fam, r, s) == stats.Decision.INVALID


def _variants(r, s):
    extra = np.concatenate([s, np.random.default_rng(99).normal(size=s.shape)], axis=2)
    return {
        "used_signal_rescaled": (r, s * 3.0),
        "extra_signal_column": (r, extra),
    }


@pytest.mark.parametrize("source", ["discovery", "validation"])
@pytest.mark.parametrize("variant", ["used_signal_rescaled", "extra_signal_column"])
@pytest.mark.xfail(
    strict=True,
    reason="PRQ-01 in the M6 path: assess_family relies on the same all-field row fingerprint "
    "for unplanned ordinal partitions, so reused labels with a changed signal are assessed "
    "(observed at 2db1439)",
)
def test_m6_reuse_with_changed_signal_is_refused(frozen, source, variant):
    fam, disc, val = frozen
    r, s = _variants(*(disc if source == "discovery" else val))[variant]
    assert _decision(fam, r, s) == stats.Decision.INVALID
