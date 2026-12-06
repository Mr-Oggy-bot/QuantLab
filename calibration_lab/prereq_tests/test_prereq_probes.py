"""Independent probes of Codex's M6 prerequisite fixes (RA-01, RA-03, F18).

Run only through ``python -m calibration_lab.prereq OUTFILE COMMIT``. The runner makes a
temporary git clone of COMMIT, puts its ``src`` first on PYTHONPATH and sets
QUANTLAB_PREREQ_SUBJECT to the clone. Nothing here is collected by the lab's own test run.

Each test asserts the behaviour the fix must have. Tests marked strict xfail record an
observed gap with a finding id. The original assertion is kept, so a fix turns the run red.
"""

import os
import subprocess
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

import numpy as np
import pytest

SUBJECT = Path(os.environ.get("QUANTLAB_PREREQ_SUBJECT", "."))
pytestmark = pytest.mark.skipif(
    "QUANTLAB_PREREQ_SUBJECT" not in os.environ, reason="run through calibration_lab.prereq"
)


# =================================================================================================
# RA-01: explicit market references on multi-date panels
# =================================================================================================
def _day(d, hour=21):
    return datetime(2026, 2, 1, hour, tzinfo=UTC) + timedelta(days=d)


def _m2_panel(tmp_path, dates, freshness):
    from quantlab.data.records import Clock, PriceBar, Provenance
    from quantlab.data.storage import DatasetStore, RawSnapshot, sha256
    from quantlab.discovery.language import ValueType
    from quantlab.discovery.market import M2Input, MarketData

    store = DatasetStore(tmp_path / "store")
    raw = b"prereq fixture: five daily closes"
    snap = RawSnapshot(
        source="synthetic",
        terms="synthetic",
        payload_sha256=sha256(raw),
        resource="fixture",
        retrieved_at=_day(9),
    )
    parent = store.put_raw(raw, snap)
    prov = Provenance(source="synthetic", terms="synthetic", raw_sha256=sha256(raw), locator="f")
    bars = tuple(
        PriceBar(
            series="A",
            venue="TEST",
            currency="USD",
            open=10.0 + d,
            high=10.0 + d,
            low=10.0 + d,
            close=10.0 + d,
            start=_day(d - 1),
            clock=Clock(observation=_day(d), availability=_day(d), ingestion=_day(9)),
            provenance=prov,
        )
        for d in range(1, 6)
    )
    version = store.publish(
        name="prereq",
        partition="synthetic_ground_truth",
        transform="probe",
        rows=bars,
        raw_parents=(parent,),
    )
    source = M2Input(
        "price", "bar", ("A",), ValueType("price", "panel", "USD"), freshness=freshness
    )
    return MarketData.from_m2(store, version, tuple(dates), ("A",), (source,))


def test_ra01_fixed_reference_on_multi_date_panel_is_refused(tmp_path):
    from quantlab.data.features import Freshness

    with pytest.raises(ValueError):
        _m2_panel(
            tmp_path, [_day(d) for d in range(1, 6)], Freshness("exact", expected_reference=_day(1))
        )


def test_ra01_default_multi_date_panel_uses_each_origins_own_close(tmp_path):
    data = _m2_panel(tmp_path, [_day(d) for d in range(1, 6)], None)
    np.testing.assert_array_equal(data.field("price").values[:, 0], [11.0, 12, 13, 14, 15])


def test_ra01_single_off_close_decision_uses_the_declared_close(tmp_path):
    """Decision at day 2 + 12h (before the day-3 close); declared reference = day-2 close (12)."""
    from quantlab.data.features import Freshness

    data = _m2_panel(
        tmp_path, [_day(2) + timedelta(hours=12)], Freshness("exact", expected_reference=_day(2))
    )
    np.testing.assert_array_equal(data.field("price").values[:, 0], [12.0])


def test_ra01_declared_reference_later_than_the_decision_never_yields_a_value(tmp_path):
    """A future declared reference must fail closed: refused, or a missing cell (NaN).

    First written as 'must raise ValueError'. Observed at 55af15a: the cell is NaN with no
    reference, which is also fail-closed. The assertion is the safety property itself.
    """
    from quantlab.data.features import Freshness

    try:
        data = _m2_panel(
            tmp_path,
            [_day(2) + timedelta(hours=12)],
            Freshness("exact", expected_reference=_day(3)),
        )
    except ValueError:
        return
    assert np.isnan(data.field("price").values).all()


