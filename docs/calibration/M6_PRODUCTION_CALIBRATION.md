# M6 production calibration: preparation report

**Branch:** `agents/claude-m6-production-cal`, a successor checkpoint created from `agents/claude-m6-calibration` at `edd3681`; that branch is preserved unchanged. Lab version 0.5.0.
**Subject:** the Codex M6 engine on `integration/m2-m5`.
* First examined at `2db1439` ("Record the M6 candidate engine and verification evidence"), contract `m6-v1`. Those sections are kept as recorded.
* Now examined at the remediated implementation checkpoint `ffeeae8403f1b52ec781c3558501ca663ecaf5cc`, with public calibration API v1. The evidence and handoff checkpoint is `3da9e74`, and the handoff is `coordination/CODEX_M6_CALIBRATION_READY.md`.
**Status:** **M6 is NOT accepted.**
* At `2db1439` the status was: "compared exactly, not calibrated; v5 NOT EXECUTED (blockers unresolved)". That record is kept in §1.A and §5.
* At `ffeeae8`:
  * the blockers are independently resolved (§1.0);
  * the exact comparison passes with shared indices (§3.0);
  * the P-02 abstention has been measured end-to-end (§3.1);
  * the **exploratory** v5 production pilots have been run (§5, development seed, R = 500).
* No confirmatory run. M7 not started. The independent recommendation is in §8.

Every number below cites a recorded command output under `results/claude_m6_calibration/` or a manifest run_id under `experiments/claude_m6_calibration/`.

## 1. Independent verification of the prerequisite remediation (Task 1)

### 1.0 At ffeeae8 (this session)

Probe suite: `calibration_lab/prereq_tests` at lab `ebcfc8b`. It ran against a clean clone of the subject at `ffeeae8` (STATUS_BEFORE 0 changed paths). Each finding is a **strict** xfail, so a fix shows up as an XPASS failure.

| Finding | Windows, long-path TEMP (`prereq_probes_windows_ffeeae8_labebcfc8b_longtemp.txt`) | Ubuntu 24.04 / WSL2 (`prereq_probes_linux_ffeeae8_labebcfc8b.txt`) | Status at ffeeae8 |
|---|---|---|---|
| PRQ-01: extra column, unused column rescaled, unused column removed, used column rescaled | 4 strict XPASS (now refused) | 4 strict XPASS | **Resolved** (independently observed) |
| PRQ-05: PRQ-01 in the M6 `assess_family` path | 4 strict XPASS | 4 strict XPASS | **Resolved** |
| PRQ-03: Windows DLLs directory refused by F18 | 2 strict XPASS | n/a | **Resolved**, with the PRQ-06 caveat below |
| PRQ-04: Ubuntu `sitecustomize` refused by F18 | n/a | the F18 tests that failed at 2db1439 now pass | **Resolved** |
| F18 untracked / git-ignored module refusal | passes | passes (observable now that PRQ-04 is fixed) | holds |
| M5-05 directional consistency | passes | passes | holds |
| RA-02 links | 23 checked, 0 untracked | 23 checked, 0 untracked | holds |

* Summary lines:
  * Windows: `10 failed, 24 passed in 33.73s`. All 10 failures are the strict XPASSes listed.
  * Linux: `8 failed, 26 passed in 13.68s`. All 8 failures are strict XPASSes.
* After this verification the xfails were converted into plain regression tests, and each conversion carries a history comment (lab `56a6cbe`).
* **New residual: PRQ-06 (Low, fail-closed).**
  * The first Windows run used the default TEMP, which is an 8.3 short path (`C:\Users\WIBBLE~1\...`). It gave `9 failed, 23 passed, 2 xfailed`, and the PRQ-03 cases still failed (`prereq_probes_windows_ffeeae8_labebcfc8b.txt`).
  * Cause: F18 compares `os.path.abspath` with `Path.resolve`. A tracked file reached through a short-path alias is therefore refused as untracked.
  * It is fail-closed: it refuses legitimate runs and admits nothing.
  * The probe runner now resolves the clone path. A dedicated probe was added, `test_f18_tracked_clean_run_through_a_short_path_alias_is_accepted`, as a non-strict xfail on win32.
