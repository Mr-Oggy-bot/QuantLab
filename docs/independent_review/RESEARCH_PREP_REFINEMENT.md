# Refinement of the M6 protocol and False Alpha Challenge designs (design only; M6 not implemented)

This refines `M6_STATISTICAL_PROTOCOL.md` and `FALSE_ALPHA_CHALLENGE_DESIGN.md` (audit
checkpoint `c8fa3bc`). Those documents are kept as written. Corrections are stated here and
flagged in place. Numbers come from `results/audit/design_calcs_power_and_oc.txt`
(`python audit_lab/design_calcs.py …`, exact binomial sums and the normal approximation) and
`results/audit/bench_unoffered_013b0e7_seeds6.txt`. Nothing here was simulated except that
benchmark.

## 1. Stationary-bootstrap validity under each proposed null family

The statistic is a studentised mean of a score–label product, d_t = s_t · r_{t+h}, or a
vector of k such means for the frozen candidates. It is resampled with joint time-index
blocks: the same blocks apply to every candidate and every instrument. The stationary
bootstrap of Politis & Romano (1994) is consistent for the mean of a strictly stationary,
suitably mixing series with finite moments slightly above 2, when the expected block length
grows with n but more slowly than n.

| Null | Dependence in d_t | Validity | What to do |
|---|---|---|---|
| N1 i.i.d. Gaussian | none | valid; any block length works, l = 1 is the i.i.d. bootstrap | positive control for the size calibration |
| N2 persistent predictor (φ = 0.98) + GARCH returns | r is a martingale difference given s, so d_t is serially uncorrelated but conditionally heteroskedastic; s² is highly persistent | the mean is asymptotically valid, but **finite-sample** size can be poor. Persistent s makes d_t's variance cluster for long stretches. If predictor innovations correlate with return innovations, the regression-slope estimator is biased in finite samples (Stambaugh 1999). Correlation-based ICs need the same check | include a correlated-innovation variant (corr(u_s, u_r) = −0.9, the classic case). Report size by φ. Choose block length by Politis–White (with the Patton–Politis–White correction) on d_t, not on r_t |
| N3 factor cross-section | strong contemporaneous correlation across instruments | valid only if whole cross-sections are resampled jointly. Resampling instruments independently understates variance | the joint time-index bootstrap is mandatory. Effective cross-sectional n is below N; report it |
| N4 regime switch / break | non-stationary | **invalid by construction.** Blocks mix regimes, and the bootstrap null is not the data's null | keep N4 as a stress test. Its size is an *outcome* (expected anti-conservative or conservative depending on the break). It is never a pass criterion for E alone; report it separately |

Consequence for the False Alpha preregistration: the error-control criterion applies to N1–N3.
N4 is reported with its own interval and no pass/fail.

## 2. Adaptive discovery followed by frozen validation

Sample splitting (Cox 1975) gives a valid test of a hypothesis chosen on one part of the data
when it is evaluated on another part that is independent of the selection. In time series,
four conditions are required. Each maps to an engineering requirement.

1. **Complete freeze.** The hypothesis frozen at the end of discovery includes:
   - the expression;
   - the **sign** (AUD-M5-05);
   - the horizon, bound to the execution delay (AUD-X-01);
   - the instrument aggregation rule (AUD-M5-01);
   - any normalisation parameters fitted on discovery;
   - the eligible-row rule (AUD-M5-03).

   Anything left free and re-optimised on validation re-creates selection bias.
2. **Independence across the split.** Discovery and validation are adjacent segments of one
   series, so dependence carries across the boundary.
   - Embargo at least the label horizon plus the longest lookback in the frozen set.
   - Persistent predictors (φ = 0.98) make the boundary dependence long. Size under N2 must
     therefore be checked as a function of the embargo.
3. **One look.** Validation is evaluated once per frozen family. A second look after edits
   (re-search, re-freeze, re-validate) is a new family. The first result stays in the ledger.
4. **The family is the frozen set, not the search.** Validation controls error over the k
   frozen candidates.
   - It says nothing about candidates discarded in discovery. That is correct: they make no
     claim.
   - The discovery-stage multiplicity matters only through *which* k were frozen. It cannot
     inflate validation-stage error if conditions 1–3 hold.
   - This is why the Deflated Sharpe ratio and PBO remain *report-only* in M6.

