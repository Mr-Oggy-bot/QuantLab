"""Conformance checks of an engine against fixtures. Each returns a list of mismatch strings
(empty = conformant). Exact checks need an engine that accepts external indices."""

from __future__ import annotations

import numpy as np

from .fixtures import HAND, generated

TOL = 1e-12


def _close(a, b):
    a, b = np.asarray(a, float), np.asarray(b, float)
    return a.shape == b.shape and np.allclose(a, b, rtol=TOL, atol=TOL, equal_nan=True)


def check_hand(engine) -> list[str]:
    out = []
    for fx in HAND:
        if fx.studentize not in engine.studentize_modes:
            out.append(f"{fx.name}: studentize '{fx.studentize}' unsupported (not comparable)")
            continue
        res = engine.run(fx.oriented, alpha=fx.alpha, studentize=fx.studentize, indices=fx.indices)
        for field in ("t", "marginal_p", "adjusted_p"):
            if not _close(getattr(res, field), getattr(fx, field)):
                out.append(f"{fx.name}: {field} {getattr(res, field)} != {getattr(fx, field)}")
        for field in ("rejected", "abstained"):
            if not np.array_equal(getattr(res, field), getattr(fx, field)):
                out.append(f"{fx.name}: {field} {getattr(res, field)} != {getattr(fx, field)}")
    return out


def check_generated(engine, cases=((0, "bootstrap_se"), (1, "iid"), (2, "bootstrap_se"))):
    out = []
    for seed, mode in cases:
        if mode not in engine.studentize_modes:
            out.append(f"generated seed {seed}: studentize '{mode}' unsupported")
            continue
        d, idx, _, closed = generated(seed=seed, studentize=mode)
        res = engine.run(d, alpha=0.05, studentize=mode, indices=idx)
        if not _close(res.adjusted_p, closed):
            out.append(f"generated seed {seed} ({mode}): adjusted_p differs from closed testing")
        if not np.array_equal(res.rejected, np.nan_to_num(closed, nan=1.0) <= 0.05):
            out.append(f"generated seed {seed} ({mode}): decisions differ from closed testing")
    return out


def check(engine) -> list[str]:
    """All exact checks. An engine that cannot take external indices cannot be compared
    exactly; that is reported as a mismatch, not silently skipped (its distributional
    comparison is the pilot stage, not this module)."""
    if not engine.supports_external_indices:
        return [f"{engine.name}: no external indices; exact comparison NOT POSSIBLE"]
    return check_hand(engine) + check_generated(engine)
