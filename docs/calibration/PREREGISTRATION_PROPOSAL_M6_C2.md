# PROPOSED preregistration: M6 confirmatory calibration of the production engine (C2)

> **DRAFT. NOT FROZEN. NOT A PREREGISTRATION.** This revises the C1 proposal ([`PREREGISTRATION_PROPOSAL_M6_C1.md`](PREREGISTRATION_PROPOSAL_M6_C1.md), kept unchanged as history). It follows the owner's approved research decisions of 2026-12-06. **It must not be frozen until the production pilot (v5) has been run and reviewed**, and v5 is itself gated on the prerequisite blockers (§9). Every number below traces to a recorded command output under `results/claude_m6_calibration/` or a manifest run_id. All pilot evidence cited is **exploratory**.

Machine-readable companion: [`campaigns/claude_m6_calibration/PROPOSED_c2_confirmatory.toml.draft`](../../campaigns/claude_m6_calibration/PROPOSED_c2_confirmatory.toml.draft).

## 0. What changed from C1, and why

| Item | C1 | C2 | Reason |
|---|---|---|---|
| Subject | "no API yet" | `quantlab.falsification.testing.evaluate_differences` (contract `m6-v1`) at a commit **to be named at freeze** (2db1439 or a successor that fixes PRQ-01/03/04) | API committed at 2db1439 |
| Gating null families | N1–N7 | **N1–N8** | N8 (overlapping horizon) is the first gating null whose scores are not martingale differences. Without it a studentiser valid only for MDS scores could pass |
| E1 | ≤ 0.08 per family | **≤ 0.08 per family; every family must pass individually** | Decision 4 and 6 |
| E2 | ≤ 0.065 pooled | **≤ 0.065 pooled, supplementary: it can only fail a run, never rescue a failing family** | Decision 5 and 6 |
| Reference arm D | `bootstrap_se` and `iid` | Reported as **comparators only**. The finding that D over-rejects stays an exploratory finding (Decision 1). Per-draw studentisers stay experimental (Decision 2) | |
| Seeds | "new seed at freeze" | **Rule-derived confirmatory seed** (§6) | Removes any freedom to choose it |
| Abstention | not specified | **Explicit rules** (§7) | Production abstains family-wide on numerical failure |

## 1. Subject, comparators and parity

* **Subject.** The production engine with a production `BootstrapPlan` fixed at freeze: method, block length `l`, Bartlett lag `q`, `B`. The proposal is moving blocks. **`l` and `q` are chosen from the v5 development pilots (seed 6062026) and frozen before the confirmatory seed is derived.** They are not tuned on confirmatory seeds. Candidate values: (l, q) ∈ {(5, 2), (10, 5), (25, 12)}; v5 measures all three.
* **Adjustment.** `Adjustment.ROMANO_WOLF` is the primary subject. `Adjustment.HOLM` on the same production bootstrap marginals (arm P_HOLM) is a secondary subject and the paired relative-power comparator.
* **Comparators on the same markets (common random numbers):** arm C (Holm, HAC normal), arm D (lab reference stepdown, stationary bootstrap, shared bootstrap SE) and arm D with `iid` per-draw studentisation. Comparators are **never** a pass criterion. The subject is judged against truth.
* **Parity.** Every arm sees the same frozen family (same discovery data, same selection, same directions), the same assessment rows and the same `B`. Production draws its own indices from its own seed, so the subject and D do not share bootstrap indices. They share markets, not draws.

## 2. Exact null definitions (gating families)

For every family, H0_j: θ_j = E[d_{t,j}] ≤ 0 for each frozen hypothesis j. Here d is the frozen-direction score supplied to `evaluate_differences` as the time-row difference matrix. Every gating null has θ_j = 0 exactly for every offered candidate (truth specification §3). DGP parameters are as committed in `calibration_lab/environments.py` at the freeze commit.

| Family | Dependence feature | Why θ = 0 | Class |
|---|---|---|---|
| N1_iid_gaussian | independent rows | s ⟂ r | supported |
| N2_factor | cross-sectional (common factor) dependence; cross-hypothesis dependence | s ⟂ r | supported |
| N3_garch | conditional heteroskedasticity (GARCH(1,1), finite 4th moment) | s ⟂ r | supported |
| N4_heavy_tails | t(3) × t(4): finite variance, infinite 4th moment of d | s ⟂ r | supported_slow |
| N5_persistent | persistent predictors (AR(1), φ = 0.98) | MDS | supported_slow |
| N6_stambaugh | persistent predictor with innovation correlation −0.805 with returns | MDS | supported_slow |
| N7_redundant | near-duplicate hypotheses (strong cross-hypothesis dependence) | s ⟂ r | supported |
| N8_overlapping_horizon | serial correlation in d (overlapping h = 5 targets, φ = 0.9) | s ⟂ r | supported |

