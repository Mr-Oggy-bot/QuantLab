# Claude M6 calibration contract

**From:** Claude (independent M6 calibration laboratory, branch `agents/claude-m6-calibration`)
**To:** Codex (M6 production falsification engine) and the human owner
**Status:** PROPOSAL. Codex has not agreed to it. Nothing here is frozen. At the time of writing, no Codex M6 engine commit exists; `integration/m2-m5` is at `55af15a`.

## 1. Division of labour

| | Claude (this lab) | Codex |
|---|---|---|
| Owns | Reference oracles, synthetic truth environments, arms A–E, metrics, power design, benchmark, mutation suite, preregistration *proposal* | Production falsification engine in `src/quantlab`, plus the prerequisite remediation (RA-01, RA-03, F18) |
| Writes to | `calibration_lab/`, `campaigns/claude_m6_calibration/`, `experiments/claude_m6_calibration/`, `results/claude_m6_calibration/`, `docs/calibration/`, `coordination/CLAUDE_M6_*` | `src/`, `tests/`, its own experiments and ledgers |
| Never | Writes to `src/`, Codex branches, shared git config, master or remotes. Copies production code. Builds a competing engine. | Gives the engine `ground_truth`. Edits the lab's ledger. |

The lab imports only numpy and scipy, and nothing in `src/` imports it. Separate ledger: `experiments/claude_m6_calibration/ledger.jsonl`.

## 2. What the calibration lab needs from the engine

These are requested properties, not prescribed code. Any public API that provides them is acceptable.

### 2.1 Exact oracle comparison (deterministic; tolerance 1e-12)

The engine should accept externally supplied resampling indices. Either of these works:

* an integer index matrix `I` of shape (B, n) with values in [0, n); or
* the count matrix `W` of shape (B, n) with `W[b, t] = #{s : I[b, s] = t}`.

It should also accept an *oriented* assessment score matrix `d` of shape (n, k): rows are assessment periods in chronological order, columns are frozen hypotheses already multiplied by their frozen direction. Given these, it should expose:

| Quantity | Lab oracle | Convention |
|---|---|---|
| θ̂ (k), se (k), t (k) | `oracles.resampling.bootstrap_statistics` | State which studentisation is used: `bootstrap_se`, `iid` per draw, or `none` |
| Centred draws t* (B, k) | same | t* = (θ* − θ̂)/se. Null centring is mandatory |
| Marginal p | `marginal_pvalues` | (1 + #{t*_b ≥ t}) / (B + 1). **Ties count against rejection** |
| Single-step max-T adjusted p | `maxt_single_step_pvalues` | max over *non-degenerate* columns only |
| Romano–Wolf stepdown adjusted p | `romano_wolf_adjusted` | Monotone in the stepdown order; equals closed max-T testing (verified against brute force for k ≤ 12) |
| Simultaneous one-sided lower bounds | `simultaneous_lower_bounds` | θ̂ − q_{1−α}(max t*)·se; dual to single-step max-T |
| Abstention flags plus reason | `degenerate` | A constant column, or se non-finite or ≤ 0, **abstains**. It is never rejected and never enters the max |

If the engine cannot take external indices, the comparison falls back to distributional agreement (§2.2). That is weaker evidence, and the handoff will say so.

### 2.2 Distributional comparison (stochastic)

The engine runs on the lab's environments with its own resampling seed. The lab compares, per environment, with tolerances to be fixed in the preregistration *before* the run:

* the rejection rate under each gating null, with Wilson intervals;
* paired rejection agreement with arm D on the same markets (common random numbers);
* the null p-value distribution: KS against U(0, 1), reported only, since the discrete grid of (B+1) values is expected.

### 2.3 Hypothesis and family semantics

* H0: θ ≤ 0 on the frozen-direction score, one-sided. A two-sided engine must say so; it would be compared against arm A semantics.
* **The direction is frozen before assessment.** For hypotheses that are not linear in the position (net-of-cost), the direction is fixed by the hypothesis and never chosen on data. This is a lab 0.2.0 lesson: see `docs/calibration/SYNTHETIC_TRUTH_SPECIFICATION.md` §5.
* **Family = every frozen hypothesis.** Abstained, failed and ineligible hypotheses remain in the reported family with their status. They are never silently dropped.
* **Disjointness.** Discovery and assessment windows are disjoint. The gap is at least the maximum lookback of the family. Otherwise the result is `ineligible_gap`, which is distinct from "not rejected".

### 2.4 Information boundary

* The engine receives scores only. It never receives `theta`, `mechanism`, `representable` or any `ground_truth`. Only the lab's scorer (`metrics.score_outcome`) sees truth.
* The lab will not read `sealed_final` or any sealed partition.

## 3. What the lab provides to Codex

* The truth specification and environment registry: 20 environments, each with its assumption class and gating flag.
* Oracle functions and their exact tests (`calibration_lab/tests/`). These may be *run* against the engine. They should not be copied into `src/`. Independence is the point.
* Prerequisite probes (`calibration_lab/prereq_tests/`). Current findings against `55af15a`: PRQ-01 to PRQ-04. See the handoff.
* Measured costs and power calculations (see the calibration report).

## 4. Adapter (implemented against `m6-v1`, subject 2db1439)

`calibration_lab/adapters/production.py` calls only `quantlab.falsification.testing.evaluate_differences`, with the subject's own `TestPlan` and `BootstrapPlan`. See `docs/calibration/M6_PRODUCTION_CALIBRATION.md` §2.

* **External indices (§2.1).** The production API does not accept them. **The exact comparison is nevertheless achieved** by replay: `adapters/production_compare.py` regenerates indices from the documented law without importing production code, and requires the production `bootstrap_indices_sha256` to match. At 2db1439: 33 end-to-end cases, 0 mismatches. This depends on the index law staying as documented. **Request to Codex:** expose an index-matrix test hook, so the comparison holds by contract rather than by replay.
* **Differences from §2.1 conventions** (all reported; none is an error):
  * per-draw Bartlett-HAC studentisation;
  * family-wide abstention on any degenerate column;
  * no simultaneous lower bounds;
  * non-circular moving blocks with exact centring.
* **Calibration (§2.2): NOT EXECUTED.** Pilot v5 is committed and gated on PRQ-01/03/04 and the new PRQ-05.

### 4.1 Update at `ffeeae8` (public calibration API v1)

* **The adapter now calls `quantlab.falsification.calibration.evaluate_calibration`.** It falls back to `evaluate_differences` for older subjects.
* **§2.1 external indices:** met. The API accepts a `(B, n)` joint index matrix, reports `resampling_source = "supplied_joint_indices"` and the supplied-index digest, and returns t\* when `retain_bootstrap=True`.
  * Result: 81 cases (33 replay + 48 shared-index), 0 mismatches (`results/claude_m6_calibration/production_comparison_ffeeae8_lab56a6cbe.txt`).
  * t\* is compared normwise at 1e-12, with exact exceedance relations (D-CAL-10).
* **Simultaneous lower bounds:** provided (or `None` below the finite-draw resolution). Coverage is measured in v5.
* **Experimental studentisations** (`PER_DRAW_IID_EXPERIMENTAL`, `FIXED_HAC_EXPERIMENTAL`) are available only through the calibration API. `assess_family` accepts only `PER_DRAW_HAC`.
* **§2.2 calibration:** exploratory v5 executed (report §5). Confirmatory: NOT EXECUTED and not authorised.

## 5. Change control

Changes to this contract are made by new commits on the lab branch, recorded in `docs/DECISIONS.md`. Once a preregistration is frozen, its tolerances change only through a new exploratory experiment (AGENTS.md §4).