# =================================================================================================
# RA-03: partition overlap protection
# =================================================================================================
def _obs(returns, signals):
    from quantlab.observations import Observations

    origins = np.arange(len(returns))
    return Observations(returns, signals, origins, origins)


def _tape(t=300, n=3, k=2, seed=5):
    rng = np.random.default_rng(seed)
    s = rng.normal(size=(t, n, k))
    r = 0.01 * rng.normal(size=(t, n))
    r[1:] += 0.008 * s[:-1, :, 0]
    return r, s


def _frozen(tmp_path, r, s, stop=150):
    from quantlab.discovery.ledger import Ledger
    from quantlab.discovery.market import MarketData
    from quantlab.discovery.search import Budget, discover

    disc = MarketData.from_observations(_obs(r[:stop], s[:stop]))
    with Ledger(tmp_path / "disc.jsonl") as led:
        res = discover(
            disc,
            led,
            algorithm="exhaustive",
            seed=3,
            budget=Budget(4, 10_000, 3, 0.8, 0.01),
            code_version="probe",
        )
    return next(c for c in res.ranked if c.program.inputs == ("signal0",))


def _assess(tmp_path, cand, r, s, tag):
    from quantlab.discovery.partitions import PartitionRole

    from quantlab.discovery.ledger import Ledger
    from quantlab.discovery.market import MarketData
    from quantlab.discovery.search import Budget, assess

    data = MarketData.from_observations(_obs(r, s), partition=PartitionRole.ASSESSMENT)
    with Ledger(tmp_path / f"{tag}.jsonl") as led:
        return assess(cand, data, Budget(4, 10_000, 3, 0.8, 0.01), led, start=0)


def _reuse_cases(r, s):
    rng = np.random.default_rng(99)
    extra = np.concatenate([s, rng.normal(size=(*s.shape[:2], 1))], axis=2)
    rescaled = s.copy()
    rescaled[:, :, 1] *= 2.0  # an input the frozen candidate does not use
    perm = [2, 0, 1]
    used_rescaled = s.copy()
    used_rescaled[:, :, 0] *= 3.0  # the input the frozen candidate uses (IC is scale-free)
    return {
        "superset": (r, s),
        "overlapping_window": (r[100:], s[100:]),
        "permuted_instruments": (r[:, perm], s[:, perm]),
        "superset_with_extra_signal_column": (r, extra),
        "superset_with_unused_signal_rescaled": (r, rescaled),
        # PRQ-01 extension (2026-12-06, successor checkpoint): every case below relabels the
        # same discovery return rows; each must be refused.
        "superset_with_unused_signal_column_removed": (r, s[:, :, :1]),
        "superset_with_signal_columns_reordered": (r, s[:, :, ::-1]),
        "superset_with_used_signal_rescaled": (r, used_rescaled),
    }


@pytest.mark.parametrize(
    "case",
    [
        "superset",
        "overlapping_window",
        "permuted_instruments",
        pytest.param(
            "superset_with_extra_signal_column",
            marks=pytest.mark.xfail(
                strict=True,
                raises=AssertionError,
                reason="PRQ-01: row fingerprints hash all fields together; a superset adding one "
                "signal column reuses every discovery return row undetected",
            ),
        ),
        pytest.param(
            "superset_with_unused_signal_rescaled",
            marks=pytest.mark.xfail(
                strict=True,
                raises=AssertionError,
                reason="PRQ-01: rescaling an input the candidate does not use changes the "
                "fingerprint; discovery labels are reused undetected",
            ),
        ),
        pytest.param(
            "superset_with_unused_signal_column_removed",
            marks=pytest.mark.xfail(
                strict=True,
                raises=AssertionError,
                reason="PRQ-01: removing an unused signal column changes the fingerprint; "
                "discovery labels are reused undetected (observed at 55af15a)",
            ),
        ),
        "superset_with_signal_columns_reordered",
        pytest.param(
            "superset_with_used_signal_rescaled",
            marks=pytest.mark.xfail(
                strict=True,
                raises=AssertionError,
                reason="PRQ-01: rescaling the used input changes the fingerprint but not the "
                "scale-free IC; discovery labels are reused undetected (observed at 55af15a)",
            ),
        ),
    ],
)
def test_ra03_assessment_reusing_discovery_rows_is_refused(tmp_path, case):
    r, s = _tape()
    cand = _frozen(tmp_path, r, s)
    ar, as_ = _reuse_cases(r, s)[case]
    try:
        _assess(tmp_path, cand, ar, as_, case)
    except ValueError:
        return
    raise AssertionError(f"{case}: assessment reusing discovery rows was accepted")


