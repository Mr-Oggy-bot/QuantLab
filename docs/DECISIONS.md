# Decision Log (ADRs)

Format: ID — date — decision — rationale — status. Entries are append-only. Superseded
decisions are marked, never deleted.

**D-001 — 2026-12-05 — Python 3.12.10 (not 3.15).** The `py` launcher's default is 3.15,
which the scientific stack (numpy/scipy/arch/cvxpy wheels) may not support. 3.12 is
installed and has broad wheel coverage. `requires-python = ">=3.12,<3.13"` until
compatibility with newer versions is verified. *Accepted.*

**D-002 — 2026-12-05 — Minimal M0 dependencies:** numpy, scipy, pydantic (runtime); pytest,
hypothesis, ruff (dev). pandas/polars, statsmodels, arch, cvxpy, duckdb, pyarrow and sympy
are deferred to the milestones that need them. *Accepted.*

**D-003 — 2026-12-05 — Virtual environment outside OneDrive** at
`C:\Users\wibblebonk\.venvs\quantlab`. A venv inside a synced folder causes sync churn and
file locks. **Recommendation pending human decision:** move the repository itself out of
OneDrive (sync conflicts could corrupt append-only ledgers; see THREAT_MODEL T17). *Venv
accepted; repo location open.*

**D-004 — 2026-12-05 — Windows-native primary, WSL2 optional.** WSL (Ubuntu-24.04) exists
but is not used in M0. CI is defined for ubuntu and windows (not yet executed). *Accepted.*

**D-005 — 2026-12-05 — RNG: `SeedSequence(seed).spawn(4)` + PCG64, fixed stream roles,
time-major single draws.** This gives independence between components and prefix stability
(no future dependence). Roles are append-only. *Accepted.*

**D-006 — 2026-12-05 — Timing convention:** `returns[t]` is realised over `(t-1,t]` and
`signals[t]` is known at the close of `t`. The only legal pair is `(s_t, r_{t+1})`.
*Accepted.*

**D-007 — 2026-12-05 — No empty scaffolding.** Subpackages from the suggested layout are
created when their milestone starts. This avoids importable-but-empty modules that look
implemented. *Accepted.*

**D-008 — 2026-12-05 — Config: TOML + frozen pydantic models with `extra="forbid"`.
Manifests: exclusive-create JSON + append-only JSONL ledger. Outputs are identified by array
content hash.** TOML is in the standard library (`tomllib`). Content hashes avoid npz/zip
timestamp nondeterminism. *Accepted.*

**D-009 — 2026-12-05 — Git initialised, no commit made.** Commits are left to the human
owner. Until the first commit, manifests record `git.commit = null` with an explicit
"code state is NOT pinned" note. The three M0 smoke manifests therefore do not pin code.
After the first commit they should be re-run (new run_ids; the old runs stay). *Pending
human action.*

**D-010 — 2026-12-05 — Licence unset.** Choosing a licence (MIT/Apache-2.0/proprietary) is
the owner's decision. *Pending human decision.*

**D-011 — 2026-12-05 — Multivariate-t innovations** (common χ² mixing) instead of independent
univariate t's mixed through a Cholesky factor. Exact scaled-t marginals and exact
correlation `c`. Tail dependence is a side effect and is documented. *Accepted.*

**D-012 — 2026-12-05 — Added per-signal Bonferroni null test after mutation testing.** The
pooled p-value calibration test missed a mutant with IC = 0.1 confined to one of 50 signals.
The new test detects single-signal leaks of |IC| ≳ 0.017 at the tested size. *Accepted.*

**D-013 — 2026-12-05 — Planted-market ground truth is information-set-relative.** With φ > 0,
returns are autocorrelated (`ρ²φ`), so past-return rules have a true edge. Campaign truth
functions must account for this. *Accepted; implementation in M5.*

**D-014 — 2026-12-05 — Homogeneous assets in M0** (scalar μ, σ). Heterogeneous parameters
are deferred to M1. *Accepted.*

**D-015 — 2026-12-05 — GPU not used.** nvidia-smi was blocked by permissions in this session.
WMI reports the RTX 4060 Laptop GPU (its AdapterRAM field caps at 4 GB, so the 8 GB VRAM is
unverified). No research question in M0–M3 needs a GPU. *Accepted.*


**D-016 ? 2026-12-05 ? Owner-authorized M0 remediation.** Initial local
baseline commit 9952baa; relocation by verified copy to C:/Projects/QuantLab,
original retained; MIT for original code; Yahoo/yfinance excluded pending
verified terms. Supersedes pending D-003, D-009 and D-010. Historical manifests
and ledger entries remain unchanged.

