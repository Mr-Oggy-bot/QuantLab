"""Adapter to the Codex M6 production engine through its committed public API.

Subjects:
* ``quantlab.falsification.calibration`` (public calibration API v1, ffeeae8 and later):
  ``evaluate_calibration(CalibrationFamily, EvaluationObservations, TestPlan, seed_roots=,
  indices=, retain_bootstrap=)``. Accepts the lab's joint (B, n) index matrix, so the
  engine-oracle comparison is exact on identical draws, and reports simultaneous lower bounds.
* ``quantlab.falsification.testing.evaluate_differences`` (2db1439): fallback when the
  calibration module is absent; no external indices.

The adapter only builds the subject's own typed objects and maps the result onto the lab's
``EngineResult``. It never copies production code and never substitutes the lab's
procedure. The production package must be importable (``PYTHONPATH`` = a clean checkout's
``src``); otherwise construction raises ``ProductionEngineUnavailable``.

Mapping and policy differences (all reported, none hidden):
* ``rejected`` = ``meets_alpha`` of an INCONCLUSIVE result (production never returns a
  validated rejection before independent calibration).
* Any other decision abstains for the **whole family**; the lab's reference arm abstains per
  column instead.
* Differences are supplied already oriented; every ``CalibrationCandidate`` therefore has
  orientation +1 and the lab keeps the frozen direction with its scorer.
"""

from __future__ import annotations

import numpy as np

from .protocol import EngineResult

STUDENTIZE = "hac_bartlett_per_draw"
# lab name -> production Studentization value (calibration API v1)
STUDENTIZE_MAP = {
    "hac_bartlett_per_draw": "per_draw_bartlett_hac",
    "iid_per_draw_experimental": "per_draw_iid_experimental",
    "hac_fixed_observed_experimental": "fixed_observed_bartlett_hac_experimental",
}
METHODS = {"stationary": "stationary", "moving": "moving_block", "iid": "iid_reference"}


class ProductionEngineUnavailable(RuntimeError):
    pass


def load_subject():
    """The production ``testing`` module (present in every subject version)."""
    try:
        from quantlab.falsification import testing
    except ImportError as exc:  # pragma: no cover - depends on PYTHONPATH
        raise ProductionEngineUnavailable(
            "quantlab.falsification is not importable; put a clean subject checkout's src on "
            "PYTHONPATH (NOT EXECUTED otherwise)"
        ) from exc
    return testing


def load_calibration():
    """The public calibration API v1 module, or None for older subjects."""
    try:
        from quantlab.falsification import calibration
    except ImportError:
        return None
    return calibration


class ProductionEngine:
    def __init__(
        self,
        *,
        method: str = "stationary",
        block: int = 10,
        lag: int = 5,
        adjustment: str = "romano_wolf",
        dependence_span: int = 0,
        studentize: str = STUDENTIZE,
        estimand: str = "lab frozen-direction oriented score (calibration source)",
        justification: str = "lab synthetic DGP: independent discovery and assessment paths",
    ):
        self.testing = load_subject()
        self.api = load_calibration()
        tst = self.testing
        self.method = tst.Resampling(METHODS[method])
        self.block, self.lag = (1, 0) if method == "iid" else (int(block), int(lag))
        self.adjustment = tst.Adjustment(adjustment)
        self.dependence = (
            tst.Dependence.IID_GAUSSIAN if method == "iid" else tst.Dependence.STATIONARY_WEAK
        )
        self.dependence_span = int(dependence_span)
        if studentize not in STUDENTIZE_MAP:
            raise ValueError(f"unknown studentisation {studentize!r}")
        if studentize != STUDENTIZE and self.api is None:
            raise ProductionEngineUnavailable("subject has no selectable studentisation")
        self.studentize = studentize
        self.estimand, self.justification = estimand, justification
        self.supports_external_indices = self.api is not None
        self.studentize_modes = (studentize,)
        self.name = f"codex_m6_{method}_l{self.block}_q{self.lag}_{adjustment}_{studentize}"
        self.last = None  # raw TestResult of the last call
        self.last_calibration = None  # raw CalibrationResult (API v1) of the last call

    def plan(self, *, alpha: float, draws: int, seed: int):
        tst = self.testing
        extra = {}
        if self.api is not None:
            extra["studentization"] = tst.Studentization(STUDENTIZE_MAP[self.studentize])
        boot = tst.BootstrapPlan(self.method, int(seed), int(draws), self.block, self.lag, **extra)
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
        studentize=None,
        indices=None,
        draws=999,
        block=None,
        seed=0,
        data_seed=None,
        retain_bootstrap=False,
    ) -> EngineResult:
        if studentize is not None and studentize != self.studentize:
            raise ValueError(f"this engine is configured for {self.studentize!r}")
        x = np.ascontiguousarray(oriented, dtype=float)
        n, k = x.shape
        if indices is not None:
            if self.api is None:
                raise ValueError("this subject does not accept external indices")
            indices = np.ascontiguousarray(indices, dtype=np.int64)
            draws = indices.shape[0]
        # The subject requires a non-empty seed-root tuple that excludes the bootstrap seed.
        roots = (int(data_seed) if data_seed is not None else int(seed) + 1,)
        plan = self.plan(alpha=alpha, draws=draws, seed=seed)
        lower = None
        tstar = None
        if self.api is not None:
            api = self.api
            family = api.CalibrationFamily(
                tuple(api.CalibrationCandidate(f"h{j:02d}", 1) for j in range(k)),
                "lab-calibration-cohort",
                "zero oriented score",
                self.estimand,
            )
            obs = api.EvaluationObservations(family.identity, tuple(range(n)), x)
            cal = api.evaluate_calibration(
                family,
                obs,
                plan,
                seed_roots=roots,
                indices=indices,
                retain_bootstrap=retain_bootstrap,
            )
            self.last_calibration = cal
            res = cal.statistical
            if cal.simultaneous_lower_bounds is not None:
                lower = np.array(
                    [np.nan if v is None else v for v in cal.simultaneous_lower_bounds], float
                )
            if cal.bootstrap_statistics is not None:
                tstar = np.array(cal.bootstrap_statistics)
        else:
            res = self.testing.evaluate_differences(x, plan, seed_roots=roots)
        self.last = res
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
            tstar=tstar,
            lower_bounds=lower,
        )