The M5 pilot is a positive example for condition 3. It freezes candidates and assesses a
fresh suffix once. It fails conditions 1 and 4 (two-sided screen, column-0 rows,
candidate-specific rows) and has no embargo; its suffix starts at prefix − 1.

## 3. Romano–Wolf stepdown: assumptions and failure modes for this use

Romano & Wolf (2005) control the FWER asymptotically in the strong sense. This holds when
the bootstrap distribution of the maximum of the centred, studentised statistics over any
subset consistently approximates the null distribution of that maximum. Requirements and the
corresponding QuantLab choices:

* **Centring.** Resample (θ̂* − θ̂)/se*, not θ̂*/se*. Without centring the bootstrap
  reproduces the alternative, and power collapses.
* **Studentisation.** Each candidate is studentised by its own bootstrap or HAC standard
  error. Without it, high-variance candidates dominate the max and the procedure is
  conservative for the others.
* **Fixed k, much smaller than n.** Asymptotics take k fixed. Proposal: k ≤ 20 with
  validation n ≥ 500 periods. Larger k, or k growing with search size, needs different theory
  and is out of scope.
* **Joint resampling.** All k statistics use the same resampled time indices. This is what
  makes Romano–Wolf less conservative than Holm under positive dependence: it learns the
  dependence.
* **Moments and stationarity.** As in §1. N4 violates this.
* **Monte Carlo error of the bootstrap itself.** B resamples add error to each adjusted
  p-value. Use B ≥ 999 for confirmatory decisions and B = 499 in exploratory runs.
  - Adjusted p-values can be computed in one pass (Romano & Wolf 2016).
  - Record B and the bootstrap seed in the ledger.
* **One-sided direction.** Statistics are signed by the frozen direction, so the test is
  H0: θ_j ≤ 0. A two-sided version would re-open AUD-M5-05.

Failure modes to calibrate in M6, all on synthetic data:
- size under N2 by embargo;
- size under N3 with N = 10 and 50;
- power loss as k grows from 5 to 20;
- sensitivity to the block-length rule;
- conservative behaviour when many candidates are near-duplicates. Deduplicate equivalence
  classes before freezing (bench result: one mechanism yields 1.3–4.0 distinct top-5
  clusters).

## 4. Fair comparison of hypothesis families across arms

1. **Same discovery output.** Arms B–E differ only after discovery, with common random
   numbers.
2. **Same k.** Every arm validates the same frozen top-k. A *procedure-level* outcome per
   replication ("≥ 1 false confirmation") is the unit. Arm A (full-sample naive) has no
   frozen family; its unit is "any reported candidate with |t| ≥ 1.96 that is false". This is
   reported, but not compared on FWER with B–E, because the families differ.
3. **Same validation length and the same instruments.**
4. **Same truth registry** for labelling false versus true. Equivalence classes are fixed
   before scoring.
5. **Report the effective k** (the clusters of §3) alongside the nominal k.
6. **Matched power.** Compare power only between arms whose FWER intervals overlap the
   target. Otherwise a liberal arm trivially "wins". Report a size-adjusted power for any arm
   with FWER above target.

## 5. Power against weak alternatives (normal approximation, Bonferroni lower bound for RW)

Power of a one-sided IC test (family-wise α = 0.05 over k), from `design_calcs`:

| ρ | validation periods | instruments | k = 1 | k = 20 |
|---|---|---|---|---|
| 0.02 | 504 | 1 | 0.116 | 0.009 |
| 0.02 | 504 | 10 | 0.411 | 0.083 |
| 0.05 | 504 | 1 | 0.301 | 0.046 |
| 0.05 | 504 | 10 | 0.972 | 0.771 |
| 0.05 | 1260 | 1 | 0.552 | 0.151 |
| 0.10 | 504 | 1 | 0.726 | 0.287 |

Implications:
* **Panel aggregation is the largest power lever.** At ρ = 0.05 over 2 years with k = 20,
  power rises from 0.046 (one instrument, the effect of AUD-M5-01) to 0.771 (10 instruments).
  This assumes cross-sectionally independent noise; with correlation 0.3 the effective
  number of instruments is smaller. Fixing AUD-M5-01 is therefore a power issue, not only a
  correctness issue.
* At ρ = 0.02 nothing practical has useful power. The challenge should **pre-declare ρ = 0.02
  as a negative-control power cell**, where low power is expected and reported rather than
  failed.
