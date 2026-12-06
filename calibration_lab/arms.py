"""The five False Alpha Challenge arms, defined precisely.

Every arm receives the **same** market (common random numbers), the same candidate pool, the
same family size m and the same nominal level alpha. D and E also share the same bootstrap
indices. Rows: discovery [0, n_d), gap [n_d, n_d + g), assessment [n_d + g, n_d + g + n_a).

* **A naive.** Select the top m by abs(t_iid) on **all** rows; test on the same rows with a
  two-sided iid z-test per hypothesis at alpha; direction = sign of the full-sample t.
* **B chronological.** Select the top m by abs(t_HAC) on discovery; freeze the direction;
  one-sided HAC z-test per hypothesis on assessment at alpha; no multiplicity correction.
* **C conventional.** As B, then Holm on B's p-values (FWER alpha). Variant C_BH: BH at q
  (FDR q).
* **D dependence-aware.** As B, then Romano–Wolf stepdown with a joint stationary bootstrap of
  the assessment rows, null-centred and bootstrap-SE studentised.
* **E controlled.** As D with the same bootstrap indices, but the frozen family keeps one
  representative per equivalence class (greedy; discovery-score abs(corr) >= dedup_corr). The
  assessment rows are opened once through ``AssessmentVault``. E abstains entirely
  (``ineligible_gap``) if the gap is shorter than the family's maximum lookback, and records
  a provenance decision for every pooled candidate.

Differences that matter for interpretation:
* A uses n_d + g + n_a rows for both selection and testing; B–E use n_d for selection and
  n_a for testing. A is therefore the only arm whose test sees the selection data.
* Compute: A, B and C need O(K n) work. D and E add O(B n m) for the bootstrap. This is
  reported as measured CPU time per arm.
* Statistically, a correct E differs from D **only** through deduplication. Eligibility,
  the one-shot vault and the provenance ledger change nothing when the harness is correct.
  They exist so that process defects are detected (see the mutation suite).
* Abstention: a frozen hypothesis whose assessment score is degenerate (zero or non-finite
  standard error) abstains in every arm. It is never rejected and always reported.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field

import numpy as np
from scipy.stats import norm

from .oracles import multiple_testing as mt
from .oracles import resampling as rs

ARMS = ("A", "B", "C", "C_BH", "D", "E")
# Production arms (lab 0.5.0): the Codex M6 engine through adapters.production, run on the
# same frozen family as D. Never in the default; a config must request them, and the
# harness then requires a pinned, clean subject checkout (QUANTLAB_SUBJECT_SRC).
PRODUCTION_ARMS = ("P", "P_HOLM")


@dataclass(frozen=True)
class ArmConfig:
    discovery: int
    gap: int
    assessment: int
    frozen: int
    alpha: float = 0.05
    fdr_q: float = 0.10
    draws: int = 999
    mean_block: float = 5.0
    dedup_corr: float = 0.9
    # Studentisation of arms D/E (oracles.resampling.STUDENTIZE). "bootstrap_se" (lab 0.1.0
    # behaviour, the default): t and t* share one bootstrap SE. "iid": per-draw studentised.
    studentize: str = "bootstrap_se"
    # Resampling for arms D/E: "stationary" (Politis-Romano, mean block mean_block; default,
    # the pilot v1-v3 behaviour) or "circular" (fixed block length l = mean_block, required
    # by the experimental block studentisers).
    resampling: str = "stationary"
    # Production arms P / P_HOLM: the subject's BootstrapPlan (method "moving", "stationary"
    # or "iid"; fixed block length; Bartlett lag) and TestPlan.dependence_span.
    production_method: str = "moving"
    production_block: int = 10
    production_lag: int = 5
    production_span: int = 0

    def __post_init__(self):
        if self.resampling not in {"stationary", "circular"}:
            raise ValueError("resampling must be 'stationary' or 'circular'")
        if self.resampling == "circular" and self.mean_block != int(self.mean_block):
            raise ValueError("circular resampling needs an integer block length")
        if self.studentize in rs.BLOCK_STUDENTIZE and self.resampling != "circular":
            raise ValueError("block studentisation requires circular resampling")

    @property
    def block(self) -> int | None:
        return int(self.mean_block) if self.resampling == "circular" else None

    @property
    def periods(self) -> int:
        return self.discovery + self.gap + self.assessment

    def windows(self):
        a0 = self.discovery + self.gap
        return slice(0, self.discovery), slice(a0, a0 + self.assessment)


@dataclass
class ArmOutcome:
    arm: str
    selected: np.ndarray  # candidate indices of the frozen family (length <= m)
    direction: np.ndarray  # +1 / -1
    rejected: np.ndarray  # bool
    abstained: np.ndarray  # bool
    lower_bound: np.ndarray  # one-sided (1 - alpha) lower bounds on oriented theta (NaN if none)
    simultaneous: bool  # whether lower_bound is simultaneous over the family
    status: str = "ok"
    seconds: float = 0.0
    provenance: list = field(default_factory=list)


# ------------------------------------------------------------------------------------------
# Shared pieces
# ------------------------------------------------------------------------------------------
def column_t(x: np.ndarray, kind: str):
    """Per-column t statistics: kind 'iid' or 'hac' (Newey–West, rule-of-thumb lag)."""
    k = x.shape[1]
    theta = x.mean(axis=0)
    se = np.array(
        [rs.iid_se(x[:, j]) if kind == "iid" else rs.newey_west_se(x[:, j]) for j in range(k)]
    )
    degenerate = (np.ptp(x, axis=0) == 0) | ~np.isfinite(se) | (se <= 0)
    with np.errstate(divide="ignore", invalid="ignore"):
        t = np.where(degenerate, np.nan, theta / np.where(degenerate, 1.0, se))
    return theta, se, t


def orient(t: np.ndarray, fixed: np.ndarray | None = None):
    """(strength, direction). Free candidates (fixed 0): strength abs(t), direction sign(t).
    Fixed-direction candidates: strength t * fixed (negative when the data point the other
    way), direction = fixed. NaN t stays NaN."""
    if fixed is None:
        fixed = np.zeros(t.shape, int)
    fixed = np.asarray(fixed, int)
    free = fixed == 0
    strength = np.where(free, np.abs(t), t * fixed)
    direction = np.where(free, np.sign(np.nan_to_num(t)), fixed).astype(int)
    return strength, direction


def rank_by_strength(t: np.ndarray, fixed: np.ndarray | None = None) -> np.ndarray:
    """Indices ordered by strength descending; degenerate (NaN) candidates last; stable."""
    strength, _ = orient(t, fixed)
    key = np.where(np.isfinite(t), -strength, np.inf)
    return np.argsort(key, kind="stable")


def freeze(
    t: np.ndarray,
    m: int,
    disc: np.ndarray | None = None,
    dedup_corr: float | None = None,
    fixed: np.ndarray | None = None,
):
    """Frozen family and direction. With dedup, keep one member per correlation cluster."""
    order = rank_by_strength(t, fixed)
    selected, provenance = [], []
    corr = None
    if dedup_corr is not None:
        with np.errstate(invalid="ignore", divide="ignore"):
            corr = np.corrcoef(disc, rowvar=False)
    for j in order:
        if not np.isfinite(t[j]):
            provenance.append({"candidate": int(j), "decision": "degenerate_in_discovery"})
            continue
        if len(selected) >= m:
            provenance.append({"candidate": int(j), "decision": "below_rank"})
            continue
        if corr is not None:
            dup = [s for s in selected if abs(corr[j, s]) >= dedup_corr]
            if dup:
                provenance.append({"candidate": int(j), "decision": "duplicate", "of": int(dup[0])})
                continue
        selected.append(int(j))
        provenance.append({"candidate": int(j), "decision": "frozen", "t": float(t[j])})
    sel = np.array(selected, dtype=int)
    _, direction = orient(t, fixed)
    return sel, direction[sel], provenance


class AssessmentVault:
    """One-shot access to the assessment rows, only for a frozen family."""

    def __init__(self, scores: np.ndarray):
        self._scores = scores
        self.opened = 0

    def open(self, selected: np.ndarray, direction: np.ndarray) -> np.ndarray:
        if self.opened:
            raise RuntimeError("assessment window already opened")
        if len(selected) != len(direction) or not np.all(np.isin(direction, (-1, 1))):
            raise RuntimeError("family must be frozen with a direction before assessment")
        self.opened += 1
        return self._scores[:, selected] * direction


def _bootstrap_arm(name, oriented, selected, direction, idx, cfg, provenance=None):
    stats = rs.bootstrap_statistics(oriented, idx, studentize=cfg.studentize, block=cfg.block)
    return ArmOutcome(
        name,
        selected,
        direction,
        rs.romano_wolf_reject(stats.t, stats.tstar, cfg.alpha),
        stats.degenerate.copy(),
        rs.simultaneous_lower_bounds(stats, cfg.alpha),
        True,
        provenance=provenance or [],
    )


def _empty(name, status, provenance=None):
    z = np.zeros(0, int)
    return ArmOutcome(
        name,
        z,
        z,
        np.zeros(0, bool),
        np.zeros(0, bool),
        np.zeros(0),
        False,
        status,
        provenance=provenance or [],
    )


# ------------------------------------------------------------------------------------------
# Arms
# ------------------------------------------------------------------------------------------
def run_arms(
    scores: np.ndarray,
    lookback: np.ndarray,
    cfg: ArmConfig,
    rng: np.random.Generator,
    arms=ARMS,
    fixed: np.ndarray | None = None,
):
    """Evaluate the requested arms on one market. Returns {arm: ArmOutcome}.

    ``fixed``: per-candidate fixed direction (0 = chosen on the data; see Candidate)."""
    if scores.shape[0] != cfg.periods:
        raise ValueError("market length does not match the arm configuration")
    dwin, awin = cfg.windows()
    disc, assess = scores[dwin], scores[awin]
    out = {}
    z = norm.ppf(1 - cfg.alpha)

    if "A" in arms:
        t0 = time.process_time()
        full = scores[: cfg.periods]
        theta, se, t = column_t(full, "iid")
        sel = rank_by_strength(t, fixed)[: cfg.frozen]
        sel = sel[np.isfinite(t[sel])]
        direction = orient(t, fixed)[1][sel]
        p = 2 * norm.sf(np.abs(t[sel]))
        out["A"] = ArmOutcome(
            "A",
            sel,
            direction,
            p < cfg.alpha,
            np.zeros(sel.size, bool),
            theta[sel] * direction - z * se[sel],
            False,
        )
        out["A"].seconds = time.process_time() - t0

    t0 = time.process_time()
    _, _, t_disc = column_t(disc, "hac")
    sel, direction, _ = freeze(t_disc, cfg.frozen, fixed=fixed)
    freeze_seconds = time.process_time() - t0

    if {"B", "C", "C_BH"} & set(arms):
        t0 = time.process_time()
        oriented = assess[:, sel] * direction
        theta, se, t = column_t(oriented, "hac")
        abst = ~np.isfinite(t)
        p = np.where(abst, np.nan, norm.sf(np.where(abst, 0.0, t)))
        lb = np.where(abst, np.nan, theta - z * se)
        base = time.process_time() - t0 + freeze_seconds
        live = ~abst
        if "B" in arms:
            out["B"] = ArmOutcome(
                "B",
                sel,
                direction,
                live & (np.nan_to_num(p, nan=1.0) < cfg.alpha),
                abst,
                lb,
                False,
                seconds=base,
            )
        for name, adjust, level in (
            ("C", mt.holm_adjusted, cfg.alpha),
            ("C_BH", mt.bh_adjusted, cfg.fdr_q),
        ):
            if name in arms:
                t1 = time.process_time()
                rej = np.zeros(sel.size, bool)
                rej[live] = adjust(p[live]) <= level
                out[name] = ArmOutcome(
                    name,
                    sel,
                    direction,
                    rej,
                    abst,
                    lb,
                    False,
                    seconds=base + time.process_time() - t1,
                )

    idx = None
    if {"D", "E"} & set(arms):
        if cfg.resampling == "circular":
            idx = rs.circular_block_indices(cfg.assessment, cfg.block, cfg.draws, rng)
        else:
            idx = rs.stationary_bootstrap_indices(cfg.assessment, cfg.mean_block, cfg.draws, rng)
    if "D" in arms:
        t0 = time.process_time()
        out["D"] = _bootstrap_arm("D", assess[:, sel] * direction, sel, direction, idx, cfg)
        out["D"].seconds = time.process_time() - t0 + freeze_seconds
    if "E" in arms:
        t0 = time.process_time()
        sel_e, dir_e, prov_e = freeze(t_disc, cfg.frozen, disc, cfg.dedup_corr, fixed)
        required = int(lookback[sel_e].max()) if sel_e.size else 0
        if cfg.gap < required:
            out["E"] = _empty("E", "ineligible_gap", prov_e)
        else:
            vault = AssessmentVault(assess)
            oriented = vault.open(sel_e, dir_e)
            out["E"] = _bootstrap_arm("E", oriented, sel_e, dir_e, idx, cfg, prov_e)
        out["E"].seconds = time.process_time() - t0
    # Production arms last, so their seed draw never changes the D/E index stream.
    wanted = [a for a in PRODUCTION_ARMS if a in arms]
    if wanted:
        from .adapters.production import ProductionEngine

        seed, data_seed = (int(v) for v in rng.integers(0, 2**63, size=2))
        data_seed += data_seed == seed  # the subject refuses a bootstrap seed among the roots
        oriented = assess[:, sel] * direction
        for name in wanted:
            t0 = time.process_time()
            if not sel.size:
                out[name] = _empty(name, "empty_family")
                continue
            eng = ProductionEngine(
                method=cfg.production_method,
                block=cfg.production_block,
                lag=cfg.production_lag,
                adjustment="romano_wolf" if name == "P" else "holm",
                dependence_span=cfg.production_span,
            )
            res = eng.run(
                oriented, alpha=cfg.alpha, draws=cfg.draws, seed=seed, data_seed=data_seed
            )
            status = "ok" if not res.abstained.any() else f"production_{eng.last.decision.value}"
            out[name] = ArmOutcome(
                name,
                sel,
                direction,
                res.rejected,
                res.abstained,
                res.lower_bounds if res.lower_bounds is not None else np.full(sel.size, np.nan),
                res.lower_bounds is not None,  # production max-T simultaneous bounds (API v1)
                status,
            )
            out[name].seconds = time.process_time() - t0 + freeze_seconds
    return out


def oriented_truth(theta: np.ndarray, outcome: ArmOutcome) -> np.ndarray:
    return theta[outcome.selected] * outcome.direction
