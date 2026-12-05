# M6 statistical falsification: proposed research protocol (design only; implementation not authorised)

> Refined 2026-12-06 in RESEARCH_PREP_REFINEMENT.md. It covers:
> - stationary-bootstrap validity per null family;
> - freeze and embargo conditions;
> - Romano–Wolf requirements (centring, studentisation, k ≤ 20, B ≥ 999);
> - power tables;
> - a corrected replication count.

## 0. Problems this protocol must answer (recorded evidence)

| Failure | Evidence | What it shows |
|---|---|---|
| M1.6 naive OLS stress calibration failure | M1 final audit, retained | i.i.d. standard errors are mis-sized under the stress DGPs |
| M4 Diebold–Mariano: 8/64 null rejections under AR(1) φ = 0.5 at bandwidth 8, Wilson CI ≈ [0.065, 0.228] | docs/M4_PROVISIONAL_AUDIT.md | the HAC DM test over-rejects in this design. Mean estimated long-run variance was 2.27 against a true 3.0 |
| M5 pure null: 6/48 "false leads" | docs/M5_PROVISIONAL_AUDIT.md; re-analysed in results/audit/m5_signflip_reanalysis.txt | all 6 are out-of-sample **sign reversals** passed by an \|IC\| screen. They come from 2 distinct (seed, expression) events. The count is uninterpretable without a sign-respecting rule and an effective family size |
| Adaptive search | M5 design | candidates are generated *using* the data, so the family of tests is data-dependent |

## 1. Principle

**Calibrate procedures, not formulas.** Every inferential claim M6 certifies must come from a
complete procedure: search, selection, test and decision. That procedure must have measured
size and power on synthetic DGPs *with the same adaptive search run inside every replication*.

A textbook error-control guarantee is accepted only as a hypothesis to be checked. It is
never assumed. It holds for the family it was proven for, and after adaptive generation the
family is random.

## 2. Methods compared

Notation:
- m: number of candidate hypotheses;
- n: number of time periods;
- B: number of bootstrap replications.