* The useful-power criterion of the challenge ("≥ 0.5 × arm B power") should be evaluated at
  ρ = 0.05 with 10 instruments, where arm B's power is high enough for the ratio to be
  estimable.

## 6. Monte Carlo uncertainty around error-control estimates: a correction

**Correction to `FALSE_ALPHA_CHALLENGE_DESIGN.md` §5.** That section claimed R ≈ 500 per null
family suffices to show FWER ≤ 0.08 when the truth is 0.05. The exact operating
characteristic of the rule "pass if the Wilson 95 % upper bound ≤ 0.08" says otherwise:

| R | P(pass), true p = 0.05 | P(pass), p = 0.06 | P(pass), p = 0.08 |
|---|---|---|---|
| 200 | 0.327 | 0.147 | 0.018 |
| 500 | 0.768 | 0.399 | 0.025 |
| 1000 | 0.972 | 0.685 | 0.024 |
| 2000 | 1.000 | 0.938 | 0.024 |

* A perfectly calibrated procedure must pass **every** null family. Across three families
  (N1–N3, see §1), the probability is 0.768³ ≈ 0.45 at R = 500, versus 0.972³ ≈ 0.92 at
  R = 1000. The original design would usually have failed a correct protocol.
* **Revised recommendation:** R = 1000 per error-control null family at the confirmatory
  stage. Exploratory stays at R = 200. Its half-width (±0.031 at p = 0.05) is adequate for
  spotting gross failures, not for decisions.
* The rule cannot separate 0.05 from 0.06 at feasible R (pass 0.97 vs 0.69 at R = 1000).
  The preregistration should say that "error control" means "not demonstrably above 0.08",
  not "equal to 0.05".
* Paired arm comparisons (power differences) use common random numbers. Their Monte Carlo
  error is the SD of paired differences over √R, which is smaller than unpaired. Estimate it
  from Stage 1 before fixing the Stage 2 R. That is legitimate because Stage 2 uses fresh
  seeds.
* Cost: confirmatory compute roughly doubles relative to the earlier proposal. Per-replication
  cost is **NOT MEASURED**; Stage 0 must measure it before the confirmatory budget is fixed.

## 7. Evidence from the unoffered-target benchmark (exploratory, 6 seeds × 4 algorithms per environment)

From `bench_unoffered_013b0e7_seeds6.txt`, subject `013b0e7`; one instrument:
* **H1 (20-period mean reversion, not in the operator menu):** the target is recovered at
  |corr| ≥ 0.9 in 0/24 searches at ρ = 0.05 and 0/24 at ρ = 0.15. At ρ = 0.15 the rank-1
  candidate is the bare offered terminal in 20/24 searches.
* **H5 (lag-5 of a φ = 0.98 series):** "recovered" in 24/24 under the |corr| criterion.
  Persistence makes neighbouring lags near-identical, so the recovery criterion is not
  informative there. The top-5 lists contain 5 related candidates forming 1.0–1.33 clusters:
  mostly one mechanism reported several times.
* **H2 (3 proxies of an unoffered latent):** the top 5 hold about 4.7–5.0 related candidates
  forming 1.33–4.0 clusters per algorithm.

These are descriptive. They support two design choices:
- (i) the challenge's "true mechanism recovery" must be defined over equivalence classes,
  with a pre-declared similarity threshold;
- (ii) duplicate discovery rate is a necessary metric.

## References added (bibliographic records checked 2026-12-06; full texts not read)

* Cox, D. R. (1975). A note on data-splitting for the evaluation of significance levels.
  *Biometrika* 62(2), 441–444.
* Romano, J. P., & Wolf, M. (2016). Efficient computation of adjusted p-values for
  resampling-based stepdown multiple testing. *Statistics & Probability Letters* 113, 38–40.
* Stambaugh, R. F. (1999). Predictive regressions. *Journal of Financial Economics* 54(3),
  375–421. doi:10.1016/S0304-405X(99)00041-0.
* Wilson, E. B. (1927). Probable inference, the law of succession, and statistical
  inference. *JASA* 22(158), 209–212. doi:10.1080/01621459.1927.10502953.
* Previously verified (see M6 protocol): Politis & Romano (1994); Politis & White (2004);
  Patton, Politis & White (2009); Romano & Wolf (2005).