def test_ra03_disjoint_assessment_is_accepted(tmp_path):
    r, s = _tape()
    cand = _frozen(tmp_path, r, s)
    score = _assess(tmp_path, cand, r[160:], s[160:], "disjoint")
    assert score.count > 0


def test_ra03_chronological_partitions_enforce_embargo_and_roles(tmp_path):
    from quantlab.discovery.partitions import PartitionRole

    from quantlab.discovery.market import MarketData

    r, s = _tape()
    base = MarketData.from_observations(_obs(r, s))
    with pytest.raises(ValueError):
        base.chronological_partitions(
            discovery_stop=100, validation_stop=200, horizon=2, embargo=2, dependence_horizon=5
        )
    d, v, a = base.chronological_partitions(
        discovery_stop=100, validation_stop=200, horizon=1, embargo=5, dependence_horizon=5
    )
    assert (d.partition, v.partition, a.partition) == tuple(PartitionRole)
    assert d.origins[-1] + 5 < v.origins[0] and v.origins[-1] + 5 < a.origins[0] + 1


# =================================================================================================
# M5-05 directional consistency under the partitioned assessment interface
# =================================================================================================
def _signed_tape(b_disc, b_assess, t=300, n=4, seed=11, cut=150):
    rng = np.random.default_rng(seed)
    s = rng.normal(size=(t, n, 2))
    r = 0.01 * rng.normal(size=(t, n))
    b = np.where(np.arange(1, t) < cut, b_disc, b_assess)[:, None]
    r[1:] += b * s[:-1, :, 0]
    return r, s


def _partitioned(tmp_path, r, s, tag):
    from quantlab.discovery.ledger import Ledger
    from quantlab.discovery.market import MarketData
    from quantlab.discovery.search import Budget, discover

    base = MarketData.from_observations(_obs(r, s))
    disc, val, ass = base.chronological_partitions(
        discovery_stop=150, validation_stop=200, horizon=1, embargo=5, dependence_horizon=5
    )
    with Ledger(tmp_path / f"{tag}_disc.jsonl") as led:
        res = discover(
            disc,
            led,
            algorithm="exhaustive",
            seed=3,
            budget=Budget(4, 10_000, 3, 0.8, 0.01),
            code_version="probe",
        )
    cand = next(
        c for c in res.ranked if c.program.root.op == "input" and c.program.inputs == ("signal0",)
    )
    return cand, val, ass


def _assess_on(tmp_path, cand, data, tag, floor=0.0):
    from quantlab.discovery.ledger import Ledger
    from quantlab.discovery.search import Budget, assess

    with Ledger(tmp_path / f"{tag}_assess.jsonl") as led:
        return assess(cand, data, Budget(4, 10_000, 3, 0.8, 0.01), led, start=0, minimum_ic=floor)


@pytest.mark.parametrize(
    ("b_disc", "b_assess", "status"),
    [
        (0.008, 0.008, "positive_predictability"),
        (-0.008, -0.008, "negative_predictability"),
        (0.008, -0.008, "sign_instability"),
        (-0.008, 0.008, "sign_instability"),
    ],
)
def test_m505_frozen_direction_and_status_under_partitions(tmp_path, b_disc, b_assess, status):
    r, s = _signed_tape(b_disc, b_assess)
    cand, _, ass = _partitioned(tmp_path, r, s, "m505")
    assert cand.score.direction == np.sign(b_disc)  # frozen on discovery only
    score = _assess_on(tmp_path, cand, ass, "m505")
    assert score.direction == cand.score.direction  # never re-estimated on assessment
    assert score.directional_status == status
    assert np.sign(score.oriented_pearson) == np.sign(b_disc * b_assess)
    assert score.objective is None  # the receipt carries no ranking objective


