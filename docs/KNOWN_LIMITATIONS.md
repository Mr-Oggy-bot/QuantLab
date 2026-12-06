# Known Limitations (as of M0)

## Generators
1. **Too-easy null.** The M0 null has i.i.d. returns: no volatility clustering, no regime
   changes, no time-varying correlation. A procedure calibrated only on it may be
   badly oversized on realistic data. M1 adds GARCH, SV, regime and bootstrap nulls.
2. **Signals are independent Gaussian AR(1) processes**, independent of return innovations.
   Real predictors (valuation ratios, yields) have innovations correlated with returns, which
   causes Stambaugh bias. M0 cannot expose that failure mode.
3. **Homogeneous assets** (same μ, σ, pairwise c). No factor structure, no sector blocks, no
   heterogeneous volatilities.
4. **Constant, linear predictive relation.** No decay, no regime dependence, no
   nonlinearity, no cross-asset predictability, no capacity or price-impact feedback.
5. **Multivariate-t tail dependence** via the common mixing variable is a modelling choice.
   Assets are dependent even when uncorrelated.
6. **Student-t ν > 4 only.** Infinite-kurtosis regimes are excluded by design.
7. **Rank-IC ground truth exists only for Gaussian innovations.**
8. **No calendar, no prices, no costs, no execution.** Returns are abstract per-period
   excess returns.

## Validation
9. Generator tests run at fixed seeds. They detect gross errors, but a subtle bias below
   the detection limits is not excluded. Example: a single-signal predictive leak with
   |IC| < ~0.017 at T = 5000, N = 12.
10. The golden-hash determinism test is a regression pin computed from the code itself.
    It is not evidence of correctness.
11. Cross-machine and cross-OS determinism is **not verified**. It was verified only across
    two virtual environments on one machine with identical package versions.
12. Mutation testing was manual: 4–5 mutants. There is no systematic mutation-testing tool.

## Reproducibility and provenance
13. **No git commit exists.** All M0 manifests record `git.commit = null`, so the code
    state is not pinned (D-009).
14. CI workflow file exists but has **never been executed** (no remote repository).
15. Manifest `environment` records the numpy/scipy/pydantic versions only, not the full
    dependency lock. A lock file (`pip freeze` snapshot) is added in M1.
16. Repository is in a OneDrive-synced folder (D-003, T17).

## Research
17. No research claim of any kind is made at M0. The smoke-run summary statistics are
    descriptive, single-seed and carry no inferential weight.
18. All literature references are unverified (LITERATURE_REVIEW_PLAN.md).
19. Data-source licences are unverified.
20. Novelty candidates NC1–NC5 are unassessed against prior work.


## Remediation updates ? 2026-12-05

Items 13 and 16 superseded for active copy by baseline commit 9952baa and
verified relocation; historical unpinned manifests remain unchanged.
Original OneDrive copy is a retained snapshot, not a second active ledger.
Initial missing-interpreter defect repaired with signed CPython installer;
full M0 revalidation remains pending. MIT covers original code only.
Third-party/data terms remain unverified; Yahoo/yfinance excluded.
CI and independent human audit remain unexecuted.


M0 remediation validation completed locally; evidence in M0_REMEDIATION_REPORT.md.
Dependency-version snapshot added; this is not a cross-platform wheel lock.
Packaging currently warns that TOML licence-table syntax is deprecated.
Peak memory not measured for this M0 suite; CI and cross-machine checks pending.


M1.1 boundary enforces API separation, not protection against malicious Python
reflection or a producer forging observable values. Factors are oracle-only;
factor recovery conditional on known realized factors does not identify PCA
rotations. Unspecified economic rules/costs yield unresolved truth labels.


M1.1 pilot is a targeted scalar-asset regression benchmark, not pooled-asset
inference or search calibration. T=252 null rejection rate .0779 is elevated
(see report and manifest) and merits a new preregistered follow-up; the fixed
99.9% binomial gate was met without changing thresholds. Weak-effect power
is limited. Costs remain unspecified. Human independent audit, remote CI and
cross-machine verification remain NOT EXECUTED. Calibration manifests use a
separate calibration-1 schema; the single-market CLI verifier does not consume
them. Ledger verification is recorded separately in results/m1_1.