**Never gating:** S1 break, S2 regime, S3 in-sample demeaned (report-only stress).

## 3. Decision criteria (fixed before the run)

### 3.1 Error control (subject P, primary setting)

* **E1 (per family, every family).** For each of the 8 gating nulls, the Wilson 95% upper bound of the FWER over R = 2000 replications is ≤ **0.08**. **One failing family fails the run.**
* **E2 (pooled, supplementary).** The pooled gating-null FWER over 8 × 2000 = 16 000 replications has a Wilson upper bound ≤ **0.065**. A run must pass both. E2 can never compensate for an E1 failure (Decision 6).
* **CI assumptions.** Replications are independent by construction: each (family, replication) pair has its own `SeedSequence([root, crc32(family), r])` stream. The Wilson interval assumes a binomial count of independent Bernoulli family-wise errors with a common rate inside one family. Different families use disjoint seed streams, so their counts are independent. **What is not independent:** every family is tested by the same code, so a systematic defect affects all of them. The independence below concerns sampling variation only.

### 3.2 Operating characteristics (exact; `calibration_lab.design` §8, file `results/claude_m6_calibration/design_calculations_0e196e4.txt`)

| True FWER in every family | 0.040 | 0.050 | 0.055 | 0.060 | 0.065 | 0.070 | 0.080 |
|---|---|---|---|---|---|---|---|
| E1, one family (R = 2000) | 1.000 | 1.000 | 0.994 | 0.938 | 0.725 | 0.384 | 0.024 |
| E1, all 8 families | 1.000 | 0.999 | 0.954 | 0.598 | 0.076 | 0.000 | 0.000 |
| **Joint acceptance P(E1 and E2)** | 1.000 | **0.999** | 0.954 | 0.521 | 0.013 | 0.000 | 0.000 |

* **One bad family among seven at 0.05 (R = 2000):** P(accept) = 0.937 if it is at 0.06, **0.383 at 0.07, 0.024 at 0.08, 0.000 at 0.09**. With the other seven at 0.04 instead of 0.05 the figures are the same to three decimals (0.938, 0.384, 0.024), so **a well-behaved pool cannot conceal a failing family.**
* **What this does not mean.** The bounds are empirical tolerances, not proof of exact 0.05 control. A procedure at a true 0.06 in every family is accepted about half the time (0.521). The design detects over-size of about 2 percentage points in a single family with high probability, and cannot tell 0.050 from 0.055.
* **R = 1000 is too small:** joint acceptance of a correct procedure (0.05 everywhere) would be only 0.794. R = 3000 would raise P(accept | 0.06 everywhere) to 0.839, which is less discriminating. R = 2000 is retained (Decision 3).

### 3.3 Power: absolute and relative, both required

* **P1 (absolute).** A1_moderate: power_any(P) ≥ 0.90 (point estimate).
* **P2 (absolute).** A6_mixture: mean mechanism recovery ≥ 0.90.
* **P3 (absolute).** A2_interaction (offered): power_any(P) ≥ 0.90.
* **P4 (relative, paired).** On A1_moderate, A3_redundant_true, A4_incremental and A6_mixture: the paired 95% lower bound of power_any(P) − power_any(C) is ≥ −0.02. The bound is computed over replications, using Newcombe's paired method or a replication bootstrap; the method is fixed at freeze. The same criterion applies to P − P_HOLM.
* **Declared limitation, never a criterion:** A1_weak (IC 0.02). Predicted power 0.18–0.56; pilot D 0.195. This **weak-signal power limitation is preserved** (Decision 7). No threshold may be added after execution.
* **Pilot values that must not set thresholds:** P1–P3 thresholds are the C1 values, set before any production pilot. v5 results may lead to a *documented* revision before freeze, but never to a threshold equal to an observed pilot value.

### 3.4 Information discipline (deterministic, pass/fail)

* The engine never receives truth.
* Discovery never reads assessment rows.
* The production arm's seed draw never perturbs the reference arms' streams (`test_production_arms_do_not_perturb_reference_arms`).
* The registered run refuses an unpinned or unclean subject (`subject_provenance`).
* The lab mutation suite is fully killed at the freeze commit.

