# M6 statistical falsification specification

M6 asks whether a discovery process can control errors while retaining power
for genuine predictive mechanisms. The implementation supplies candidate
procedures for synthetic designs and a contract for independent tests. Size,
power and assignment of a validated decision remain open.

## Selection, validation and assessment

An M5 search ledger is a pinned sequence of proposals and outcomes, including
duplicates, rejections and failures. `freeze_family` checks its digest and
chain in a bounded snapshot. It verifies the search provenance, candidate
evidence and rank, and takes a fixed prefix of the ranked archive. It binds the
resulting subset to a validation fit, registered cohort, benchmark, test plan
and bootstrap seed policy. Interpretation concerns the specified error rate
over that assessed family conditional on valid selection separation. The
explored search population remains in its anchored ledger. Repeated testing,
replacement after an abstention and tuning after assessment require separate
design and accounting. `protocol_sha256` identifies caller-supplied registration
evidence. An external timestamp or an independently verified Git trail is
needed to establish when it was registered.

M2 and M1 labels enter through `MarketData.predictive_rows`. Let `Y[t,a]` be
the matched return label of asset `a` at decision origin `t`. Define `X[t,a,j]`
as candidate `j` evaluated using the observable expression times its discovery
orientation. For each asset compute `μ[a] = mean_validation(Y[a])`,
`x̄[a,j] = mean_validation(X[a,j])` and the constrained validation slope
`β[a,j] = max(0, Σ(X−x̄)(Y−μ)/Σ(X−x̄)²)`. The candidate is
`μ[a] + β[a,j](X[t,a,j]−x̄[a,j])`. With `A` fixed assets, the assessment
differential is

```text
d[t,j] = (1/A) Σ_a [(Y[t,a] − μ[a])² − (Y[t,a] − candidate[t,a,j])²].
```

Inference operates on the synchronized vector of time-row contributions. All
members use the same origins and weights. Missing cells or a degenerate fit
abstain. A fitted zero slope on every asset yields a zero differential and
therefore an undefined studentized statistic. The family abstains and remains
visible in the report. A positive effect improves squared prediction loss on
the named synthetic design. Execution costs and investment outcomes are
separate estimands. [Statistical contract](../coordination/CODEX_M6_STATISTICAL_CONTRACT.md)

## Statistical procedures