M1.2 accepted via the explicitly authorized isolated WSL2 oracle, while Windows
pandas native imports remain policy-blocked. Student arch alpha CI coverage is
below nominal in the pilot; no calibrated research-CI claim is made. GARCH h0 is
deterministic; higher stationary moments/ACF are limiting properties. Cross-OS
comparison succeeded for recorded configurations on one machine, not other CPUs.
Linux CI is defined but remote execution is NOT EXECUTED.


Early Git commits normalized some evidence line endings despite raw-byte digests.
Original working evidence is intact; the byte-fidelity remediation retains those
original bytes in new Git objects using -text attributes. Earlier commits still
have this archival limitation; do not erase the recorded mismatch audit.


M1.3 draft distinguishes latent conditional variance from the unresolved
observable-history filtering problem. Leverage correlation under Student scaling
is not numerically equal to its Gaussian-driver parameter. Validation pending.


M1.3 validation passed locally; its leveraged-null rejection rate is elevated in
the finite pilot (see report and uncertainty intervals), though inside the fixed
preregistered band. Observable SV variance filtering is unresolved; no oracle
variance is exposed to models. Student nu=8 lacks finite eighth moments.


M1.4 draft forward oracle supports decay=1; exact state-age filtering for other
decay values remains unresolved. Research never receives regime labels or
true-parameter filtered features. Coefficient patterns do not by themselves
establish observable mean predictability. Validation pending.


M1.4 validation met its targeted gate. Exact state-age filtering under decay!=1
remains unresolved; no approximate truth label is substituted. The known-parameter
forward filter is an evaluation oracle, not a fitted research strategy.


M1.5 draft models controlled deterministic parameter schedules; gradual law changes
are mixtures, not a continuous change in degrees of freedom. Breaks are hidden
from research; there is no fitted break detector or production backtester.


M1.5 targeted validation passed. It is a controlled break family, not a fitted
break detector or model of arbitrary real structural change. Preserve the
gradual-case low observed rejection rate and coverage values in its report.


M1.6 draft is Gaussian, stationary, one-period and linear. Naive OLS is expected
to be miscalibrated under correlated persistent innovations; its stress failure is
not a true predictive effect. No bias-corrected inference procedure is introduced.


M1.6 stress naive OLS nominal calibration FAILED despite genuine beta=0; the
generator/diagnostic gate passed because this failure was an explicit preregistered
objective. See its confidence intervals and bias decomposition. No universal
bias correction or calibrated stress inference has been implemented.


Hypothesis-query API is scoped to named asset-0, one-step constant/stationary
claims; dynamic structural/HMM claims may abstain despite oracle specifications.
Attribution Graph novelty and general classification improvement are unverified.
M1 remains incomplete while bootstrap gate review and execution disturbances await.


M1.7 does not claim resampled returns are a universal null. Independent predictor
streams remove source/predictor coupling; return-history predictability can remain.
Zero-variance source autocorrelations are undefined, reported as null.


M1.7 corrected gate passed with owner approval. Classical moving-block endpoint/
offset weights differ from circular stationary sampling. Seven MC SE is a simulator
guard, not an exact tail-probability theorem; achieved precision, deterministic
proofs and mutations are all required evidence. Return-lag relationships may remain.


M1.8 models controlled notional costs without order-book/financing/capacity/impact
calibration. Unconstrained stationary signal-rule expectations exclude opening
boundaries; unsupported folded-product laws remain unresolved. Validation pending.


M1.8 gate passed under explicit abstract assumptions. Net-oracle claims require
a rule, benchmark, notional units and supported distribution/timing; opening costs,
capacity, financing and real market impact remain outside this model. All eight
subgates are implemented; final overall M1 audit precedes any M2 work.


Final audit clarifies that a unique regime stationary distribution is not proof of
convergence from arbitrary initial conditions. Legacy stationary_limit metadata
is a stationary-reference quantity; periodic/nonconvergent finite-time claims are
not inferred from it. No old numeric value or generator output is altered.


## Final M1 status ? 2026-12-06