**D-017 ? 2026-12-05 ? Budgets and edge definitions.** Pilot limit: 30 minutes
per configuration; maximum planned final campaign budget: 24 CPU-hours.
No full Cartesian design is authorized. Statistical edge is nonconstant
conditional expectation under named information. Incremental edge is a change
relative to a specified baseline conditional expectation. Gross and net
economic edge require a feasible rule, benchmark and specified costs.

**D-018 ? 2026-12-05 ? Environment repair.** Prescribed venv initially failed
because its CPython312 base executable was missing. Restored Python 3.12.10
using the official Python Software Foundation signed installer (Valid signature,
installer exit 0). Venv launch and pip check now succeed. Editable project path
still points to original and must be rebound before tests. No new dependency.

**D-019 ? 2026-12-05 ? Manifest schema 2.** Preserve v1 readers. Capture
all installed distribution versions, source-file hashes and aggregate digest,
RNG, dataset aggregate hash and elapsed wall/CPU time. Official execution
requires clean Git; default execution is exploratory. Source inventory excludes
results/experiments output trees; Git dirtiness includes these trees.


**D-020 ? 2026-12-05 ? M0 remediation acceptance.** Current-session tests,
mutation checks, clean install and byte-identical historical output reproduction
are recorded in M0_REMEDIATION_REPORT.md. Gate met locally; preserve CI and
cross-machine limitations. Commit M0 remediation before starting M1.


**D-021 ? 2026-12-05 ? Truth and operational oracle boundary before M1.1.**
Information-relative truth has analytical/numerical/empirical/unresolved statuses.
Research accepts an exact observable-only immutable contract. This is not a hostile
code sandbox; prefix/independent-reference tests complement metadata validation.
New oracle_state field does not change M0 arrays or historical ground_truth.

**D-022 ? 2026-12-05 ? M1.1 factor laboratory.** New factor_market@1.0.0,
with mathematical specification and thresholds in M1_1_SPECIFICATION.md.
Before execution, corrected the Student covariance-SE derivation to include
(2*kappa-1)*S_ij^2, not kappa*S_ij^2. No observed results informed thresholds.
Pilot configs/m1_1_pilot.json uses 385 replications from worst-case MC precision,
paired null/planted nuisance levels, serial execution and one BLAS thread.
No new dependency, no factor-PCA identifiability claim.


**D-023 ? 2026-12-05 ? M1.1 acceptance and limits.** Gate met from full
regression suite, independent algebra, targeted size/power/coverage pilot,
mutation failures and ledger rederivation. Preserve elevated small-sample null
rate and weak-effect power; no thresholds changed. M1_1_ACCEPTANCE_REPORT.md
records exact evidence. Overall M1 stays open. Official execution additionally
requires importing project source from the recorded repository. Summary IC
calculation now processes one signal at a time to bound temporary memory;
generator arrays and M0 stream versions are unchanged.


**D-024 ? 2026-12-05 ? M1.2 independent oracle dependency.** Add optional
oracle dependency arch>=9,<10 (installed version recorded with the next environment
snapshot). Its pandas/statsmodels transitive dependencies are needed only for
independent GARCH estimation, not runtime simulation. Primary arch fit/forecasting
documentation inspected; local installed source/API will verify version differences.
Do not interpret deterministic initialization at unconditional variance as a draw
from the strictly stationary volatility distribution.


**D-025 ? 2026-12-05 ? Mandatory arch oracle blocked by Windows policy.**
arch 9.0.0 installation succeeded, but import failed in pandas._libs.tslibs
conversion: `ImportError: DLL load failed while importing offsets: An Application
Control policy has blocked this file.` Do not disable/unblock/copy/rename native
binaries to bypass policy. Request an approved environment or normal policy approval.
GARCH remains exploratory and its acceptance gate open. Complete independent
scalar/moment tests and record the full required suite failure honestly; do not
advance M1.3. Arch simulation/parameter-fit validation cannot be claimed executed.


**D-026 ? 2026-12-05 ? Owner-authorized Linux independent oracle.** WSL2
Ubuntu-24.04 and Docker Desktop are available outside the tool filesystem sandbox.
Use the existing Ubuntu distribution and isolated Python 3.12 venv; do not alter
Windows Application Control. Pin core numerical/oracle packages to the observed
Windows versions in requirements-linux-oracle.txt and verify all imports. Preserve
Windows failures. Cross-platform floating comparison fixed before observation:
rtol=1e-12, atol=1e-14 on matched-version seeded arrays; float64 rounding and stable
AR/GARCH error amplification motivate this conservative engineering tolerance.
Do not replace the Windows golden hash. Full Linux checks and independent arch
recursion/fit campaign must execute before the GARCH gate can pass. Add Linux CI;
remote CI remains unexecuted until actual evidence is available.