## 4. Frozen family and size limits

* m = 20 frozen hypotheses. This equals the production cap `MAX_TESTS = 20`; the C1 m = 50 sensitivity is impossible against production and becomes a lab-only stress case.
* n_d = n_a = 1000, gap 5, N = 10 instruments, pool K = 50, α = 0.05, q_FDR = 0.10.
* Production caps: n ≤ 8192 rows, B ≤ 4999, lag ≤ 64. Moving or stationary plans need n ≥ max(20, 4l, 2(q + 1)).
* `dependence_span` is declared as 0 for every family. The lab supplies differences without a registered span; N8's true span is 4. **This is a deliberate test of the procedure under its declared design.** A setting where the caller declares span 4 for N8 is a secondary setting.

## 5. Choice of B

* **B = 999.** α(B + 1) = 50 is an integer, so the plus-one p-value has an exact level-α rejection region in the finite-B test.
* The Monte Carlo resolution is 1/1000.
* The per-p-value Monte Carlo SD at p ≈ 0.05 is about √(0.05 · 0.95 / 1000) ≈ 0.0069. This randomness enters the replication-level decision, and is therefore *inside* the measured FWER rather than added on top of it.
* The production cap is 4999. v5 measures B = 499 against 999 on the same markets (config `pilot_v5_B499`). If the FWER or power difference is within Monte Carlo error, 999 is retained on cost grounds.
* Literature on the number of bootstrap replications (Davidson & MacKinnon) is **not verified** here and is not relied on.

## 6. Seeds: development and confirmatory, independent

* **Development seed:** 6062026, used by every pilot v1–v5. It is spent: it must never be used for a confirmatory run.
* **Confirmatory seed rule (no human choice):** after the frozen TOML is committed with `root_seed = "DERIVED"`, the confirmatory root seed is `int(SHA-256("QuantLab M6 C2 confirmatory" ‖ freeze_commit_hash_hex)[:16], 16) mod 2^63`. The rule is computed and recorded in `docs/DECISIONS.md` before launch. It cannot be re-derived after seeing results, because the freeze commit precedes the run.
* **Independence of streams:** each (family, replication) uses `SeedSequence([root, crc32(family), r])`, which spawns market and bootstrap-arm streams. The production bootstrap seed and the declared data seed are drawn from the bootstrap-arm stream after the D/E indices. The subject refuses a bootstrap seed that appears among the data seed roots.

## 7. Failure and abstention reporting rules

* **Family abstention** is any production decision other than `inconclusive`: `numerical_failure`, `unsupported_inference`, `insufficient_data` or `invalid_input`. It counts as **no rejection**, so it can never create a false rejection. **The abstention rate is reported per family with its Wilson interval.**
* **Abstention may not buy a pass.** If any gating family has an abstention Wilson upper bound > 0.01, that family's E1 result is reported as **inconclusive**, and so is the run, regardless of its FWER. The same applies to power criteria: power counts abstentions as failures to detect.
* **Infrastructure failures** (a crash, `run_failed` in the ledger) are recorded and kept. A rerun is a new run with the same frozen configuration and seed. Both are reported, and a rerun is allowed only for a documented infrastructure cause.
* **Every** environment, arm and secondary setting in the frozen configuration is reported, whether it passes or fails. Nothing is dropped after execution.

## 8. Runtime and budget

**To be completed from the production benchmark** in [`M6_PRODUCTION_CALIBRATION.md`](M6_PRODUCTION_CALIBRATION.md) §6 and v5 manifests.

## 9. Preconditions for freezing (all required)

1. PRQ-01, PRQ-03 and PRQ-04 are fixed by Codex and **independently re-verified** by this lab's probes on Windows and Linux. This includes the M6 variant of PRQ-01 (`test_prereq_m6_assessment.py`).
2. The v5 production pilots have been run (development seed) and reviewed by the owner.
3. (l, q) and B are fixed from v5, with the reasoning recorded.
4. Exact production/oracle comparison (`python -m calibration_lab.compare_production`) passes at the frozen subject commit.
5. The lab mutation suite is fully killed at the freeze commit.
6. The owner signs off; the frozen TOML hash and the derived seed are recorded in `docs/DECISIONS.md`.

**The full confirmatory campaign is not authorised by this proposal.** It requires separate authorisation (Task 6).
