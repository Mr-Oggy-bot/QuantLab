# M6 statistical input and output contract

Version `m6-v1`, published December 6, 2026. The prerequisite commit is
`55af15a0a854ae53ad5ccb9a44c8e03b366ea680`. The owner authorized synthetic
research. The question of error control and power remains open.

## Frozen family

`quantlab.falsification.family.freeze_family` consumes one complete anchored
M5 search ledger, its `SearchResult`, observable discovery and validation
views, and a fixed `EvaluationCohort`. The caller supplies the source dataset
identifier, registered protocol SHA-256, test plan and assessment-independent
seed roots. The start and terminal search
receipts and every proposal/outcome pair are bound to the ledger digest. A
receipt records the search budget, information sets, selection rule, frozen
rank and orientation, expression and program identity, validation fit, family
size, horizon, benchmark, estimand, code version and assessment cohort. A
digest covers this receipt. The history reference preserves failed, duplicate
and unselected attempts without copying them into the tested family.

Select the first `k` ranked M5 expressions. A selected expression with a
degenerate validation fit blocks the family. There is no replacement from
lower ranks. Chronicle cutoffs, purge, embargo and disjoint observable paths
follow the Phase 0 contract. The caller must justify the relation between
selection data and assessment. Chronological separation alone does not imply
the conditional validity required after adaptive selection.

## Predictive estimand and cohort

Fit one validation-only line per instrument using the frozen orientation of
each candidate. Its slope on the oriented expression is constrained to be
nonnegative. The common benchmark predicts each instrument's validation mean
label. For candidate j and assessment origin t the contribution `d[t,j]` is
the equal-instrument mean of benchmark squared error minus candidate squared
error on the corresponding matched M5 label. Label and input availability
must follow the source timing contract. Freeze the roster, cohort ID, ordered
origins, regular grid step and first origin index. Require complete coverage
from every member. No candidate-specific deletion, imputation, dropping of
tests or post-assessment sign flip is permitted. The inferential observation is
the time row and cross-sectional dependence may be arbitrary. A separately
registered source may supply aligned differences directly to the numerical
kernels for calibration. Its estimand and orientation must be explicit.

## Numerical reference interface