* **Unchanged:** PRQ-02 (Low; code exec'd from a string is not seen by F18).
* **Decision.** PRQ-01, PRQ-03, PRQ-04 and PRQ-05 were independently resolved. This satisfied the condition for launching the v5 exploratory pilots.

### 1.A At 2db1439 (historical, as recorded)

The task statement said Codex was fixing PRQ-01, PRQ-03 and PRQ-04. **Commit 2db1439 does not change the code those findings concern.** Its PROGRESS entry pins the prerequisites at `55af15a` and re-runs the original RA-01/RA-03 nodes from `72db8ac` with `--runxfail`. Those nodes do not contain the PRQ-01 cases.

| Finding | Windows (`prereq_probes_windows_2db1439_lab7805346.txt`) | Ubuntu 24.04 / WSL2 (`prereq_probes_linux_2db1439_lab7805346.txt`) | Status at 2db1439 |
|---|---|---|---|
| PRQ-01 (RA-03 fingerprint): extra column, unused column rescaled, unused column removed, used column rescaled | 4 strict xfails hold | 4 strict xfails hold | **Open** |
| PRQ-01, reordered columns | refused (passes) | refused (passes) | not a bypass |
| PRQ-03 (Windows DLLs directory refused by F18) | 2 strict xfails hold | n/a | **Open** |
| PRQ-04 (Ubuntu `sitecustomize` refused by F18) | n/a | 4 failures: `untracked or external executable experiment input: /usr/lib/python3.12/sitecustomize.py` | **Open** |
| F18 untracked / git-ignored module refusal | passes | cannot be observed: every run is refused first (PRQ-04) | blocked by PRQ-04 |
| M5-05 directional consistency under the partitioned `assess` interface: (+,+), (−,−), (+,−), (−,+), below-floor, non-assessment refusal | passes | passes | **Holds** |
| RA-02 links | 23 checked, 0 untracked | 23 checked, 0 untracked | holds |

Summary lines: Windows `21 passed, 6 xfailed in 5.99s`, PYTEST_EXIT 0. Linux `4 failed, 19 passed, 4 xfailed in 3.54s`, PYTEST_EXIT 1.

### 1.1 New: PRQ-01 reaches the M6 assessment path (PRQ-05)

For partitions without a `PartitionPlan`, `family.assess_family` refuses overlap through `PartitionBoundary.require_disjoint`. That check compares the same all-field row fingerprints as RA-03. The probe `calibration_lab/prereq_tests/test_prereq_m6_assessment.py` freezes a family using the subject's public API only. It then presents the discovery or the validation rows as assessment data.

* Identical reuse: **refused** (INVALID).
* Reuse with the used signal rescaled ×3, or with one extra signal column: **assessed** (4 strict xfails).

From `prereq_m6_assessment_windows_2db1439.txt`:

```
discovery extra_signal_column inconclusive effect 1.1106 adj_p 0.0125
validation extra_signal_column inconclusive effect 0.9235 adj_p 0.0125
```

The discovery rows, reused with one irrelevant extra column, produce an adjusted p-value that meets α = 0.05. This is the in-sample reuse M6 exists to prevent.

* **Scope.** It affects designs that use independent ordinal (unplanned) partitions, which the specification names as a supported design option ("independent synthetic partitioning"). Chronological partitions with a plan are checked by time order instead and are not affected.

### 1.2 Leakage and provenance review of the new M6 code (read-only)

* **No route found from ground truth into the engine.** `evaluate_differences` receives only the difference matrix and a plan.
* The validation fit uses validation labels only. Assessment rows are read once, after freezing.
* The bootstrap seed must differ from the data seed roots, and is refused otherwise.
* `freeze_family` binds the anchored ledger snapshot and the search receipts. `verified_ledger_bytes` is a refactor of `verify_ledger` with a byte bound; the chain logic is unchanged.
* **Not reviewed:** `economic.py` (SPA adapter), beyond the specification text.

## 2. Production interface and adapter (Task 2)

**Public API used:** `quantlab.falsification.testing.evaluate_differences(differences, TestPlan, seed_roots=...)`. Also `romano_wolf` and `adjust_pvalues` for kernel checks.

**Adapter:** `calibration_lab/adapters/production.py`. It builds the subject's own `BootstrapPlan` and `TestPlan`, calls the API and maps the `TestResult` onto the lab's `EngineResult`. **It does not copy or modify production code, and it does not substitute the lab's procedure.**

| Production property | Lab handling |
|---|---|
| **Statistic.** T = √n·mean/√LRV. LRV is the Bartlett HAC with lag q, recomputed in every bootstrap draw (per-draw studentisation) | studentisation mode `hac_bartlett_per_draw` |
| **Resampling.** Moving blocks (non-circular, truncated last block, exact position-weighted centring), stationary bootstrap, or iid reference | `production_method` |
| **No external index matrix.** Indices come from `PCG64(seed)` | replayed independently and checked against the production SHA-256 index digest (§3) |
| **Decision.** Always `inconclusive` pending calibration; `meets_alpha` = adjusted p ≤ α | `rejected = meets_alpha` |
| **Abstention.** Any degenerate column or non-finite draw makes the **whole family** a `numerical_failure` | family abstention, `status = production_<decision>` (the lab's D abstains per column) |
| **Caps.** m ≤ 20, n ≤ 8192, B ≤ 4999, q ≤ 64, q < l, n ≥ max(20, 4l, 2(q+1)) | m = 20 throughout |
| **No simultaneous lower bounds** | coverage is not available for arm P |

**At ffeeae8, the adapter uses public calibration API v1** (`quantlab.falsification.calibration.evaluate_calibration`). Three rows of the table above no longer hold:

* **External indices.** The API accepts a `(B, n)` joint index matrix, and the diagnostics report `resampling_source = "supplied_joint_indices"` and the digest of the supplied indices. P-06 is resolved.
* **Simultaneous lower bounds.** The API returns them, or `None` when α is below the finite-draw resolution. Arm P now reports coverage. P-07 is resolved.
* **Experimental studentisation modes.** `PER_DRAW_IID_EXPERIMENTAL` and `FIXED_HAC_EXPERIMENTAL` are available through the calibration API. `assess_family` refuses every mode except `PER_DRAW_HAC`.

The adapter falls back to `testing.evaluate_differences` when the API is absent, as it is at 2db1439.

**Harness integration (lab 0.5.0):** arms P (production Romano–Wolf) and P_HOLM (production Holm on its bootstrap marginals).

* Both run on D's frozen family. Their seed is drawn after D/E's indices, so the reference arms are bit-identical with or without them (`test_production_arms_do_not_perturb_reference_arms`).
* A config that requests them must name `subject_commit`. A registered run refuses unless `QUANTLAB_SUBJECT_SRC` is at that commit, has no modified, untracked or git-ignored `.py` files, and is the module actually imported (`subject_provenance`). The subject's provenance is recorded in the manifest.

## 3. Numerical production/reference comparison

`python -m calibration_lab.compare_production` was run at lab `85603d4`, subject `2db1439` (clean clone). Output: `production_comparison_2db1439_lab85603d4.txt`.

* **Independent recomputation.**
  * Indices are regenerated from the documented law without importing the M1 generators.
  * The moving-block centre is computed by brute force over every start position.
  * The lab oracle supplies `newey_west_se`, the marginal p-values, the stepdown and Holm.
* **Kernel checks:**
  * the contract's stepdown example (observed (3, 2, 2) → 3/5 each);
  * the lab's hand fixtures with finite statistics;
  * 200 random Holm vectors.
  * Result: `KERNEL CHECKS mismatches=0`.
* **End-to-end:** 4 environments (N1, N3, N8, A1_moderate) × 4 plans (moving 10/5, stationary 10/5, moving 5/2, iid) × 2 adjustments (Romano–Wolf, Holm), n = 600, m = 20, B = 199, plus N8 at n = 1000, B = 999. Result: **`RESULT 33 end-to-end cases, 0 mismatches (rtol 1e-12; p-values and index digests exact)`**.
  * **Every production index digest equals the digest of the independently regenerated indices.**
  * The largest relative difference in effect, SE or statistic is 5.65e-14.
* **The comparison can fail:**
  * `test_production_comparison_detects_wrong_law` (wrong lag → statistic mismatch; wrong index law → digest mismatch);
  * conformance fails for three deliberately broken engines (`test_conformance_detects_broken_engines`);
  * mutant `conformance_accepts_engine_without_external_indices`.
* **What it establishes:** the production kernel computes what the contract says. **What it does not establish:** calibration. Agreement with a recomputation says nothing about size or power.
* **Reference arm comparison.** The lab's reference D (stationary bootstrap, shared or `iid` per-draw SE) is a *different procedure*. It is retained as a comparator in v5 on the same markets. It is not expected to match P numerically.

### 3.0 At ffeeae8: replay and shared-index comparison

* **Run.** `python -m calibration_lab.compare_production` at lab `56a6cbe`, against a clean clone of subject `ffeeae8`. Output: `production_comparison_ffeeae8_lab56a6cbe.txt`.
* **Result.**
  * `KERNEL CHECKS mismatches=0`
  * **`RESULT 81 end-to-end cases, 0 mismatches (rtol 1e-12; p-values and index digests exact)`**
* **The 81 cases:**
  * the 33 replay cases above;
  * 48 shared-index cases, made of 4 environments (N1, N3, N8, A1_moderate) × 3 index laws (lab stationary bootstrap with mean block 10, lab circular block 10, iid) × 2 studentisations × 2 adjustments.
* **What the shared-index cases compare.** Production is fed the lab's own index matrix.
  * **Per-draw Bartlett HAC** is compared with the independent recomputation on the same indices: t, t*, marginal and adjusted p-values, and decisions.
  * **Per-draw iid (experimental)** is compared with the lab's `ReferenceEngine(studentize="iid")`: t, t*, p-values, decisions, and, for Romano–Wolf, the simultaneous lower bounds.
  * In every case production reported `supplied_joint_indices` and the digest of the lab's matrix.
* **Comparison-metric correction (not a statistical threshold).**
  * The first attempt reported `48 mismatches`, all in t*: `production_comparison_ffeeae8_attempt1_elementwise_tstar.txt`, kept.
  * The cause was an ill-conditioned metric, not a disagreement. Centred bootstrap draws pass through 0, so the elementwise relative error is unbounded there. The largest absolute difference was 7.5e-15, reported as a relative error of 3.3e-11 at a draw of 2.1e-5.
  * The same 1e-12 tolerance is now applied **normwise** (max|a−b| / max|b|). The largest per-case worst relative difference recorded across the 48 cases is 2.08e-13; for t*, this is the normwise value. In addition, the exceedance relations t*_bj ≥ t_j, which are all the p-values use, must agree **exactly**. Both are recorded in D-CAL-10.
  * The p-value, decision and digest checks were unchanged.

### 3.1 Policy difference with consequences: family-wide abstention on a zero column

* A single all-zero column makes production return `numerical_failure` for the whole family. A family that detects its true signal (column 0, mean 0.5) with one unrelated zero column has **0 rejections** (`production_zero_column_abstention_2db1439.txt`).
* In the production predictive adapter, a candidate whose constrained validation slope is 0 on **every** asset has d ≡ 0. The specification acknowledges this ("the family abstains and remains visible").
* **Derived, not measured.** This assumes independent slope signs that are symmetric under the null. Then each null candidate has probability 0.5^A of being zeroed, and the family abstains with probability 1 − (1 − 0.5^A)^k. For k = 20:

  | A (instruments) | 1 | 2 | 3 | 5 | 10 |
  |---|---|---|---|---|---|
  | P(family abstains) | 1.000 | 0.997 | 0.931 | 0.470 | 0.019 |

  Cross-asset dependence would raise these probabilities.
* **Consequence:** in few-instrument designs, the end-to-end predictive path would abstain almost always under the null, and the same holds for any family containing null candidates (so also under mixed alternatives). Its power would collapse without any error being visible as a rejection.
* **End-to-end measurement at subject `ffeeae8` (executed this session).**
  * Command: `PYTHONPATH=<subject ffeeae8 clean clone>/src python -m calibration_lab.e2e_abstention OUT 500` at lab `1bdce9b`.
  * Output: `results/claude_m6_calibration/e2e_abstention_ffeeae8_lab1bdce9b.txt`, with the provenance header in `.header`. Wall time 3412.5 s.
  * Design, fixed before running and stated in the module docstring:
    * three independent synthetic markets (discovery, validation, assessment), each T = 300;
    * 20 iid N(0, 1) signals; r = 0.2·e, plus 0.02·signal0 under "alt";
    * exhaustive terminals-only search, then `freeze_family` (k = 20, moving block l = 10, q = 5, B = 199), then `assess_family`;
    * R = 500 per cell, development seed 6062026.

  | A | scenario | P(≥1 zeroed) | P(family abstains) [Wilson 95%] | abstain ⇔ ≥1 zeroed | FWER [Wilson 95%] | power (signal0 rejected) | derived P(abstain) |
  |---|---|---|---|---|---|---|---|
  | 1 | null | 1.000 | 1.000 [0.992, 1.000] | 500/500 | 0.000 [0.000, 0.008] | — | 1.000 |
  | 1 | alt | 1.000 | 1.000 [0.992, 1.000] | 500/500 | 0.000 | 0.000 | 1.000 |
  | 2 | null | 0.998 | 0.998 [0.989, 1.000] | 500/500 | 0.000 | — | 0.997 |
  | 2 | alt | 0.998 | 0.998 [0.989, 1.000] | 500/500 | 0.000 | 0.000 | 0.997 |
  | 3 | null | 0.944 | 0.944 [0.920, 0.961] | 500/500 | 0.000 | — | 0.931 |
  | 3 | alt | 0.938 | 0.938 [0.913, 0.956] | 500/500 | 0.002 | 0.000 | 0.931 |
  | 5 | null | 0.462 | 0.462 [0.419, 0.506] | 500/500 | 0.002 [0.000, 0.011] | — | 0.470 |
  | 5 | alt | 0.452 | 0.452 [0.409, 0.496] | 500/500 | 0.000 | 0.044 | 0.470 |
  | 10 | null | 0.026 | 0.026 [0.015, 0.044] | 500/500 | 0.006 [0.002, 0.017] | — | 0.019 |
  | 10 | alt | 0.018 | 0.018 [0.009, 0.034] | 500/500 | 0.004 [0.001, 0.014] | 0.130 | 0.019 |

  * The only numerical-failure reason recorded is `nonpositive or nonfinite long-run variance`. No decision other than `numerical_failure` or `inconclusive` occurred.
  * **The prediction was confirmed.**
    * In every cell, family abstention coincides with "at least one frozen candidate has a zero validation slope on every instrument" (500/500).
    * The measured rates agree with the derived 1 − (1 − 0.5^A)^20. Every derived value lies inside or at the edge of the Wilson interval. A = 3 is the closest call: 0.931 against [0.920, 0.961].
  * **Power consequence.**
    * With a single true signal at IC ≈ 0.1, power is 0.000 for A ≤ 3, 0.044 at A = 5 and 0.130 at A = 10.
    * At A ≤ 3 the zero-column abstention alone explains the collapse. At A = 5 and A = 10 the effect is also weak for T = 300 (cf. the weak-signal limitation), so power is low even when the family is assessed.
    * The rejections are not shown as errors: the null FWER is ≤ 0.006 in every cell. **Conservative-by-abstention is a power failure, not a size success.**
  * **Scope.** This measures the policy under symmetric independent null slopes and 20 candidates. It does not test cross-asset dependence, which would raise the rate. Changing the policy is a production decision for the owner (finding P-02, §7). The lab does not change it.

## 4. Dependence-aware studentisation (Task 3)

### 4.1 Sources checked, and how far

Each item below was checked against its bibliographic record and abstract or publisher summary. **No full text or theorem statement was read.** So "justified" below means "a verified source states a result of this kind". The exact regularity conditions have not been checked.

| Source | Verified claim used |
|---|---|
| Künsch 1989, Ann. Stat. 17(3):1217–1241 | moving-block bootstrap (and jackknife) for stationary weakly dependent observations |
| Politis & Romano 1994, JASA 89(428):1303–1313 | stationary bootstrap; resampled series is stationary |
| Nordman 2009, Ann. Stat. 37(1):359–370 | corrects Lahiri 1999. The stationary bootstrap's variance-estimator MSE is larger than the block bootstraps' (same first-order variance). **Pre-2009 stationary-bootstrap efficiency claims are not relied on** |
| Patton, Politis & White 2009, Econometric Rev. 28(4):372–375 | correction to the automatic block-length rule for the stationary bootstrap |
| Götze & Künsch 1996, Ann. Stat. 24(5):1914–1933 | the studentised blockwise bootstrap is second-order correct **"provided we choose an appropriate variance estimator"**, one matched to the blocking |
| Gonçalves & White 2002, Econometric Theory 18(6):1367–1384 | the block-bootstrap variance of the mean is consistent under heterogeneity and dependence (NED); first-order validity |
| Gonçalves & Kilian 2004, J. Econometrics 123(1):89–120 | the wild and pairwise bootstraps are valid for autoregressions with conditionally heteroskedastic martingale-difference errors |
| Newey & West 1987, Econometrica 55(3):703–708 | Bartlett-weighted HAC is positive semi-definite and consistent |
| Kiefer & Vogelsang 2005, Econometric Theory 21(6):1130–1164 | fixed-b: larger bandwidths give less size distortion and less power |
| Driscoll & Kraay 1998, REStat 80(4):549–560 | cross-sectional dependence handled by time-row aggregation; T-asymptotics |
| Romano & Wolf 2005, Econometrica 73(4):1237–1282 | stepdown max-T with joint resampling, asymptotic FWER control |
| Stambaugh 1999, JFE 54(3):375–421 | small-sample bias in predictive regressions with persistent regressors |

### 4.2 Justification matrix (which resampling × studentisation is justified for which null family)

**Legend:**
* **J** — first-order justified by a verified source for this dependence type.
* **J-mds** — justified only because every null score in the family is a martingale difference.
* **J-slow** — justified asymptotically, but convergence is slow (finite-sample size is the object of study).
* **E** — experimental: no verified source for this exact combination (Decision 2).
* **X** — not justified.

Row-block resampling keeps whole time rows, so arbitrary cross-sectional and cross-hypothesis dependence within a row is preserved (Driscoll & Kraay; Romano & Wolf). That is why N2 and N7 have the same column pattern as N1.

| Null family (dependence) | iid rows + iid SE (production `iid_reference`) | Block + shared bootstrap SE (lab D `bootstrap_se`) | Block + per-draw iid SE (lab `iid`) | Block + per-draw Bartlett HAC (production moving/stationary) | Circular block + per-draw block SE (lab `block_batch` / `block_overlap`) |
|---|---|---|---|---|---|
| N1 independent | J | J | J | J (q ≥ 1 is harmless) | E |
| N2 cross-sectional factor | J | J | J | J | E |
| N3 conditional heteroskedasticity (MDS) | J-mds (Gonçalves & Kilian's pairwise result is for autoregressions; applied here **by analogy only**); **production refuses**: its iid plan requires iid Gaussian rows | J (Gonçalves & White) | J-mds | J | E |
| N4 heavy tails (E d⁴ = ∞) | J-slow | J-slow | J-slow | J-slow (HAC consistency usually assumes more moments: **unverified**) | E |
| N5 persistent predictor (MDS) | J-mds, slow | J-slow | J-mds, slow | J-slow | E |
| N6 Stambaugh (MDS) | J-mds, slow | J-slow | J-mds, slow | J-slow | E |
| N7 redundant hypotheses | J | J | J | J | E |
| N8 serial correlation (overlapping h = 5) | **X** | J (l → ∞) | **X** | J only if q → ∞ and q/l → 0. At fixed (l, q) the denominators of the two worlds differ (§5 derivation); this is the main finite-sample risk | E: the matched estimator in the Götze–Künsch sense (`block_overlap` original SE = √Var*(θ*) exactly) |
| S1 break, S2 regime | X | X | X | X | X |

**Consequences:**

* **The successful simple-null correction does not generalise.** The v3 finding that per-draw `iid` studentisation removes D's over-size applies **only** to the MDS families N1–N7. On N8 that studentiser is not justified, and v4 tests whether it fails as predicted (P1).
* **For production, the relevant column is "per-draw Bartlett HAC".** It is first-order justified only asymptotically (q → ∞, q/l → 0). At the study's fixed (l, q), the finite-sample behaviour must be measured (v5, gated). It must not be assumed.
* **The lab's block studentisers stay experimental** (Decision 2), whatever v4 shows. A favourable v4 result is evidence about these DGPs at these settings, not a validity result.

### 4.3 Pilot v4 measurements (exploratory, development seed)

* **Setup.** Batch `experiments/claude_m6_calibration/batch_92cacf6`: 12 registered runs at lab 92cacf6, R = 500, seed 6062026, all exit 0.
  * Three settings: main (L = 10, n = 1000, N = 10), L25 (L = 25), short (L = 10, n = 250, N = 1).
  * Four studentisers for arms D/E: stationary bootstrap with `bootstrap_se` or `iid`; circular blocks with `block_batch` or `block_overlap`.
  * Markets are identical across the 12 runs (common random numbers).
* **Sources.** Tables: `results/claude_m6_calibration/pilot_v4_tables_1bdce9b.txt`. Per-run pooled and per-family lines: `pilot_v4_run_summary.txt`.

**D (lab reference Romano–Wolf), FWER on gating nulls, Wilson 95%:**

| Setting | Studentiser | N1–N7 pooled | N8 | A1_moderate power | A1_weak power |
|---|---|---|---|---|---|
| main | sb `bootstrap_se` | 0.0634 [0.0558, 0.0720] | 0.112 [0.087, 0.143] | 0.986 | 0.195 |
| main | sb `iid` | 0.0531 [0.0462, 0.0611] | 0.098 [0.075, 0.127] | 0.990 | 0.188 |
| main | cbb `block_batch` | 0.0574 [0.0502, 0.0656] | 0.090 [0.068, 0.118] | 0.986 | 0.183 |
| main | cbb `block_overlap` | 0.0529 [0.0459, 0.0608] | 0.092 [0.070, 0.121] | 0.984 | 0.181 |
| L25 | sb `bootstrap_se` | **0.0906 [0.0815, 0.1005]** | 0.106 [0.082, 0.136] | 0.990 | 0.221 |
| L25 | sb `iid` | 0.0594 [0.0521, 0.0678] | 0.080 [0.059, 0.107] | 0.988 | 0.186 |
| L25 | cbb `block_batch` | 0.0503 [0.0435, 0.0580] | **0.054 [0.037, 0.077]** | 0.982 | 0.154 |
| L25 | cbb `block_overlap` | 0.0514 [0.0446, 0.0593] | **0.056 [0.039, 0.080]** | 0.986 | 0.174 |
| short | sb `bootstrap_se` | **0.1006 [0.0910, 0.1110]** | 0.144 [0.116, 0.177] | 0.054 | 0.006 |
| short | sb `iid` | 0.0531 [0.0462, 0.0611] | 0.070 [0.051, 0.096] | 0.036 | 0.006 |
| short | cbb `block_batch` | 0.0423 [0.0361, 0.0495] | 0.042 [0.028, 0.063] | 0.032 | 0.006 |
| short | cbb `block_overlap` | 0.0371 [0.0314, 0.0439] | 0.036 [0.023, 0.056] | 0.023 | 0.000 |

**Arm C (Holm, HAC normal, Newey–West rule-of-thumb lag), same markets:**
* N1–N7 pooled: 0.0443 [0.0380, 0.0516] (main and L25); 0.0494 (short).
* **N8: 0.122 [0.096, 0.154] (main and L25) and 0.146 (short).** The marginal HAC-normal comparator also over-rejects under serial correlation.

**Predictions** (written into the v4 configs before running), judged as written:

| Prediction | Outcome |
|---|---|
| **P1:** `iid` over-rejects on N8 with Wilson lower > 0.08 in every setting | **Refuted.** Point estimates are above 0.05 (0.098, 0.080, 0.070), but the lower bounds are 0.075, 0.059 and 0.051. Combined with *block* resampling, the per-draw iid SE is too small in both worlds and the errors partly cancel. This does **not** make `iid` justified for N8 (matrix §4.2): the cancellation is incomplete and setting-dependent |
| **P2:** block studentisers give N8 Wilson upper ≤ 0.08 at L = 10 and L = 25 | **Partly refuted.** It holds at L = 25 (0.054 and 0.056; upper bounds 0.077 and 0.080) and in the short setting (L = 10, n = 250). **It fails in main (L = 10, n = 1000): 0.090 and 0.092, upper bounds 0.118 and 0.121.** Blocks of 10 are too short for this dependence (ρ₁ = 0.72, LRV factor 4.26) |
| **P3:** block studentisers are not worse than `bootstrap_se` on N1–N7 pooled | **Supported** in every setting (for example L25: 0.050 and 0.051 against 0.091) |
| **P4:** block studentisers lose some power on A1_weak relative to `bootstrap_se` | **Supported in direction** (main 0.183 and 0.181 against 0.195; L25 0.154 and 0.174 against 0.221). The main-setting differences are within Monte Carlo error |

**What v4 changes:**

* **The shared bootstrap SE (D's default) is the worst studentiser tested.** N1–N7 pooled FWER is 0.091 at L = 25 and 0.101 at n = 250. This strengthens the exploratory finding that D is over-sized (Decision 1). It remains exploratory.
* **No studentiser in this grid controls N8 at L = 10 with n = 1000.** At L = 25 both block studentisers do. **Block length, not the studentiser alone, is the binding choice under serial correlation.**
* **The block studentisers remain experimental** (Decision 2). They are evidence about these DGPs and settings only.

## 5. Exploratory production calibration (Task 4)

**History.** At `2db1439` this section read "NOT EXECUTED", because PRQ-01, PRQ-03 and PRQ-04 were open. Only a smoke run existed: `results/claude_m6_calibration/smoke/20261206T104546582231Z_smoke_production_arms`, R = 4, not evidence. §1.0 recorded the independent resolution of those blockers at `ffeeae8`, and the v5 configs were then re-pinned without any other change (D-CAL-12).

### 5.1 What was run

* **Command.** `calibration_lab/run_production_pilots_wsl.sh 1bdce9b ffeeae8403f1b52ec781c3558501ca663ecaf5cc <batch> <6 configs>` on Ubuntu 24.04 / WSL2, Python 3.12.3, 2 workers, BLAS threads 1.
* **Output.** `experiments/claude_m6_calibration/batch_v5_1bdce9b/`: 6 registered runs, all `EXIT 0`, with the console log and ledger. Every manifest records `subject_commit = ffeeae8…`, `subject_clean = True` and no dirty paths.
* **Status.** **Exploratory.** Development seed 6062026 (already seen), R = 500 per environment. 12 environments: N1–N8, A1_moderate, A1_weak, A3_redundant_true and A6_mixture. m = 20, α = 0.05, declared `dependence_span` 0.
* **Settings** (moving blocks, B = 999, n = 1000, N = 10 unless stated):

  | Setting | Change | Arms |
  |---|---|---|
  | main | l = 10, q = 5 | C, D, P, P_HOLM |
  | l5q2 | l = 5, q = 2 | D, P |
  | l25q12 | l = 25, q = 12 | D, P |
  | stationary | stationary bootstrap, mean block 10, q = 5 | D, P |
  | B499 | B = 499 | D, P |
  | short | n = 250, N = 1 | D, P |

* **Common random numbers.** The markets, frozen families and D's draws are shared across the main, l5q2, l25q12 and stationary runs: D's pooled count is 208/3500 in all four. B499 changes D's B, and short changes the market size.
* **Sources.**
  * Tables: `results/claude_m6_calibration/pilot_v5_tables_8775f09.txt`.
  * Per-run lines: `pilot_v5_run_summary.txt` (`python -m calibration_lab.run_summary OUT C,D,P,P_HOLM <6 run dirs>`).
  * Paired comparisons: `pilot_v5_paired_8775f09.txt` (`python -m calibration_lab.paired`).
  * Cost: `pilot_v5_cost_b664153.txt`.
  * C2 plug-in: `c2_plugin_acceptance_b664153.txt`.

### 5.2 Error control (arm P = production Romano–Wolf, per-draw Bartlett HAC)

| Setting | P: N1–N7 pooled FWER [Wilson 95%] | P: N8 | P: highest other family | D: N1–N7 pooled / N8 | P: simultaneous coverage, min (family) |
|---|---|---|---|---|---|
| main | 0.0546 [0.0475, 0.0626] | 0.062 [0.044, 0.087] | N2 0.066 | 0.0594 / 0.162 | 0.934 (N2) |
| l5q2 | 0.0517 [0.0449, 0.0596] | **0.108 [0.084, 0.138]** | N2 0.068 | 0.0594 / 0.162 | 0.892 (N8) |
| l25q12 | 0.0574 [0.0502, 0.0656] | 0.058 [0.041, 0.082] | N2 0.070 | 0.0594 / 0.162 | 0.930 (N2) |
| stationary | 0.0534 [0.0465, 0.0614] | 0.066 [0.047, 0.091] | N2 0.064 | 0.0594 / 0.162 | 0.934 (N8) |
| B499 | 0.0529 [0.0459, 0.0608] | 0.064 [0.046, 0.089] | N2/N5 0.060 | 0.0603 / — | 0.936 (N8) |
| short | 0.0523 [0.0454, 0.0602] | 0.030 [0.018, 0.049] | **N6 0.110 [0.085, 0.140]** | 0.0689 / 0.158 | 0.890 (N6) |

* **Family abstention and numerical failure: 0.0000 in every family of every setting** (max abstention rate and max ineligible rate, gating nulls and alternatives). The lab's DGPs never produce a degenerate column. See §3.1 for the path where they do.
* **Main setting, comparators on the same markets.**
  * N1–N7 pooled FWER: C (Holm, HAC normal) 0.0443; P_HOLM (production Holm on the same bootstrap marginals) 0.0417; D 0.0594.
  * N8: C **0.122**, D **0.162**, P_HOLM 0.058.
* **Paired comparisons in the main setting** (per-replication discordance; exact McNemar):
  * **P vs C, N8:** P errs less, b = 0 and c = 30 (p < 0.001). C's marginal HAC-normal test is the one that fails under serial correlation.
  * **P vs C, N6 and N7:** P errs more, b = 18 and 22 with c = 0. **P vs P_HOLM:** b = 21 and 21, c = 0. Holm is conservative under strong cross-hypothesis dependence (C N7 0.014, P_HOLM 0.016). Romano–Wolf uses that dependence and sits near nominal (0.064, 0.058). **This is the intended behaviour of a max-T stepdown, not over-size**, but it means that E1 tests P closer to its limit on those families than it tests Holm.
  * **P vs D:** P errs less often on N1–N5 (b ≤ 2, c up to 8; N5 p = 0.039) and slightly more often on N6 and N7 (b = 4 and 6, c = 1 and 3; not significant). On N8, b = 0 and c = 50. P is never significantly worse than the lab reference on these markets.

### 5.3 Power

* **Main setting** (power_any conditional on a false null being frozen, from the run summary):

  | Alternative | P | P_HOLM | C | D |
  |---|---|---|---|---|
  | A1_moderate | 0.988 | 0.980 | 0.988 | 0.988 |
  | A1_weak | 0.188 | 0.177 | 0.186 | 0.195 |
  | A3_redundant_true | 0.998 | 0.994 | 0.996 | 0.996 |
  | A6_mixture | 1.000 (mechanism recovery 0.987) | 1.000 (0.968) | 1.000 (0.987) | 1.000 (0.987) |

* **Paired P − C** (unconditional power, every alternative): |diff| ≤ 0.002, with at most 3 discordant replications. **P − P_HOLM:** +0.008, +0.010, +0.004 and 0, all non-negative.
* **Across settings:** P's A1_moderate power is 0.986–0.990 in every n = 1000 setting. A1_weak stays at 0.177–0.188, which is the **preserved weak-signal power limitation** (Decision 7).
* **Short setting** (n = 250, N = 1): A1_moderate power is 0.041 and A1_weak 0.006, consistent with the declared low-power limitation.

### 5.4 Predictions, judged as written

| Prediction (in the configs before any run) | Outcome |
|---|---|
| **Q1.** P on N1–N7: pooled FWER Wilson upper ≤ 0.08 | **Supported in all 6 settings.** The largest upper bound is 0.0656 (l25q12) |
| **Q2.** P on N8: FWER above 0.05. At (5, 2) the Wilson lower bound exceeds 0.05; at (25, 12) the rate is closer to 0.05 | **(5, 2): supported**, lower bound 0.084. **(25, 12): closer to 0.05** (0.058 against 0.062 in main), but the paired difference is not distinguishable (b = 5, c = 3). **"Above 0.05" at (10, 5):** the point estimate 0.062 is above, but the interval [0.044, 0.087] contains 0.05, so it is **not established** |
| **Q3.** P_HOLM power ≤ P power on every alternative | **Supported** (main; P_HOLM was run only there). Per replication the dominance is not absolute: on A1_weak, Holm detects in 8 replications where Romano–Wolf does not (b = 13, c = 8). The rationale "stepdown dominance" was too strong as a pointwise claim. Max-T and Holm-on-marginals can reject different sets when the bootstrap marginals of the 20 columns differ |
| **Q4.** Numerical-failure rate < 1% on all non-degenerate families | **Supported:** 0 in every family and setting |

**P-04 studentisation prediction (§5 derivation, written before running), N8 FWER:**

| (l, q) | predicted (first-order, m = 20 independent) | observed P [Wilson 95%] |
|---|---|---|
| (5, 2) | 0.104 | 0.108 [0.084, 0.138] |
| (10, 5) | 0.058 | 0.062 [0.044, 0.087] |
| (25, 12) | 0.051 | 0.058 [0.041, 0.082] |

* All three predictions lie inside the observed intervals.
* The ordering (5, 2) ≫ (10, 5) ≈ (25, 12) is reproduced, and (5, 2) differs from (10, 5) in the paired comparison (b = 0, c = 23).
* **The derivation, which compares population variance ratios of t and t\* when the resampled series is studentised by a Bartlett HAC, explains the production engine's N8 behaviour to Monte Carlo accuracy at R = 500.** It does not establish second-order properties.

### 5.5 Sensitivity (paired, main as reference; `pilot_v5_paired_8775f09.txt`)

* **B = 499 vs 999:**
  * no family differs by more than 0.010, and every McNemar p ≥ 0.125;
  * power differences ≤ 0.010;
  * CPU per task is 0.30 s against 1.01 s, but main also runs C and P_HOLM; P alone costs 0.23 s against 0.47 s.
* **Block and lag:**
  * **only l = 5 matters, and only for N8** (b = 0, c = 23);
  * l = 25 raises N1 (0.064, b = 2, c = 8, p = 0.109) and the N1–N7 pool (0.0574 against 0.0546). Neither is significant at R = 500;
  * l = 5 lowers N7 (0.046 against 0.058, b = 6, c = 0, p = 0.031). This is one of 12 comparisons, so it is not a finding.
* **Moving vs stationary:** no family differs significantly (smallest p = 0.062, N7). Stationary costs about 2.1 times as much (0.97 s against 0.47 s per replication).
* **n and N (short: n = 250, N = 1):**
  * **N6 (Stambaugh: φ = 0.98, innovation correlation −0.805) fails: P 0.110 [0.085, 0.140]**, and D 0.108 on the same markets;
  * N8 is under-sized at 0.030, while N1, N4 and N5 are 0.032–0.038;
  * in v4's short setting, which used the same root seed and market design (C was not run in v5 short; market identity is not verified by record comparison), the Holm HAC-normal arm C had **N6 0.054**;
  * a plausible mechanism, **not established**: with n = 250 and a near-unit-root predictor, d_t = s_t·r_{t+1} has highly persistent conditional variance, which blocks of 10 cannot reproduce, so the bootstrap t\* is too thin-tailed. **This finding is new.** It applies to a short single-instrument design, which is not the C2 primary setting, but nothing in C2 would detect it.

### 5.6 What v5 does and does not show

* **It shows**, at the development seed with R = 500 and on supplied difference matrices:
  * The production engine at `ffeeae8` stays within the C2 tolerances at the main setting, measured on N1–N7 pooled and on every individual family by point estimate (highest 0.066).
  * It corrects the N8 over-rejection that both the HAC-normal Holm comparator (0.122) and the lab reference D (0.162) show.
  * Its simultaneous lower bounds have per-setting minimum coverage of 0.930–0.936 (means 0.942–0.946) across the n = 1000 settings, except at (5, 2) on N8 (0.892).
  * Its power equals C's and slightly exceeds Holm on the same bootstrap.
  * It never abstains on these DGPs.
* **It does not show** that a C2 run would pass. Plugging the main-setting per-family point estimates into the exact C2 gate (E1 0.08 per family, E2 0.065 pooled, R = 2000) gives **P(accept) = 0.440**, driven by N2 (point 0.066, P(E1) = 0.661). The other settings give 0.254 (l25q12), 0.466 (stationary), 0.678 (B499), and 0.000 for l5q2 and short (`c2_plugin_acceptance_b664153.txt`).
  * These plug-ins use R = 500 estimates with SE ≈ 0.010. They illustrate how close the procedure sits to the gate. **They are not predictions, and they must not be used to choose among settings whose paired differences are within Monte Carlo error.**
* **N2 (factor) is P's highest family in four of the six settings** (0.060–0.070). The settings share markets, so this is **one** observation repeated, not independent replication.
* **It does not test `assess_family`.** That path is governed by the P-02 policy (§3.1).

## 6. Computational cost benchmark

* **Source:** `results/claude_m6_calibration/pilot_v5_cost_b664153.txt` (`python -m calibration_lab.cost`). It reads the v5 manifests and the `/usr/bin/time -v` lines in the console.
* **Conditions:** WSL2, 2 worker processes, BLAS threads 1. Per-replication seconds are process CPU time per arm, including the shared family freeze. Peak RSS is the parent harness process.

| Run | Tasks | Wall (s) | Replication CPU (s) | CPU s/task | Peak RSS (MB) | Mean s/replication per arm |
|---|---|---|---|---|---|---|
| main (C, D, P, P_HOLM) | 6000 | 2810.6 | 6032.4 | 1.005 | 192.8 | C 0.0014, D 0.0072, P 0.4657, P_HOLM 0.4649 |
| l5q2 | 6000 | 2129.4 | 4568.8 | 0.762 | 157.8 | D 0.0072, P 0.6886 |
| l25q12 | 6000 | 1291.8 | 2726.7 | 0.455 | 158.1 | D 0.0071, P 0.3816 |
| stationary | 6000 | 2934.1 | 6273.0 | 1.046 | 155.2 | D 0.0071, P 0.9728 |
| B499 | 6000 | 917.1 | 1793.3 | 0.299 | 158.1 | D 0.0039, P 0.2296 |
| short (n = 250) | 6000 | 492.6 | 944.5 | 0.157 | 153.2 | D 0.0024, P 0.1424 |

* **The production arm costs 54–137 times as much as D per replication.** It scales with the number of blocks per draw (l = 5 is the most expensive moving setting) and roughly linearly with B and n.
* P_HOLM recomputes the full bootstrap: P and P_HOLM are separate production calls.
* **Memory is not a constraint.** The peak is under 200 MB, far below the 16 GB guard.
* **C2 projection** (linear and assumption-laden): 21 environments × 2000 replications = 42 000 tasks at the main setting's 1.005 CPU s/task gives **42 227 CPU s (11.7 h), or about 5.5 h wall** with 2 workers, at the pilot's wall/CPU ratio of 0.466.
  * Environments not in v5 (A2, A4, A5, A7, A8, S1–S3) were assumed to cost the same. This is not measured.

## 7. Prioritised unresolved findings (at `ffeeae8`)

1. **P-02 (High, design; now measured, §3.1): family-wide abstention on a structurally zero column.**
   * At T = 300 per partition and k = 20, the null family abstains in 1.000, 0.998, 0.944, 0.462 and 0.026 of replications for A = 1, 2, 3, 5 and 10. Power for a single true signal is 0 for A ≤ 3.
   * **Owner/Codex decision required** before any acceptance claim for the `assess_family` path: should a constrained zero fit be a per-hypothesis non-rejection rather than a family numerical failure?
   * C2 as drafted would not detect this, because it calibrates supplied differences.
2. **P-08 (Medium, statistical, new): short single-instrument Stambaugh over-rejection.**
   * At n = 250 and N = 1, P has N6 FWER 0.110 [0.085, 0.140]; the v4 HAC-normal Holm arm had 0.054.
   * This is outside the C2 primary setting. **It would fail E1 if that design were the subject.** It needs either a declared scope limit (minimum n, or persistence) or a C2 secondary setting.
3. **P-04 (Medium → characterised): block length under serial correlation.**
   * Per-draw HAC on moving blocks reproduces the first-order variance-ratio derivation. **l = 5 with q = 2 must not be used** for dependence like N8: FWER 0.108.
   * At l ≥ 10 it is near nominal at R = 500.
   * The derivation's dependence on the unknown autocorrelation means l must be chosen from a declared dependence span. That is a design obligation for real data, not something v5 settles.
4. **P-09 (Low/Info, new): N2 factor family is P's highest family at 0.060–0.070 in four of six shared-market settings.**
   * It is within tolerance by point estimate. Under the C2 gate it is the most likely E1 failure (plug-in P(E1) = 0.661 at main).
   * The settings share markets, so this is not replicated evidence. It is a candidate for the owner's attention, not a defect.
5. **PRQ-06 (Low, fail-closed, new):** F18 refuses tracked files reached through a Windows 8.3 short-path alias (§1.0).
6. **PRQ-02 (Low):** unchanged.
7. **Resolved since `2db1439`:**
   * PRQ-01, PRQ-03, PRQ-04 and PRQ-05 (§1.0);
   * P-06 (external indices; API v1);
   * P-07 (simultaneous lower bounds; API v1; minimum coverage 0.930–0.936 per n = 1000 setting except (5, 2) on N8).
8. **Carried forward, unchanged:**
   * the lab reference D over-rejection: exploratory finding, Decision 1; in v5 main, D N1–N7 0.0594 and N8 0.162;
   * per-draw studentisation stays experimental for the lab's reference arms (Decision 2). The production engine's per-draw HAC is the subject being calibrated, not a lab default;
   * the A1_weak power limitation (Decision 7);
   * all invalidated pilot evidence (v1 A5 and A4) and every earlier attempt file stays recorded.

## 8. Independent calibration recommendation

The recommendation is exploratory and based on development-seed evidence only. It is not an acceptance.

* **Recommendation 1. The production engine (`evaluate_calibration`, moving blocks, per-draw Bartlett HAC, Romano–Wolf) is ready for a C2 confirmatory freeze for supplied-difference calibration, subject to recommendations 2–5.**
  * The arithmetic is verified exactly: 81 cases, 0 mismatches.
  * The prerequisite blockers are independently resolved.
  * In the main setting, every family point estimate is ≤ 0.066, with no abstention.
  * It corrects the serial-correlation failure of both comparators.
* **Recommendation 2. Freeze (l, q) = (10, 5) and B = 999.** These follow rules stated before v5:
  * **(5, 2) is excluded** by the pre-registered Q2 result (N8 0.108; paired significance).
  * **(25, 12) is not distinguishable from (10, 5)** on any family (paired), and the C2 proposal (§1) named moving blocks with v5 choosing among the three.
  * **(10, 5) is the setting the derivation and v5 both put near nominal on N8, with the lower cost of the two.**
  * **B = 999 is retained** by the C2 §5 rule, because the B = 499 difference is within Monte Carlo error.
  * **The plug-in acceptance probabilities must not be used to prefer B499 or stationary.**
* **Recommendation 3. Do not loosen E1 or E2.**
  * The plug-in shows the honest consequence: if P's true rates were its pilot point estimates, C2 would pass with probability about 0.44.
  * A C2 failure on N2 or N6 would be informative, not a design error.
  * If the owner considers 0.44 unacceptable, the remedy is a **pre-freeze** decision about what is being claimed, for example a pre-declared per-family bound with its derivation and an ADR. It must not be a change after results.
* **Recommendation 4. Scope the claim.**
  * C2 can only support "size and power of `evaluate_calibration` on supplied differences in these DGPs at n = 1000, N = 10".
  * It cannot support the `assess_family` path while P-02 stands.
  * It cannot support short single-instrument designs while P-08 stands. Add a short-n secondary setting, report-only, or declare a minimum-n scope.
* **Recommendation 5. Owner decision on P-02 before any M6 acceptance wording.** Pre-register an end-to-end `assess_family` calibration only after that decision.

## 9. NOT EXECUTED

* Any confirmatory run: not authorised.
* M7: not started.
* Stress families S1–S3 and alternatives A2, A4, A5, A7 and A8 under the production engine (not in the v5 design).
* A declared-span-4 setting for N8.
* Paired comparison of v5 short against C on verified identical markets (C was not run in v5 short).
* Review of `economic.py` / SPA.
* Full-text verification of the literature (abstracts and bibliographic records only).
* A clean standalone microbenchmark outside the pilot harness. The cost figures come from the pilot runs themselves.