The null is `E[d_j] ≤ 0` and the upper-tail alternative is `E[d_j] > 0`.
The iid Gaussian row reference uses `T_j = sqrt(n) mean(d_j)/s_j` with
the sample standard deviation. This is exact at the boundary under iid
Gaussian marginals conditional on the registered fit/design. A difference of
squared prediction losses need not be Gaussian even when returns are Gaussian.
The benchmark and candidate forecasting rules are frozen before assessment.
Serial dependence or repeated adaptive access invalidates the exact iid
reference. The p-value adjustments require super-uniform null p-values.
Bonferroni and Holm address FWER, BH and BY address FDR, and the unadjusted
reference addresses marginal type-I error. BH requires independence or PRDS.
[Benjamini and Yekutieli (2001)](https://www.math.tau.ac.il/~ybenja/MyPapers/benjamini_yekutieli_ANNSTAT2001.pdf)

For block methods and column `j`, the mean standard error is
`sqrt([γ̂(0) + 2 Σ_{k=1}^q (1−k/(q+1)) γ̂(k)]/n)`, with
`γ̂(k) = Σ_{t=k+1}^n (d_t−d̄)(d_{t−k}−d̄)/n`. Recompute this denominator
inside each replicate. The stationary bootstrap shares geometric restart and
wrapping indices across every column. Moving-block sampling uses overlapping
noncircular blocks with uniform starting position and a truncated final block.
Stationary and iid reference draws have uniform position weights. The moving
plan subtracts its exact position-weighted draw expectation from each source
row, so a finite-sample edge imbalance does not shift the resampled null mean.

For descending observed `T`, compute each joint draw maximum over the active
hypotheses, count exceedances using `>=`, and assign `(1 + count)/(B+1)`.
Retain the running maximum across steps and assign it to each exact tie
group. The same draw matrix is used for every step. The finite draw resolution
pertains to the resampling test. Asymptotic FWER needs joint consistency,
valid studentization, stable dependence and a sufficiently separated
assessment design. Asymptotic conditions generally require jointly stationary
short-memory observations with adequate moments, positive long-run variances
and blocks and bandwidths that grow appropriately with sample size. Fixed
study settings need empirical size and power evaluation at the chosen sample
length and under mixed true/false nulls. For unstable processes the interface
reports unsupported inference when the registered design declares that scope.
It does not estimate stationarity or detect breaks automatically.
[Romano and Wolf (2005)](https://users.ssc.wisc.edu/~behansen/718/RomanoWolf2005.pdf)

## Economic and descriptive assessment

The SPA interface accepts matched M3 portfolio net NAV returns. The caller
binds each result to the same dataset, evaluation interval, preselected
benchmark and cost model. Fill configuration and engine version must agree.
Same-close idealized executions abstain. The report identifies the engine,
execution settings, fees, implicit costs and mean net advantages. The SPA
null says every expected net advantage is nonpositive. The method's
sample-dependent recentering and its family-level decision require a separate
implementation and calibration gate. Its input adapter produces a report and
an immutable aligned differential matrix. Any declared economic hurdle is
descriptive while SPA is unvalidated. [Hansen (2005)](https://www.tandfonline.com/doi/abs/10.1198/073500105000000063)

Signal-direction instability and discovery-to-assessment change in oriented IC
are descriptive diagnostics. The latter combines selection, sampling and
possible distribution change. It does not identify the causal contribution of
selection. DSR and PBO require justified effective-trial and path-partition
contracts. Performance concentration and parameter instability require a
separate economic or controlled refit design. These are outside this
implementation.

## Retained calibration findings

| Prior evidence | M6 change under investigation | Remaining question |
|---|---|---|
| M1.6 beta-zero naive stress inference failed size and coverage. [Audit](M1_FINAL_AUDIT.md#retained-negative-findings-and-unresolved-scope) | Explicit dependence contract, bootstrap and family-wide abstention on variance failure | Compare size under the archived stress mechanism and alternatives before making coverage claims. |
| M4 fixed-bandwidth Diebold–Mariano overrejected in the registered AR(1) null. The iid null was inconclusive. [Audit](M4_PROVISIONAL_AUDIT.md) | Null-centered joint block bootstrap and explicit standard-error policy | Estimate size and power under registered dependence, include the original AR design and retain all bandwidth failures. |
| M5 selected pure-null candidates passed a descriptive IC floor. Shared paths prevent a direct FDR estimate. [Audit](M5_PROVISIONAL_AUDIT.md) | Freeze selections and directions, isolate assessment, compare marginal and family procedures | Test the entire selection and assessment path on repeated null and mixed families. |
| Phantom Alpha evaluated a restricted synthetic configuration. [Audit](M3_PROVISIONAL_AUDIT.md) | Compare matched after-cost outcomes with the SPA input contract | Test scope across registered economic and cost settings. The original outcomes and aborted attempts remain archived. |

Reference comparisons and mutations establish properties of the implementation.
The independent False Alpha Challenge and empirical M6 calibration are the
separate evidence needed for a research decision.

## Studentisation investigation

Claude's exploratory reference results at `edd3681` report pooled Holm FWER
0.0443 and reference Romano–Wolf FWER 0.0594 on the main null family mix. The
long-block result was 0.0813 on the three targeted null families. With the
same simulated markets and per-draw iid studentisation, the corresponding
Romano–Wolf figures were 0.0526 and 0.0620. The long-block confidence interval
still excluded 0.05 at its lower endpoint. The study used the lab's own
scores and bootstrap procedures. Read the run IDs and intervals in §§3 and 5
of `git show edd3681:docs/calibration/M6_CALIBRATION_REPORT.md`.

Under a stationary short-memory score process, the variance relevant to the
mean is the long-run variance `Ω = γ(0) + 2 Σ_{k≥1} γ(k)`. An iid denominator
targets `γ(0)`. For stationary AR(1) with autocorrelation parameter `φ`,
`Ω/γ(0) = (1+φ)/(1−φ)`. For example, `φ = 1/2` gives a variance ratio of 3.
The iid standard error can miss serial dependence even if each score has a
Gaussian marginal. For martingale-difference scores, serial covariances vanish
when the relevant moments exist. That equality alone leaves conditional
heteroskedasticity, heavy tails and finite-sample selection to be assessed.
[Newey and West](https://www.nber.org/papers/t0055)

Per-draw Bartlett HAC remains the production candidate. Blocks preserve part
of the original covariance within a draw. A lag `k` crosses a stationary
bootstrap restart with probability `1−(1−1/L)^k`. Moving blocks cross a
boundary in roughly a fraction `k/L` of pairs, apart from finite-sample edge
effects. Applying a HAC kernel to the resulting draw estimates a tapered
dependence structure. A small HAC bandwidth relative to a growing block
length helps control this truncation, subject to stable short-memory moments,
enough effective blocks, and variance consistency for the original sample
and draws. The implemented finite bounds enforce a declared dependence span.
They do not establish these asymptotic conditions or resolve the lab's
persistent and Stambaugh cases. Recalibrate before changing the production
denominator or block and lag settings. [Politis and Romano](https://users.ssc.wisc.edu/~bhansen/718/Politis%20Romano.pdf)

`PER_DRAW_IID_EXPERIMENTAL` estimates the ordinary sample standard deviation
of each draw and divides by `sqrt(n)`. `FIXED_HAC_EXPERIMENTAL` uses the original
sample's Bartlett HAC standard error for the observed statistic and every draw.
The latter requires consistency of the common scale and the unstudentised
bootstrap distribution. These two public numerical diagnostics are separately
named and scoped. They remain outside production market assessment. The
original observed-data and per-draw HAC calculations remain the default.