| Method | Null hypothesis | Assumptions | Error control | Dependence | Fit for adaptive search | Cost | Known limitations | Calibration experiment |
|---|---|---|---|---|---|---|---|---|
| Holm (1979) | each H_i | valid marginal p-values | FWER, strong, any dependence | none required | Only for a family **fixed before** seeing the test data. Fine for confirming a frozen shortlist on fresh data. | O(m log m) | conservative under positive dependence; power falls quickly with m | size on a frozen 20–200 candidate family; power vs Romano–Wolf |
| Benjamini–Hochberg (1995) | each H_i | independent or PRDS p-values | FDR ≤ q | PRDS (Benjamini–Yekutieli 2001 proved this sufficient) | Exploratory screening only. Adaptive families break the theorem's family definition. | O(m log m) | FDR controls the expected proportion, not each realization. Two-sided statistics with mixed signs need not be PRDS | empirical FDR across null mixtures with equicorrelated statistics, including negative correlation |
| Benjamini–Yekutieli (2001) | each H_i | valid p-values | FDR ≤ q under arbitrary dependence | none | same caveat as BH | O(m log m) | conservative by factor Σ 1/i ≈ ln m | as BH |
| Stationary bootstrap (Politis & Romano 1994) | (resampling scheme, not a test) | strict stationarity, weak dependence | — | geometric random blocks; mean block length chosen by Politis & White (2004), as corrected by Patton, Politis & White (2009) | Can resample the *whole* pipeline if the search is re-run per replicate | O(B · cost of pipeline) | breaks under structural breaks and regimes (the M1.4/M1.5 DGPs); block-length sensitivity | size of the bootstrap mean test across AR(1), GARCH and regime DGPs; block-length sweep |
| Moving-block bootstrap (Künsch 1989) | (scheme) | stationarity, weak dependence; l → ∞, l/n → 0 | — | fixed blocks | as above | as above | edge effects; M1 already records MBB under-rejection | as above, vs the stationary bootstrap |
| Max-statistic (single step) | joint null: all H_i | consistent joint resampling of the statistic vector | FWER (asymptotic) | captured by joint resampling | Valid for a frozen family. With search inside the resample loop it gives procedure-level FWER | O(B·m) | less powerful than stepdown | joint size on a frozen family; compare to Holm |
| Romano–Wolf stepdown (2005) | each H_i, with H_i: θ_i ≤ θ_0 | joint bootstrap of studentized statistics | FWER (asymptotic, strong) | as max-stat | as max-stat | O(B·m·steps) | studentization needs a per-candidate HAC or bootstrap SE | **primary confirmatory candidate**: size and power on the False Alpha Challenge |
| White's Reality Check (2000) | best of m models does not beat a benchmark | stationarity; bootstrap of the performance differentials | test of the composite null | stationary bootstrap | Answers only "does the best beat the benchmark?". Applies to the searched universe only if *all* searched models are included | O(B·m) | conservative when poor models are included | size with many irrelevant poor models; compare to SPA |
| Hansen's SPA (2005) | no model beats the benchmark | as RC, with studentization | test of the composite null | as RC | as RC, and less sensitive to poor models | O(B·m) | same family-completeness requirement | same as RC |
| Nested chronological validation | (design, not a test) | temporal ordering; purging and embargo to avoid label overlap | separates selection data from evaluation data | embargo ≥ label horizon plus dependence length | **The main defence** against adaptive selection: test only frozen candidates on untouched data | cheap | a single validation split is noisy; repeated splits reuse data | variance of the decision across splits on null DGPs |
| Deflated Sharpe Ratio (Bailey & López de Prado 2014) | the selected Sharpe is no better than the expected maximum of N null trials | effective N; non-normality via skew and kurtosis | approximate size for the selected strategy | through the effective N estimate | Usable **only** with an honest effective N from the full ledger | O(1) given N | depends on the N estimate; i.i.d.-style variance | coverage of DSR across ledgers with known effective N |
| Probability of Backtest Overfitting, CSCV (Bailey, Borwein, López de Prado & Zhu 2017) | (diagnostic) | exchangeable partitions | — | partitions do not respect time | diagnostic of the selection process | combinatorial | not a test with error control; time ordering ignored | rank-logit distribution on null DGPs |
| Selective inference (e.g. Lee, Sun, Sun & Taylor 2016) | conditional on the selection event | the selection event is polyhedral or tractable; Gaussian errors | conditional size | strong conditions | Justified only for a tractable selection rule such as a lasso step. **Not** for M5's tree search, where the selection event is not tractable | varies | breaks under heavy tails and dependence | only if a tractable rule is adopted |
| Clark & West (2007) MSPE-adjusted | equal predictive accuracy for **nested** models | as in the paper | size (approximate) | HAC | for a frozen pair | O(n) | Relevant because M5 incremental IC compares nested models, where plain DM is known to be undersized and badly behaved | size on nested null pairs |
| Model Confidence Set (Hansen, Lunde & Nason 2011) | the set contains the best model | bootstrap of loss differentials | coverage of the best-model set | stationary bootstrap | frozen candidates | O(B·m²) | sets can be large | coverage on known-best DGPs |

**Rule for the M4 Diebold–Mariano failure.** DM-type tests are not used as confirmatory gates
until a calibrated variant passes size on ≥ 3 null dependence families. Candidates:
- Harvey, Leybourne & Newbold (1997) small-sample correction;
- the bootstrap DM;
- Clark–West for nested comparisons.

## 3. Treating adaptive search

Error control is meaningful only for the **whole procedure** P = (search, selection, test).