All local execution subgates now passed; earlier pending-gate/environment notes
remain historical. Current full suite is 200 passed in 80.77s, results/m1_final/pytest.txt.
Independent human review, other-machine reproduction and remote CI are NOT EXECUTED.
Windows arch/pandas remains policy-blocked; approved WSL imports and arch verification
executed without changing Windows security. The historical cross-OS comparison only
covers its recorded subset, not every final generator.

Passing generator gates does not approve every statistical procedure: elevated
small-sample null size, arch interval undercoverage, moving-block underrejection,
M1.6 naive nominal calibration failure and negative cost cases remain. See
M1_FINAL_AUDIT.md for run IDs and numerical evidence. Unsupported observable
variance/state-age filters, horizon/asset truth queries, periodic-regime stationary
reference naming, infinite-moment cases and real-market execution transfer remain
limited. No novelty or graph classification improvement was measured. All pilots
are exploratory; no final campaign, real data or sealed partition was accessed.

## M2 initial limits, 2026-12-06

- Cached Treasury CSV dates do not establish historical publication or vintage
  times. The ALFRED-format parser operates on synthetic responses and actual
  ALFRED vintage validation is outstanding. A historical equity membership or
  corporate-action coverage provider has not been established.
- Dependency witnesses validate ordering and provenance pointers. Dataset owners
  must substantiate availability timestamps, membership completeness and action
  coverage. The compiler runs in the same Python process as its caller.
- Local content addressing depends on a hard-link-capable filesystem. This
  implementation reads a bounded version into memory and scans the eligible series
  prefix per query. It provides no hostile-filesystem isolation or provider-scale
  throughput guarantee.
- Real-return partition boundaries are proposed and await human approval and a
  committed frozen dataset scope. There is no real sealed access evidence. The
  Windows base Python launcher is currently broken, so M2 validation uses the
  approved WSL2 oracle environment.
- Synthetic mutation checks cover specific injected failures. They do not certify
  unseen provider data or future feature operators. The paired campaign measures
  deliberate release misalignment only. Real-source transfer remains unverified.

## M4 planning limits, 2026-12-06

- M4 has proposed mathematical contracts. Model implementation, numerical
  pilots, forecast-comparison calibration and M3 integration are pending.
- The initial volatility design uses daily squared innovations or evaluation-only
  synthetic variance, with separate interpretation for each. Regime and
  misspecification evidence will depend on the registered synthetic designs.
- The bond design prices hypothetical cash flows, and portfolio optimization
  produces target weights. Realized accounting and economic comparisons depend
  on the accepted M3 engine.

## M4 provisional implementation limits, 2026-12-06

- The registered dependent-null forecast-comparison calibration failed with the
  chosen HAC bandwidth and both sensitivity bandwidths. Report those p-values
  only within the synthetic calibration study. The iid pilot size remains
  inconclusive. Fixture-specific QLIKE rankings do not establish a general winner.
- Forecasts use one-step daily squared-innovation targets. Parametric fits can
  hit a boundary, and unstable log-variance paths abstain after the valid prefix.
  Predictive regression and conditional IC measure observable linear or rank
  associations within the stated information set.
- The bond analytics price hypothetical fixed cash flows. Nelson–Siegel can be
  weakly identified near flat curves and is validated on a controlled tenor grid.
  Target portfolio weights assume the supplied expected returns and covariance.
  A box excluding the exact risk-budgeting optimum causes an explicit failure.
- M2 real-data criteria and M3 integration remain open. M4 execution-dependent
  acceptance, market-data fit and economic performance are pending.

## M5 provisional discovery limits, 2026-12-06

- Equivalence is limited to a fixed, finite set of rewrites. Numerically related
  expressions retain separate identities. Distinct input names and empirical
  matrix rank measure different aspects of complexity.
- The pilot exposes the planted terminal directly. Repeated searches share paths
  and are dependent. The observed null leads and failed regime screen constrain
  claims about discovery under richer or unobserved structures.
- M1 truth labels cover named relationships. The graph abstains on other
  expressions and unverified information sets. It has no accepted causal or
  economic classification contract.
- Ledger integrity depends on retaining the external manifest anchor. The typed
  acquisition boundary protects the discovery entry points. Filesystem and
  Python-process isolation have their own operational controls.
