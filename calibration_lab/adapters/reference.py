"""The lab's independent reference procedure behind the engine protocol (comparator only)."""

from __future__ import annotations

import numpy as np

from ..oracles import resampling as rs
from .protocol import EngineResult


class ReferenceEngine:
    name = "claude_lab_reference_romano_wolf"
    supports_external_indices = True
    studentize_modes = rs.STUDENTIZE

    def run(self, oriented, *, alpha, studentize, indices=None, draws=None, block=None, seed=None):
        oriented = np.asarray(oriented, float)
        n = oriented.shape[0]
        if indices is None:
            rng = np.random.default_rng(seed)
            if block is None:
                raise ValueError("block (mean block length) is required without indices")
            if studentize in rs.BLOCK_STUDENTIZE:
                indices = rs.circular_block_indices(n, int(block), draws, rng)
            else:
                indices = rs.stationary_bootstrap_indices(n, block, draws, rng)
        blk = int(block) if studentize in rs.BLOCK_STUDENTIZE else None
        stats = rs.bootstrap_statistics(oriented, indices, studentize=studentize, block=blk)
        adjusted = rs.romano_wolf_adjusted(stats.t, stats.tstar)
        reasons = {int(j): "degenerate_score" for j in np.flatnonzero(stats.degenerate)}
        return EngineResult(
            theta=stats.theta,
            t=stats.t,
            marginal_p=rs.marginal_pvalues(stats.t, stats.tstar),
            adjusted_p=adjusted,
            rejected=rs.romano_wolf_reject(stats.t, stats.tstar, alpha),
            abstained=stats.degenerate.copy(),
            tstar=stats.tstar,
            lower_bounds=rs.simultaneous_lower_bounds(stats, alpha),
            reasons=reasons,
        )