1. **Procedure-level null calibration** (mandatory). For each null DGP family, run P end to
   end, including the M5 search with the same budgets, on R independent null datasets.
   - Empirical FWER = fraction of datasets with ≥ 1 confirmed discovery.
   - Empirical FDR = mean false proportion among confirmations.
   - This is exact in the simulation sense: it needs no theorem about the adaptive family.
2. **Resampling the procedure** (where justified). Within one dataset, the stationary
   bootstrap can re-run the *entire* search per replicate. This yields a null distribution
   for the *maximum* selected statistic, as in a White/Hansen test whose family is "whatever
   the search finds".
   - Justified only when the DGP is plausibly stationary and the search is deterministic
     given the data.
   - Cost: B × search cost. Bound B by the compute budget and report the Monte Carlo error.
3. **Split-sample confirmation.**
   - The search sees only a discovery partition.
   - Candidates are frozen with their signs.
   - The confirmatory family is the frozen list, which is then non-adaptive.
   - Holm or Romano–Wolf on the validation partition is valid conditional on the freeze.

## 4. Minimal defensible M6 architecture (recommendation)

1. **Partitions:** discovery → validation (with embargo) → sealed final. The existing
   one-shot `open_once` remains the only route to sealed data.
2. **Freeze:** each candidate carries its sign, horizon bound to the execution
   configuration (AUD-X-01), information-equivalence class (AUD-M5-04) and edge class.
3. **Confirm on validation with Romano–Wolf stepdown:**
   - studentized statistics;
   - joint stationary-bootstrap resampling, with block length chosen by the
     Politis–White / Patton–Politis–White rule;
   - FWER α = 0.05;
   - one-sided in the frozen sign.
   - Holm is the conservative fallback, and must agree in direction.
4. **Report, never gate:** DSR with the ledger's effective N, BY-adjusted exploratory
   q-values and PBO.
5. **Economic gate:** M3 net evaluation under recorded execution assumptions, with SPA
   against the declared benchmark.
6. **Calibration before use:** every component, and the full procedure, gets size on ≥ 3
   null families and power on planted families (§5). A component that fails is recorded and
   replaced, never relabelled.

## 5. Calibration experiments (to preregister)

* **Null families (≥ 3):**
  - i.i.d. Gaussian;
  - AR(1) φ ∈ {0.5, 0.9} predictors with GARCH returns;
  - an equicorrelated cross-section with a common factor;
  - a regime-switching or break DGP (expected to stress the bootstrap).
* **Planted families:** ρ ∈ {0.02, 0.05}, φ ∈ {0.3, 0.9}, and unoffered mechanisms from
  M5_SCIENTIFIC_AUDIT §4.
* **Metrics:**
  - procedure-level FWER and FDR with Wilson 95 % intervals;
  - power;
  - recovery of the true mechanism's equivalence class;
  - duplicate discovery rate;
  - abstention rate.
* **Monte Carlo size.** To resolve nominal 0.05 within a Wilson half-width of ≈ 0.01 needs
  R ≈ 1.96² × 0.05 × 0.95 / 0.01² ≈ 1,825 datasets per null family. This is not affordable
  with a search inside each replicate.
  - Proposal: an exploratory stage at R = 200 (half-width ≈ 0.03).
  - Then a confirmatory size check at R ≈ 600 (half-width ≈ 0.017) on the 2 most
    adversarial families.
  - Acceptance: the upper Wilson bound must be ≤ 0.08 at nominal 0.05. This threshold must
    be fixed in the M6 preregistration, not here.

## References (bibliographic details checked 2026-12-06 against publisher or index records; full texts not read unless noted)