- Preserve M4's failed dependent-null and inconclusive iid Diebold–Mariano
  calibration, GARCH estimation limits, Nelson–Siegel identifiability limitations
  and covariance-shrinkage finding. Source validation, execution integration
  and formal acceptance remain open. M6 statistical controls are pending.


### M3 provisional checkpoint (agents/claude-m3), 2026-12-06

* M3 is validated on M1 synthetic panels only. No M2 adapter exists. Final M3 acceptance
  is not claimed (D-M3-01).
* Unresolved interface policies:
  * The weight-sum tolerance differs between M4 (1e-9) and M3 (1 + 1e-12, never renormalised).
  * Abstention, liquidation and zero exposure have no shared definition. M3 `None` means
    no new orders, with pending orders standing. There is no per-asset abstention.
* The oracle tolerance is read as 1e-12 absolute at initial capital 1. This reading needs human review (D-M3-03).
* Not modelled: rf or cash accrual, financing, borrowing and short selling, delisting
  cash-out, pay-date dividend timing, multi-currency, calibrated market impact.
* Phantom Alpha v2 is a single synthetic parameter point (Gaussian, N = 10, φ = 0.9,
  10 bp costs) with long-only strategies. H3 had no prior power calculation.
  Campaign peak memory was NOT MEASURED (D-M3-07).
* The Windows `statsmodels` and `arch` oracle tests fail by policy and run only in WSL.
* Eighteen failure modes are not covered by the M3 mutants. They are listed in
  docs/independent_review/M2_M3_M4_M5_INTEGRATION_REVIEW.md §B.

## M2–M5 synthetic bridge scope, 2026-12-06

The bridge requires a synthetic dataset, fixed roster, raw first-release bars,
one venue and currency, and covered open-only actions. It assigns price and
cash events to the original session while research uses a separate publication
clock. The engine assumes venue-side sizing access to the decision close.
Delisting, variable eligible universes, halts, FX, settlement delay, financing
and pay-date dividends require further contracts and evidence. Same-close
execution remains idealized. M4 fit and M5 selection use a fixed eligible cohort
and the campaign measures only the registered synthetic path. M6 error control
and formal milestone gates remain open.

The integrated evidence audit found seven pre-existing regenerated hash
differences in current WSL2. Those same run IDs differ at `c158af4`. The raw
historical evidence, including failed and inconclusive results, remains exact.
The preregistered campaign and integrated replay await an authorized analysis
commit. No statistical discovery control or real-market scope has been added.

The subsequent independent audit remediation requires a fixed comparison cohort,
and can abstain on a grammar candidate with incomplete inputs. Panel summaries
retain asset, cross-sectional and pooled definitions with no independence claim.
The challenge covers specified synthetic mechanisms and an out-of-grammar sine.
It estimates neither statistical discovery control nor transfer to real data.
Opening fills require separately defined labels, and no live calendar or cost
coverage has been approved. Formal acceptance needs an independent re-audit.

Exact market freshness uses the supplied scheduled reference for decisions
outside the close event. A caller without that reference must explicitly
declare a carry policy or use the matching close timestamp. Fixed-cohort
abstention deliberately excludes incomplete candidates even when many assets
remain eligible. The expanded audit's alternative partial-panel policy has
not been adopted. The pinned challenge and its replay remain descriptive.

## M6 independent calibration laboratory limits (agents/claude-m6-calibration), 2026-12-06

