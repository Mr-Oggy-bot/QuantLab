"""Adapter to the Codex M6 production engine through its committed public API.

Subject: ``quantlab.falsification.testing.evaluate_differences`` (contract ``m6-v1``,
first committed at integration/m2-m5 2db1439). The adapter only builds the subject's own
typed ``TestPlan``/``BootstrapPlan``, calls ``evaluate_differences`` and maps its
``TestResult`` onto the lab's ``EngineResult``. It never copies production code and never
substitutes the lab's reference procedure. The production package must be importable
(``PYTHONPATH`` = a clean checkout of the subject's ``src``); otherwise construction raises
``ProductionEngineUnavailable``.

Mapping and policy differences (all reported, none hidden):
* ``rejected`` = ``meets_alpha`` of an INCONCLUSIVE result. Production never returns a
  validated rejection: ``REJECTED`` needs independent calibration, which is this lab's job.
* Any other decision (numerical failure, unsupported, insufficient, invalid) abstains for
  the **whole family**; the lab's reference arm abstains per column instead.
* Production does not accept an external index matrix. It draws indices from
  ``PCG64(seed)``; ``production_compare`` regenerates them independently and checks the
  production SHA-256 digest, which makes an exact comparison possible anyway.
"""

from __future__ import annotations

import numpy as np

from .protocol import EngineResult

STUDENTIZE = "hac_bartlett_per_draw"


class ProductionEngineUnavailable(RuntimeError):
    pass


def load_subject():
    try:
        from quantlab.falsification import testing
    except ImportError as exc:  # pragma: no cover - depends on PYTHONPATH
        raise ProductionEngineUnavailable(
            "quantlab.falsification is not importable; put a clean subject checkout's src on "
            "PYTHONPATH (NOT EXECUTED otherwise)"
        ) from exc
    return testing


class ProductionEngine:
    supports_external_indices = False
    studentize_modes = (STUDENTIZE,)

    def __init__(
        self,
        *,
        method: str = "stationary",
        block: int = 10,
        lag: int = 5,
        adjustment: str = "romano_wolf",
        dependence_span: int = 0,
        estimand: str = "lab frozen-direction oriented score (calibration source)",
        justification: str = "lab synthetic DGP: independent discovery and assessment paths",
    ):
        self.testing = load_subject()
        tst = self.testing
        self.method = tst.Resampling(
            {"stationary": "stationary", "moving": "moving_block", "iid": "iid_reference"}[method]
        )
        self.block, self.lag = (1, 0) if method == "iid" else (int(block), int(lag))
        self.adjustment = tst.Adjustment(adjustment)
        self.dependence = (
            tst.Dependence.IID_GAUSSIAN if method == "iid" else tst.Dependence.STATIONARY_WEAK
        )
        self.dependence_span = int(dependence_span)
        self.estimand, self.justification = estimand, justification
        self.name = f"codex_m6_{method}_l{self.block}_q{self.lag}_{adjustment}"
        self.last = None  # the raw TestResult of the last call, kept for receipts

    def plan(self, *, alpha: float, draws: int, seed: int):
        tst = self.testing
        boot = tst.BootstrapPlan(self.method, int(seed), int(draws), self.block, self.lag)
        return tst.TestPlan(
            self.adjustment,
            self.dependence,
            float(alpha),
            self.justification,
            self.estimand,
            bootstrap=boot,
            dependence_span=self.dependence_span,
        )

    def run(
        self,
        oriented,
        *,
        alpha,
        studentize=STUDENTIZE,
        indices=None,
        draws=999,
        block=None,
        seed=0,
        data_seed=None,
    ) -> EngineResult:
        if indices is not None:
            raise ValueError("the production API does not accept external indices")
        if studentize != STUDENTIZE:
            raise ValueError(f"production studentisation is {STUDENTIZE!r} only")
        x = np.ascontiguousarray(oriented, dtype=float)
        # The subject requires a non-empty seed-root tuple that excludes the bootstrap seed.
        roots = (int(data_seed) if data_seed is not None else int(seed) + 1,)
        res = self.testing.evaluate_differences(
            x, self.plan(alpha=alpha, draws=draws, seed=seed), seed_roots=roots
        )
        self.last = res
        k = x.shape[1]
        if res.decision != self.testing.Decision.INCONCLUSIVE or len(res.outcomes) != k:
            nan = np.full(k, np.nan)
            return EngineResult(
                theta=x.mean(axis=0),
                t=nan,
                marginal_p=nan.copy(),
                adjusted_p=nan.copy(),
                rejected=np.zeros(k, bool),
                abstained=np.ones(k, bool),
                reasons={"family": f"{res.decision.value}: {res.reason}"},
            )
        o = res.outcomes
        return EngineResult(
            theta=np.array([v.effect for v in o]),
            t=np.array([v.statistic for v in o]),
            marginal_p=np.array([v.marginal_p for v in o]),
            adjusted_p=np.array([v.adjusted_p for v in o]),
            rejected=np.array([v.meets_alpha for v in o]),
            abstained=np.zeros(k, bool),
        )