* Bailey, D. H., Borwein, J. M., López de Prado, M., & Zhu, Q. J. (2017). The probability of backtest overfitting. *Journal of Computational Finance* 20(4). doi:10.21314/jcf.2016.322.
* Bailey, D. H., & López de Prado, M. (2014). The Deflated Sharpe Ratio: Correcting for Selection Bias, Backtest Overfitting, and Non-Normality. *Journal of Portfolio Management* 40(5), 94–107. doi:10.3905/jpm.2014.40.5.094.
* Barber, R. F., & Candès, E. J. (2015). Controlling the false discovery rate via knockoffs. *Annals of Statistics* 43(5), 2055–2085. doi:10.1214/15-AOS1337. (A possible alternative for regression-type selection; not recommended for M6 v1.)
* Benjamini, Y., & Hochberg, Y. (1995). Controlling the False Discovery Rate: A Practical and Powerful Approach to Multiple Testing. *JRSS B* 57(1), 289–300. doi:10.1111/j.2517-6161.1995.tb02031.x.
* Benjamini, Y., & Yekutieli, D. (2001). The control of the false discovery rate in multiple testing under dependency. *Annals of Statistics* 29(4), 1165–1188. doi:10.1214/aos/1013699998.
* Clark, T. E., & West, K. D. (2007). Approximately normal tests for equal predictive accuracy in nested models. *Journal of Econometrics* 138(1), 291–311.
* Diebold, F. X., & Mariano, R. S. (1995). Comparing Predictive Accuracy. *Journal of Business & Economic Statistics* 13(3), 253–263. (Indexes disagree: NBER lists pp. 253–265.)
* Hansen, P. R. (2005). A Test for Superior Predictive Ability. *Journal of Business & Economic Statistics* 23(4), 365–380. doi:10.1198/073500105000000063.
* Hansen, P. R., Lunde, A., & Nason, J. M. (2011). The Model Confidence Set. *Econometrica* 79(2), 453–497. doi:10.3982/ECTA5771.
* Harvey, C. R., Liu, Y., & Zhu, H. (2016). … and the Cross-Section of Expected Returns. *Review of Financial Studies* 29(1), 5–68. doi:10.1093/rfs/hhv059.
* Harvey, D., Leybourne, S., & Newbold, P. (1997). Testing the equality of prediction mean squared errors. *International Journal of Forecasting* 13(2), 281–291.
* Holm, S. (1979). A Simple Sequentially Rejective Multiple Test Procedure. *Scandinavian Journal of Statistics* 6(2), 65–70.
* Künsch, H. R. (1989). The Jackknife and the Bootstrap for General Stationary Observations. *Annals of Statistics* 17(3), 1217–1241. doi:10.1214/aos/1176347265.
* Lee, J. D., Sun, D. L., Sun, Y., & Taylor, J. E. (2016). Exact post-selection inference, with application to the lasso. *Annals of Statistics* 44(3), 907–927. doi:10.1214/15-AOS1371.
* Lo, A. W. (2002). The Statistics of Sharpe Ratios. *Financial Analysts Journal* 58(4), 36–52. doi:10.2469/faj.v58.n4.2453.
* Patton, A., Politis, D. N., & White, H. (2009). Correction to "Automatic Block-Length Selection for the Dependent Bootstrap". *Econometric Reviews* 28(4), 372–375.
* Politis, D. N., & Romano, J. P. (1994). The Stationary Bootstrap. *JASA* 89(428), 1303–1313. doi:10.1080/01621459.1994.10476870.
* Politis, D. N., & White, H. (2004). Automatic Block-Length Selection for the Dependent Bootstrap. *Econometric Reviews* 23(1), 53–70. doi:10.1081/ETC-120028836.
* Romano, J. P., & Wolf, M. (2005). Stepwise Multiple Testing as Formalized Data Snooping. *Econometrica* 73(4), 1237–1282. doi:10.1111/j.1468-0262.2005.00615.x.
* White, H. (2000). A Reality Check for Data Snooping. *Econometrica* 68(5), 1097–1126. doi:10.1111/1468-0262.00152.

The property statements in §2 are limited to what the abstracts and index records state, plus
standard textbook properties. The method-to-QuantLab suitability judgements are the author's
and are unverified until M6 calibrates them.