* **No production M6 engine has been calibrated.** No engine API exists. All lab results are exploratory pilots at R = 500.
* **The lab's reference Romano–Wolf arm (D, `bootstrap_se`) is over-sized in the pilots.** Pooled gating-null FWER is 0.059 [0.052, 0.068] at the primary setting, and 0.081 at L = 20. Holm stays at 0.04–0.06. Per-draw `iid` studentisation reduces this to 0.053 and 0.062 on paired markets, but it is valid only for martingale-difference scores. A long-run-consistent per-draw studentiser is not implemented, so D is not a known-good comparator. See `docs/calibration/M6_CALIBRATION_REPORT.md` §§3 and 5.
* **The pilot v3 console log was lost to a runner defect** (fixed in da0ed8b). The manifests and ledger are intact (`experiments/claude_m6_calibration/batch_9823a72/README.md`).
* **Weak signals (IC 0.02) and short single-instrument samples (n = 250) have low power** at the configurations studied. These are declared limitations, not criteria.
* **Stress families S1–S3 are out of assumption.** No error-control claim is made for them.
* **F18 (`require_tracked_executables`, Codex `55af15a`) refuses clean tracked runs** both on the Windows venv (PRQ-03: DLLs directory) and on stock Ubuntu 24.04 Python (PRQ-04: the `/usr/lib/python3.12/sitecustomize.py` symlink into `/etc`). On both platforms tested, this blocks registered runs, including Codex's own M5 challenge runner. A non-distribution Python was not tested.
* **PRQ-01:** RA-03's ordinal row fingerprints miss reuse when an extra or rescaled unused signal column is present.
* **PRQ-02:** code exec'd from a string is invisible to F18 (residual, by design).
* **A3 dedup at |corr| ≥ 0.9** leaves most proxy duplicates in place (duplicate rate 0.740, against 0.798 without dedup).
* **A5 mechanism recovery is capped at 0.5** by construction.
* **Literature references in the calibration documents are unverified.**

## M6 production calibration limits (agents/claude-m6-production-cal), 2026-12-06

The section above is kept as recorded. These updates apply to the production engine at `ffeeae8`.

* **PRQ-01, PRQ-03, PRQ-04 and PRQ-05 are resolved at `ffeeae8`.** They were independently observed on Windows and Ubuntu 24.04 (`results/claude_m6_calibration/prereq_probes_*_ffeeae8_*`). The F18 and PRQ-01 bullets above describe `55af15a`/`2db1439`.
* **PRQ-06 (Low, fail-closed, new):** on Windows, F18 refuses a clean tracked run when the project is reached through an 8.3 short-path alias, such as the default TEMP `C:\Users\WIBBLE~1\...`. Use long paths for registered runs.
* **PRQ-02** (exec'd strings are invisible to F18) is unchanged.
* **P-02 (High, design; measured):** family-wide abstention on a structurally zero column dominates the end-to-end `freeze_family` → `assess_family` path when there are few instruments.
  * The setup was a null family of 20 candidates with T = 300 per partition. The family abstained in 1.000, 0.998, 0.944, 0.462 and 0.026 of replications for A = 1, 2, 3, 5 and 10.
  * Abstention coincided with "≥ 1 candidate zeroed on every instrument" in 500/500 replications per cell.
  * With a single true signal at IC ≈ 0.1, power was 0.000 for A ≤ 3.
  * Source: `results/claude_m6_calibration/e2e_abstention_ffeeae8_lab1bdce9b.txt`.
  * The low null FWER (≤ 0.006) in this path comes from abstention, not size control. Whether a constrained zero fit is a per-hypothesis non-rejection or a family numerical failure is a production decision for the owner and Codex. The lab has not changed it.
* **The lab's DGPs do not exercise the validation fit.** Arms P and P_HOLM calibrate `evaluate_calibration` on supplied differences. They do not calibrate the full `assess_family` path, whose behaviour is shown by the P-02 experiment above.
* **The v5 production pilots are exploratory** (development seed, R = 500), and the production engine is **not accepted**. See `docs/calibration/M6_PRODUCTION_CALIBRATION.md` §5.
  * Within the main setting every family point estimate is ≤ 0.066.
  * If the true rates equalled those estimates, the C2 gate would pass with probability about 0.44 (illustration only).
* **P-08: short single-instrument designs.** At n = 250 and N = 1, the production engine's FWER on the Stambaugh null (N6) was 0.110 [0.085, 0.140]. No error-control claim is made for that design.
* **Block length under serial correlation.** (l, q) = (5, 2) over-rejects on overlapping-horizon dependence (N8 0.108). The engine's level depends on choosing l against a declared dependence span, which the lab's DGPs fix but real data does not.
* **P-09:** N2 (factor) is the production engine's highest family (0.060–0.070) in four of six settings, all sharing markets. This is unreplicated.
* **Not measured under the production engine:** stress families S1–S3; alternatives A2, A4, A5, A7, A8; a declared-span-4 N8 setting.

