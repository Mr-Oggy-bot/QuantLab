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

At the final pin, three unchanged expanded assertions still require Claude's
independent disposition. They exercise a different incomplete-panel ranking
policy or omit a scheduled reference on off-close decisions. The separate
fixture checks document the implemented contracts. Historical replay under
the current WSL2 environment still has the same seven M1 hash mismatches.

## Conditional synthetic foundation and M6 prerequisites

The owner's acknowledgment of `72db8ac` allows synthetic M6 development after
the prerequisite checkpoint. A fixed reference supplied to M2 is restricted
to a single decision date. Automatic off-close schedule mapping across dates
is outside the adapter's contract. A chronological embargo applies the
declared dependence horizon. It cannot establish independence for arbitrary
processes. Disjoint observable row fingerprints screen for reuse on ordinal
paths, and the experiment protocol must independently justify their sampling.

Tracked source and live module/stack checks harden supported Python campaign
entrypoints. The declared Python installation is a trust boundary. Unregistered
dynamic code execution, arbitrary subprocesses and native dependency internals
require a separately controlled runner. For M4, values-only momentum remains
available for legacy callers. Research joins must use the indexed interface
with observation, availability and label times. The seven historical Linux
replay mismatches, synthetic-only challenge scope and external-data requirements
remain open.

## M6 candidate inference

M6 formal acceptance and independent empirical size and power remain open.
Finite-bootstrap results and descriptive threshold crossings remain
inconclusive. A supplied design describes stationarity, moments and the
selection/assessment relationship. The implementation checks dimensions,
partitions and declared scope. It cannot establish those stochastic assumptions
from a single path. All tested families require a complete common cohort.
Chronological and independent synthetic partitioning remain separate design
options. The SPA adapter reports aligned after-cost outcomes subject to its
declared execution and cost identities. SPA calibration and real-market
acceptance remain open. [M6 specification](M6_STATISTICAL_SPECIFICATION.md)

### Calibration checkpoint limits

The legacy ordinal adapter errs on the side of rejection when two unrelated
tapes contain an exactly repeated label panel and carry no trusted lineage.
Use stable source coordinates to document observation reuse through feature
transformations. The overlap checks enforce label separation. Statistical
independence can still be affected by historically shared inputs, persistent
features and short embargoes. The calibration protocol must declare that
relationship.

The registered executable inventory recognizes installed file hashes, the
selected Python installation and the recognized platform startup locations.
It is a file-based research receipt. It cannot account for Python code executed
from a string and gone before the inventory snapshot, implicit native loads,
or malicious interpreter behavior. Keep dynamic or external execution outside
the registered runner. The original PRQ-02 observation is retained. Portability
on additional Python distributions and platform-specific ownership mechanisms
requires verification. The seven historical M1 replay hash differences remain
unresolved.

## Quickstart scope, 2026-12-21

The smoke examples test deterministic regeneration in the current environment.
They cannot establish cross-platform identity, resolve historical replay
differences or establish search power. A clean-install replay of the new
instructions is pending.