`quantlab.falsification.testing.adjust_pvalues(pvalues, adjustment)` accepts
one finite vector in `[0,1]`, in input family order. Unadjusted inference is
marginal. Bonferroni and Holm target FWER under arbitrary joint dependence
given valid marginal p-values. BH targets FDR under independence or PRDS on
the true nulls. BY targets FDR under arbitrary joint dependence given valid
marginal p-values. These statements require valid marginal inference and the
specified selection/assessment relationship. [Benjamini and Yekutieli (2001)](https://www.math.tau.ac.il/~ybenja/MyPapers/benjamini_yekutieli_ANNSTAT2001.pdf)

For every test j, H0 is `E[d_tj] <= 0` and H1 is `E[d_tj] > 0`. The declared
iid Gaussian baseline uses an upper Student t tail on `sqrt(n) * mean / s`,
with `n-1` degrees of freedom, sample standard deviation and at least 3 usable
rows. IID applies to rows and is incompatible with overlapping multi-step
labels for the production predictive adapter. BH's cross-hypothesis assumption
is declared separately. The iid bootstrap is a numerical reference only.

`testing.evaluate_differences` accepts an `n × m` float64 matrix in time-row,
family-column order, a typed `TestPlan` and the independently recorded
data/selection seed roots. A `BootstrapPlan` supplies method, seed, draws,
fixed block length and Bartlett lag. Moving-block and stationary methods reuse
M1 index generators. Draw one index vector for the full family on each draw.
Weakly dependent stationary inputs, a stable mean and covariance, positive
long-run variance, adequate moments and a design-justified block and bandwidth
are required. Breaks, unstable regimes, heavy tails without moment support and
disputed selection independence are unsupported. Production moving/stationary
bootstrap requires at least `max(20, 4 * block_length, 2 * (lag + 1))` rows,
`1 <= lag < block_length`, and `declared_span <= lag`. The predictive adapter
uses at least `horizon - 1` for the span and includes any larger dependence
horizon declared by the split. Caps are 20 tests, 8,192 rows,
4,999 draws, and lag 64. These bounds limit computation and specify no
acceptance or calibration thresholds.

For each column, observed `T` is `sqrt(n) * mean / sqrt(LRV)`. LRV is the
Bartlett-weighted sum of sample autocovariances, each divided by `n`, through
the declared lag. Resample the centered source. For the moving-block plan
subtract its exact position-weighted conditional expected mean (including the
truncated final block). IID and stationary plans use the uniform source mean.
Recompute LRV for each replicate. A nonpositive or nonfinite LRV in any member
or draw yields numerical failure for the family. No conditioning on successful
draws. Replay is bound to PCG64, explicit bootstrap seed, plan and environment
version. Comparison includes equality, with p-value `(1 + exceedances)/(B+1)`.

`testing.romano_wolf(observed, bootstrap)` accepts a finite length-m statistic
vector and `B × m` matrix of null statistics sharing the same replicates. Step
down from the largest observed statistic, using the replicate maximum of the
remaining columns. Exact ties are removed together after one calculation. The
adjusted p-value is the running maximum of the step p-values, mapped to the
input order. With observed `(3,2,2)` and draws `(4,0,0)`, `(0,3,0)`,
`(0,0,2)`, `(0,0,0)`, marginal p-values are `(2/5,2/5,2/5)` and stepdown
values are `(3/5,3/5,3/5)`. The error-control target is asymptotic FWER under
valid joint resampling and the registered selection conditions. The plus-one
count defines Monte Carlo resolution. [Romano and Wolf (2005)](https://users.ssc.wisc.edu/~behansen/718/RomanoWolf2005.pdf)

## Reports and economic input

Reports include the frozen family receipt, cohort, data digest, mean effect,
standard error, raw statistics, excess counts, p-values, adjustment objective,
test assumptions, bootstrap configuration and descriptive Monte Carlo
resolution. Candidate calculations pending empirical calibration are
inconclusive and may report whether their p-value meets the registered alpha.
Separate status values cover invalid input, unsupported inference, missing or
insufficient data, numerical failure, and independently validated rejection
or non-rejection. Non-rejection means the test did not provide sufficient
evidence under its stated design.

The SPA input binds the same candidate IDs to aligned M3 net NAV returns on
one economic interval, a preregistered benchmark, execution assumptions, cost
model ID and interval identity. The performance differential is candidate
net simple return minus benchmark net simple return. The composite null is
`max_j E[d_tj] <= 0`. Hansen's studentisation and sample-dependent recentering
need separate calibration. This interface reports matched economic outcomes
and the unvalidated status. [Hansen (2005)](https://www.tandfonline.com/doi/abs/10.1198/073500105000000063)

Claude owns the independent oracles, calibration scenarios, power analysis and
False Alpha Challenge runner. Start with fixed small matrices for the numerical
reference APIs, then compare end-to-end reports with registered synthetic
scenarios. Record application scope, failures, size and power before any M6
acceptance. Proposal limits of 999 draws, 200 exploratory replications and
1,000 confirmatory replications remain candidate settings pending runtime
measurement and preregistration.

## Independent handoff

The numerical oracle reviewed through Git is
`ec602236940b9bf6ad63b85f8642a6e4053d0dd0` on the Claude calibration branch.
Expose its `calibration_lab` package on `PYTHONPATH` alongside the production
`src` directory and run `python scripts/m6_verify_reference.py`. The bridge
compares multiplicity adjustments, finite maxT matrices including exact ties,
and fixed-lag HAC standard errors. Production moving blocks are noncircular.
The laboratory's circular block arm and its bootstrap standard-error options
are separate reference designs. Production abstains on nonfinite draws and
degenerate columns, so finite-matrix agreement alone does not cover those
policy differences. Use the production `BootstrapPlan` for a matched size or
power run and report abstention rates by DGP and family composition.
The exploratory pilot designs in `8663b51` use the laboratory's own arms.
The 50-member frozen-family sensitivity exceeds the production bound and
can serve as a laboratory stress case. The production three-partition fit
can be compared through time-row loss differences under a separately logged
design.

The engineering results include the commands, source fingerprints and an
example family report with its fixture declaration and history. The
implementation is a local overlay on the prerequisite pin. The example
demonstrates report encoding and provenance. An independently pinned campaign
and validated scope remain required for any M6 acceptance decision.
[Engineering results](../results/m6/implementation/)
[Source fingerprints](../results/m6/implementation/source_files.sha256)
[Example family report](../results/m6/implementation/bound_report_fixture/report.json)

## Public calibration API v1

Published for lab integration against candidate checkpoint
`2db14394016367fbb529188a8b1205baaa4b77cc`. The verified public API is exposed
as `quantlab.falsification.calibration` at `ffeeae8403f1b52ec781c3558501ca663ecaf5cc`.
Use the public imports for the lab adapter. [Calibration-ready handoff](CODEX_M6_CALIBRATION_READY.md)

| Public name | Contract |
|---|---|
| `CalibrationCandidate` | Stable string `identifier` and frozen `orientation` in `{-1, +1}`. |
| `CalibrationFamily` | Ordered `candidates` tuple, `cohort_id`, `benchmark` and `estimand`. `.identity` is a deterministic SHA-256 receipt. `from_frozen(family)` uses the production `FrozenFamily` identity and its frozen metadata. |
| `EvaluationObservations` | `family_id`, strictly increasing regular `origins` tuple, aligned float64 `differences` matrix and `step` grid spacing. Values are already oriented paired differences on a common cohort. The engine never receives simulation truth or re-estimates direction here. |
| `evaluate_calibration(family, observations, plan, *, seed_roots=(), indices=None, retain_bootstrap=False)` | Calls the production test engine. A supplied joint integer index matrix has shape `(draws, rows)` with zero-based index values and an eight-million-cell bound. With no matrix, the engine uses the registered plan and PCG64. The supplied matrix and configured method must describe the same design for scientific calibration. |
| `CalibrationResult` | Identifies the family, cohort, production `TestResult` and computational diagnostics. `.reject_at_alpha` is the tuple of candidate threshold decisions, with `None` for abstentions. `.bootstrap_statistics` is available when explicitly requested. `.single_step_p` and `.simultaneous_lower_bounds` describe the maxT reference when draws are available. |
| `TestPlan`, `BootstrapPlan`, `Adjustment`, `Dependence`, `PDependence`, `Resampling`, `Studentization`, `Decision` | Public typed design, dependence declarations, explicit seed, draw and block configuration, statistic and outcome vocabulary. |

`Studentization.PER_DRAW_HAC` preserves the production calculation. Two
separately named diagnostics, `PER_DRAW_IID_EXPERIMENTAL` and
`FIXED_HAC_EXPERIMENTAL`, support matched exploratory comparisons. They require
an explicit bootstrap plan and are unavailable on the production assessment
entry point. Neither inherits the theoretical scope or numerical results of
the production configuration. Nonfinite or degenerate observations cause
family-wide abstention in the production engine. Candidate threshold flags
serve the calibration scorer. They carry `inconclusive` status until separately
validated by the owner and independent lab.

The public endpoint is score-level. Use `assess_family(frozen, market)` for
production expression evaluation with lineage. That path enforces partition
boundaries and never accepts external indices. Claude's independent runner
retains responsibility for frozen-family chronology, market generation and
truth scoring on synthetic score-level fixtures.