@pytest.mark.parametrize("b", [0.008, -0.008])
def test_m505_below_floor_is_inconclusive_for_either_sign(tmp_path, b):
    r, s = _signed_tape(b, b)
    cand, _, ass = _partitioned(tmp_path, r, s, "floor")
    score = _assess_on(tmp_path, cand, ass, "floor", floor=0.99)
    assert score.directional_status == "inconclusive"


def test_m505_assessment_refuses_non_assessment_partitions(tmp_path):
    r, s = _signed_tape(0.008, 0.008)
    cand, val, _ = _partitioned(tmp_path, r, s, "roles")
    with pytest.raises(ValueError):
        _assess_on(tmp_path, cand, val, "roles")  # validation partition is not assessment


# =================================================================================================
# F18: executable-source provenance (real subprocesses in the temporary clone)
# =================================================================================================
def _python(code: str):
    env = dict(os.environ, PYTHONPATH=str(SUBJECT / "src"))
    return subprocess.run(
        [sys.executable, "-c", code], cwd=SUBJECT, env=env, capture_output=True, text=True
    )


CHECK = (
    "from pathlib import Path; "
    "from quantlab.reproducibility.manifest import require_tracked_executables as r; "
    "r(Path('.'))"
)


def _write(rel, text="value = 1\n"):
    path = SUBJECT / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


@pytest.mark.xfail(
    sys.platform == "win32",
    strict=True,
    raises=AssertionError,
    reason="PRQ-03: on a Windows venv the base interpreter's DLLs directory (e.g. _ctypes.pyd) "
    "is outside the accepted sysconfig paths, so even clean tracked runs are refused",
)
def test_f18_tracked_clean_imports_are_accepted():
    res = _python("import quantlab.discovery.search, quantlab.data.features; " + CHECK)
    assert res.returncode == 0, res.stderr[-500:]


def test_f18_git_ignored_module_is_refused():
    ignored = subprocess.run(
        ["git", "check-ignore", "build/probe_ignored.py"],
        cwd=SUBJECT,
        capture_output=True,
        text=True,
    )
    assert ignored.returncode == 0, "fixture path must be git-ignored"
    path = _write("build/probe_ignored.py")
    try:
        res = _python("import sys; sys.path.insert(0, 'build'); import probe_ignored; " + CHECK)
        assert res.returncode != 0 and "probe_ignored" in res.stderr
    finally:
        path.unlink()


def test_f18_untracked_module_inside_the_package_is_refused():
    path = _write("src/quantlab/probe_untracked.py")
    try:
        res = _python("import quantlab.probe_untracked; " + CHECK)
        assert res.returncode != 0 and "probe_untracked" in res.stderr
    finally:
        path.unlink()


def test_f18_untracked_entrypoint_is_refused():
    path = _write("probe_entry.py", CHECK + "\n")
    try:
        env = dict(os.environ, PYTHONPATH=str(SUBJECT / "src"))
        res = subprocess.run(
            [sys.executable, str(path)], cwd=SUBJECT, env=env, capture_output=True, text=True
        )
        assert res.returncode != 0 and "probe_entry" in res.stderr
    finally:
        path.unlink()


def test_f18_modified_tracked_source_is_reported_dirty():
    from quantlab.reproducibility.manifest import git_state

    target = SUBJECT / "src" / "quantlab" / "__init__.py"
    original = target.read_bytes()
    try:
        target.write_bytes(original + b"\n# probe\n")
        assert git_state(SUBJECT)["dirty"] is True
    finally:
        target.write_bytes(original)
    assert git_state(SUBJECT)["dirty"] is False


@pytest.mark.xfail(
    sys.platform == "win32",
    strict=True,
    raises=AssertionError,
    reason="PRQ-03: on a Windows venv the base interpreter's DLLs directory (e.g. _ctypes.pyd) "
    "is outside the accepted sysconfig paths, so even clean tracked runs are refused",
)
def test_f18_residual_code_executed_from_a_string_is_not_seen():
    """PRQ-02 characterisation (Low): code exec'd from a string has frame filename '<string>'
    and no module file, so the check cannot see it. Deliberate evasion is out of F18's scope
    (accidental unpinned code); recorded as a residual limitation."""
    path = _write("build/probe_exec.py")
    try:
        res = _python("exec(open('build/probe_exec.py').read()); " + CHECK)
        assert res.returncode == 0
    finally:
        path.unlink()