**D-027 ? 2026-12-05 ? Linux reference genuinely executes; finite-sample
limitations retained.** Independent arch recursion passed and the preregistered
parameter pilot completed in WSL2. All fit attempts and CI coverage are retained;
Student alpha coverage falls below the nominal asymptotic level and is not relabelled
as calibrated. Arch is an evaluation oracle, not a validated research CI procedure.
The Linux full suite exposed a smoke config name/stem mismatch; correct only its
name before rerunning. No statistical threshold or golden hash changes.


**D-028 ? 2026-12-05 ? M1.2 accepted with Linux independent oracle.**
Actual arch recursion and repeated fits, full Linux suite, unchanged statistical
gates, mutation failures and Windows/Linux array comparison support the subgate.
M1_2_ACCEPTANCE_REPORT.md records commands and manifests. Keep finite-sample
CI undercoverage and deterministic-initialization limits. Windows Application
Control remains intact and its failures remain evidence. Remote CI unexecuted.


**D-029 ? 2026-12-05 ? Preserve original evidence bytes in Git.** Audit found
Git core.autocrlf normalized protected file line endings in stored objects while
leaving original working files unchanged. Set experiments/** and results/** to
-text in .gitattributes. Re-stage original, unmodified bytes, checking every
protected working-file hash before/after. This changes only Git storage
representation, not experiment contents or files; no manifest/ledger is opened
for writing. Keep the old commits and mismatch audit. New Git objects must match
raw evidence hashes for reproducible checkout.


**D-030 ? 2026-12-05 ? M1.3 SV filtration and leverage.** Use next-period
leverage to preserve zero conditional mean. Student leverage parameter is the
Gaussian-driver correlation, with its standardized-return correlation separately
computed. Observable variance filtering remains unresolved; oracle variance is
labelled as a different filtration. Six-stream RNG metadata is recorded per new
generator without changing any M0/GARCH arrays. Preregister M1_3_SPECIFICATION.md.


**D-031 ? 2026-12-05 ? M1.3 accepted.** Independent recursion/moment and
conditional-law tests, complete Linux suite, preregistered six-case mean pilot,
mutation failures and ledger rederivation support the subgate. Retain the elevated
leveraged-null pilot result. No tolerance changed. Shared mean-pilot failure
receipts are tested; unresolved observable variance filtering stays unresolved.


**D-032 ? 2026-12-05 ? M1.4 hidden-state truth.** Distinguish regime-only
coefficients from observable-information prediction; opposite signs can cancel
marginal mean predictability. Exact forward oracle is evaluation-only for
decay=1; age filtering with decay remains unresolved rather than approximated
silently. Initial age zero and stationary-limit statements are labelled.


**D-033 ? 2026-12-05 ? M1.4 accepted.** Complete Linux suite, independent
transition/duration/covariance/filter checks, preregistered pilot, mutations and
ledger rederivation support the subgate. Preserve unresolved state-age filtering
and distinction between raw regime coefficients and observable predictability.
No research strategy or true-parameter filtered feature export is introduced.


**D-034 ? 2026-12-05 ? M1.5 causal structural parameter paths.** Interpolate
B,Q,d,mu,C, deriving covariance; transition return laws by independent mixtures
with preserved covariance. Future schedule does not alter prior draws. No
breakpoint/path export to research. Preregister M1_5_SPECIFICATION.md.


**D-035 ? 2026-12-05 ? M1.5 accepted.** Full Linux suite, independent
parameter/timing/covariance/degradation oracles, fixed mean pilot, mutations and
ledger rederivation support the subgate. Interpolation cache is included in the
conservative memory guard. No criterion loosened; no economic claim.


**D-036 ? 2026-12-05 ? M1.6 distinguishes bias from truth.** Correlated
innovations preserve the beta=0 mean null. Preregister detection of naive-OLS
miscalibration rather than falsely requiring nominal size in a known stress setting.
Use an exact pathwise bias decomposition; do not silently apply an unverified
first-order approximation or claim a biased slope is genuine predictability.


**D-037 ? 2026-12-06 ? M1.7 gate correction proposed; awaiting owner review.**
The old generic ACF preservation/cutoff claim is mathematically false for stationary
bootstrap and imprecise for moving blocks. M1_7_GATE_PROPOSAL.md derives exact
conditional finite-source checks with fixed pre-execution uncertainty bounds.
No bootstrap tests have run and the original gate has not silently been changed.


**D-038 ? 2026-12-06 ? M1.6 accepted as a generator and diagnostic.**
Complete suite, independent innovation/OLS identities and preregistered bias
diagnosis met the gate. Naive stress size/coverage failed and stay failed.
Do not use those intervals as a calibrated research procedure. No truth label
changes or tolerance relaxation. Prior unchanged mutation evidence is reused.


**D-039 ? 2026-12-06 ? Scoped hypothesis truth API and final planning.**
Query only named observable information sets, horizon one and asset zero; abstain
for unsupported dynamic/filter/economic claims. Specify gross rule/benchmark and
explicit zero costs before a net label. Unknown is not false. Attribution Graph
novelty and general label-improvement remain unverified. M2 plan is conditional
on completion of M1; no M2 data or features started.


**D-040 ? 2026-12-06 ? Owner approved corrected M1.7 criterion with conditions.**
Preserve the original claim as historical, derive the exact conditional circular
stationary-bootstrap expectation, cite Politis/Romano (1994), separate moving-block
criteria, justify R=385 and seven MC SE with a precision cap, use independent-path
uncertainty and deterministic oracles, validate restart/geometric/wrap/joint behavior
and edge cases, and detect incorrect-probability/fixed-length/wrapping mutations.
M1.7 is permitted to implement; other gates remain unchanged.


**D-041 ? 2026-12-06 ? M1.7 corrected gate accepted.** Owner-approved separate
MBB/stationary exact expectations, independent-path MC precision cap, geometric/
restart/uniform tests, deterministic Markov proof and five mutation failures passed.
No other acceptance criterion changed. Preserve original claim and its reason for
replacement; do not call resampled returns a universal null.


**D-042 ? 2026-12-06 ? M1.8 controlled currency cost model.** Explicit close-time
fills earn next-period returns; fixed fees and absolute-notional rates use distinct
units. Quote paths are ex-post execution inputs, not future research features.
Analytical net truth is limited to stated rule/benchmark/distribution assumptions;
folded-product dependence is derived, not assumed independent. No backtester built.


**D-043 ? 2026-12-06 ? M1.8 accepted with controlled assumptions.** Full Linux
suite, independent bills/units/timing, liquidity moments and numerical folded-law
integration, four-case independent-path pilot and five mutations support the gate.
Negative net advantages remain negative; no empirical market-impact claim.


**D-044 ? 2026-12-06 ? Final M1 audit coverage.** Add actual regime/coefficient
exfiltration mutations into legal-shaped features; independent predictor-invariance
tests must detect them. Direct squared-return ACF validation uses 385 independent
paths per GARCH/SV Gaussian/Student case, lags 1/2/5, fixed 7-MC-SE criterion and
SE cap .005. Chosen GARCH parameters have finite eighth moments; no finite SE
claim is made for infinite-moment cases. No earlier threshold changes.

**D-045 ? 2026-12-06 ? Scope stationary reference truth correctly.** A unique
stationary distribution does not by itself imply convergence from every initial
condition for periodic chains. The legacy regime metadata field named
stationary_limit_marginal_signal_slope is a stationary-regime reference value;
a literal time-limit interpretation additionally requires convergence/appropriate
initialization. Query API abstains for unsupported dynamic cases; forward filtering
for decay=1 remains valid at finite times. No old manifest, value or generator
array is changed; the field's legacy naming limitation is documented explicitly.


**D-046 ? 2026-12-06 ? Final M1 local gate accepted with explicit limits.**
All eight sequential execution gates, final full Linux regression/lint/format,
actual truth-exfiltration mutations, direct finite-moment volatility ACF campaign
and read-only evidence/registry audit executed. Record 200 passed in 80.77s,
38 unique detected mutants and 25,410 mixed evaluation records with receipt links
in M1_FINAL_AUDIT.md. Preserve failed calibrations and Windows policy failures.
External human audit, remote CI and another-machine reproduction remain unexecuted;
local acceptance is not a claim that these occurred. No threshold other than the
explicitly approved bootstrap correction changed; no M2 implementation begins here.


**D-M3-01, 2026-12-06. Owner-authorised parallel M3 track before the M2 gate.**
AGENTS.md §8 forbids starting milestone N+1 before N's gate. The owner explicitly
authorised Track B: M3 accounting/execution/backtesting is developed in parallel with
M2 on branch `agents/claude-m3`, against deterministic M1 synthetic markets only. M3 may
reach a *synthetic-data implementation checkpoint*; final M3 acceptance still requires
the verified M2 data infrastructure and is not claimed. No real or sealed data is read.
ADRs from this track use the `D-M3-xx` namespace to avoid collisions with M2 numbering.

**D-M3-02, 2026-12-06. Execution timing conventions.** Decisions at CLOSE(t) fill at
CLOSE(t+d) (`close`, d ≥ 0) or OPEN(t+1+d) (`next_open`). `close, d=0` is the M0/M1
convention and is labelled an idealisation ("instantaneous"); M3 research reports use
d ≥ 1. `next_open` is rejected for data without opens rather than inventing open prices.
Orders are share quantities; buys are scaled by a common factor to keep cash ≥ 0; no
silent renormalisation of infeasible targets. Dividends: cash per pre-action share,
applied before same-day splits (aligned with the M2 contract). Spec:
docs/M3_EXECUTION_SPECIFICATION.md; contract: docs/contracts/EXECUTION_CONTRACT_V1.md.


**D-M3-03, 2026-12-06. Accounting oracle arithmetic and tolerance reading.** The
independent oracle uses 60-digit `decimal` arithmetic. Exact `Fraction` was tried first;
it did not finish a 60-period, 4-asset run within 120 s because denominators compound.
ACCEPTANCE §M3 "agree to 1e-12" is applied as an **absolute** 1e-12 with initial capital
1 (equivalently 1e-12 relative to initial capital). An absolute 1e-12 at capital 1e6 is
below float64 resolution (≈2e-10) and is not claimed. This reading needs human review;
no tolerance was loosened after observing a failure.

**D-M3-04, 2026-12-06. Defects found by the independent checks, fixed before any
campaign.** (a) Float cash residue (~1e-17) after a binding cash constraint produced
~1e-18-share "dust" buys. These would each pay a full fixed fee. Scaled buys with
notional ≤ 1e-12·NAV are now cancelled, and the spec and oracle state this rule.
(b) Sharpe of an exactly constant series returned ≈1.2e17 because the float sd was
≈2e-18. Constant input now yields an undefined (NaN) Sharpe and zero volatility.
Both were found by tests (oracle comparison seed 38; Hypothesis), not by inspection.

**D-M3-05, 2026-12-06. Inference for performance.** Metric functions return point
values only. The naive i.i.d. t-test and the Newey–West test exist to *measure* what a
researcher would conclude; they are not certified. Campaign decisions use independent
seeds as the unit (paired, common random numbers) with a preregistered Bonferroni
rule. No Sharpe CI is reported as reliable. The M1.6 naive stress calibration failure
remains recorded and is not relabelled.

**D-M3-06, 2026-12-06. Fault injection isolation.** Phantom Alpha defects live only in
`quantlab/backtest/defects.py`, imported only by `quantlab/evaluation/phantom_alpha.py`
(AST-tested). The engine exposes a `_execute_orders` hook solely so a labelled subclass
can inject cost omission; no flag or switch in production code enables a defect.

**D-M3-07, 2026-12-06. Campaign runtime: no tracemalloc; budget-only amendment.**
`tracemalloc` slowed the Phantom Alpha runner about 25×, so it was removed. Peak memory
is recorded as "NOT MEASURED" rather than estimated. v1 (3600 s budget) could not
complete under machine load. `configs/m3_phantom_alpha_v2.json` changes only the
wall-clock budget, to 7200 s, and was committed (a272307) before any v1 or v2 outcome
was analysed. All refused, aborted and budget-infeasible attempts are retained with
ledger events. Lesson for M5: compute budgets are part of the preregistration and need
a measured throughput under realistic load.

**D-M3-08, 2026-12-06. Phantom Alpha v2 outcome recorded as exploratory synthetic
evidence.** Run `20261205T213529655911Z_m3_phantom_alpha_pilot_v2` completed within its
amended budget (2978 s wall). All 16 preregistered primaries were decided *supported*
at the fixed Bonferroni α = 0.05/16. The decisions were recomputed independently from
`backtests.jsonl` (`scripts/m3_verify_phantom_alpha.py`, scipy only), and the means
are identical. H1, H2 and H4 act as positive controls: their sign is mechanically
determined per seed. H3 and H5 are the informative results. No threshold, hypothesis
or analysis was changed after the outcomes were seen. Secondary results stay "no
decision", including the unexpected return-momentum instantaneous Sharpe change. The
evidence covers only this synthetic design and says nothing about real strategies.
