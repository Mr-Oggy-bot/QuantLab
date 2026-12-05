"""Generators must be bit-for-bit deterministic under a fixed seed."""

import numpy as np
import pytest

from quantlab.simulation import generate
from tests.conftest import null_cfg, planted_cfg

CASES = [
    null_cfg(),
    null_cfg(innovation="student_t", student_t_df=6.0, cross_correlation=0.4),
    planted_cfg(signal_persistence=0.7, cross_correlation=0.2),
    planted_cfg(innovation="student_t", student_t_df=5.0, signal_ic=-0.2),
]


@pytest.mark.parametrize("cfg", CASES)
def test_same_seed_identical(cfg):
    a, b = generate(cfg, 123), generate(cfg, 123)
    assert np.array_equal(a.returns, b.returns)
    assert np.array_equal(a.signals, b.signals)
    assert a.content_hashes() == b.content_hashes()
    assert a.ground_truth == b.ground_truth


@pytest.mark.parametrize("cfg", CASES)
def test_different_seed_differs(cfg):
    a, b = generate(cfg, 123), generate(cfg, 124)
    assert not np.array_equal(a.returns, b.returns)
    assert not np.array_equal(a.signals, b.signals)


def test_golden_hash_pins_numpy_stream():
    """Golden values detect silent changes in the RNG stream or generator code.

    If this fails after a numpy upgrade, the generator output changed: bump
    GENERATOR_VERSION and record the change in docs/DECISIONS.md; never edit
    the expected value without that record.
    """
    m = generate(planted_cfg(n_periods=50, n_assets=2, n_signals=2, signal_persistence=0.5), 7)
    assert m.content_hashes() == {
        "returns": GOLDEN_RETURNS,
        "signals": GOLDEN_SIGNALS,
    }


GOLDEN_RETURNS = "b4fd6c35978830a518dd4b45218004569281c4b0deb9a06eb41632543d140521"
GOLDEN_SIGNALS = "208c88adc50aeb5ebb4df3588dfce3435327198e878c438b923325b0431be54c"


def test_arrays_are_read_only():
    m = generate(null_cfg(), 1)
    with pytest.raises(ValueError):
        m.returns[0, 0] = 1.0
    with pytest.raises(ValueError):
        m.signals[0, 0, 0] = 1.0
