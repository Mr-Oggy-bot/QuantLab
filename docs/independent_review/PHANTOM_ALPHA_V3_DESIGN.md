# Phantom Alpha: review of v2 and a proposed v3 design (design only; nothing executed)

v2 is not modified. Its preregistration, thresholds and decisions stand. Numbers come from:
- run `20261205T213529655911Z_m3_phantom_alpha_pilot_v2` (`manifest.json`);
- the independent recomputation `results/m3/phantom_alpha_v2_independent_verification.txt`.

## Part A: Scientific review of v2

### A1. Classifying the 16 "supported" decisions

| Class | Hypotheses | Why |
|---|---|---|
| Mechanically constructed positive controls | H1a/b, H2a–f, H4a–f (14) | The sign is fixed per seed by construction: look-ahead momentum holds max(r,0) on the return it earns; omitted costs are > 0; the retrospective bias (Σw r² − r_p²)/(1+r_p) ≥ 0. Support shows **detection** works, not that anything was discovered. |
| Empirically informative | H3, H5 | Their magnitude, and in principle their sign, depend on the DGP and costs. |
| Statistically significant | all 16 | t from 11.75 (H3) to ≈ 2,390 (H2d). |
| Economically meaningful | H1, H2 (large), H4 (≈ 1–1.6 %/yr), H3 (+0.12 Sharpe) | H5 is statistically large (+1.12 Sharpe vs null) but economically small in *level*: the planted net Sharpe is +0.050. |
| Unexpected / inconclusive (secondary, no decision) | return momentum under delay 0: ΔSharpe +0.079 / +0.074 with no mean difference | A volatility effect on a negative Sharpe (−3.06). Not Bonferroni-significant across 48 secondary tests. |

The headline "16/16 supported" should always be reported as "14 positive controls + 2
informative".

### A2. Planted net Sharpe ≈ 0.05

* Mean net Sharpe is +0.050 for planted signal tilt and −1.066 for the null. Annual cost for
  both is 0.1188.
* Arithmetic check: turnover 0.4715 per day × 252 × (5 bp + 5 bp) = 0.1188 per year, which
  equals the recorded `ann_cost`. Costs are therefore fully explained by turnover.
* Gross edge ≈ net + cost ≈ 0.0055 + 0.1188 ≈ 0.124 per year, matching the cost-omission
  `ann_mean` of +0.1243. The planted signal earns about 12 %/yr gross, of which costs consume
  about 96 %.
* **Single-path power is negligible.** Under i.i.d. returns, the asymptotic standard error of
  an annualised Sharpe estimated from Y years is about √((1 + SR²/2)/Y). This follows from
  the sampling theory in Lo (2002); see References. For Y = 5 it is ≈ 0.45. A true net
  Sharpe of 0.05 is then ≈ 0.11 SE from zero, which is consistent with the observed NW
  positive-discovery rates:
  - 17/200 for planted signal tilt;
  - 0/200 for null signal tilt (negative mean);
  - 8/200 for null equal weight.
  In a single 5-year backtest, this genuine edge is not distinguishable from noise.
  Seed-level aggregation (R = 200) is what made H5 decisive.

### A3. Cost omission, 0.05 → 1.09

The jump is exactly the missing 0.1188 per year of cost, divided by the strategy's
volatility (about 11.4 % per year, implied by mean / Sharpe). The finding generalises:
for any strategy, omitting costs inflates the Sharpe by turnover × 252 × cost rate ÷ σ.
High-turnover signals are the most exposed.

### A4. Execution delay

* H3 gives +0.124 Sharpe from delay 0 versus delay 1 on the planted DGP. The population
  analogue is that IC falls from ρ to ρφ, a 10 % IC reduction at φ = 0.9.
* The observed Sharpe gain is larger than 10 % of gross Sharpe because costs are a fixed
  drag: a small IC change moves net Sharpe by a large fraction.
* Null DGP: no effect (Δ = +0.002, p = 0.85).

### A5. Retrospective weights

The equal-weight bias is +0.01585 per year, against the preregistered approximation
0.0159 per year. That approximation, 252σ²(1−1/N)(1−c), is confirmed to three significant
figures in this design. The bias is smaller for momentum (+0.0108), because its weights are
concentrated.

### A6. Strategy-ranking instability

* On the **null** DGP, the correct engine ranks equal weight first in 100 % of seeds,
  because the other strategies only pay costs.
* Under look-ahead, momentum ranks first in 100 %. Kendall τ versus the correct ranking is
  −0.33 on the null DGP and −0.48 on the planted DGP.
* Under cost omission on the null, first place is split 0.23 / 0.345 / 0.425. Without costs
  the three strategies are statistically indistinguishable on the null, as they should be.
  The correct engine's ranking is therefore driven entirely by costs.
* On the planted DGP, the correct engine ranks signal tilt first in 70.5 % of seeds. With
  costs omitted it does so in 100 %.

### A7. Dependence and multiple testing

* All 16 primaries share seeds, and many pairs are near-duplicates. With common random
  numbers, H2a and H2d (and each H4 null/planted pair) differ only by the planted mean
  component. Their mean differences agree to 3 significant figures.
* The effective number of independent primary questions is about 5, one per defect family
  plus H5.
* Bonferroni at 16 is valid under any dependence and is conservative here. With t ≥ 11.75,
  the conservatism is immaterial.
* Secondary tests were reported without decisions. Any future secondary claim needs its own
  correction: Holm over the 48 two-sided tests is the minimal choice.

### A8. Single configuration and missing power analysis

* v2 has a single parameter point: Gaussian, N = 10, φ = 0.9, ρ = 0.05, 10 bp,
  T = 1,260, long-only.
* H3 had no prior power calculation. In hindsight it was over-powered:
  - with the observed paired standard deviation of 0.149, detecting δ = 0.05 Sharpe at
    one-sided α = 0.003125 (z ≈ 2.734) with 90 % power (z ≈ 1.282) needs
    R ≈ ((2.734 + 1.282) × 0.149 / 0.05)² ≈ 143;
  - detecting the observed 0.124 needs R ≈ 24.
* v3 should power each informative hypothesis to a declared minimum effect, using v2's
  standard deviations as pilot estimates. That use is legitimate for planning a *new*
  experiment.

## Part B: Phantom Alpha v3 (proposed)

**Question.** How do the inflation from defects, and the detectability of genuine
predictability, vary with:
- market regime;
- predictor persistence;
- transaction costs;
- sample length;
- dependence structure?

The design does not seek to show that any defect "matters"; v2 established that.

### B1. Factors

| Factor | Levels | Source in M1 |
|---|---|---|
| Innovation / regime | Gaussian; Student-t ν = 4; GARCH(1,1); 2-state regime switching; one structural break | M1.0, M1.2, M1.4, M1.5 generators |
| Predictor persistence φ | 0.3, 0.9, 0.98 | planted-signal config |
| Planted IC ρ | 0 (null), 0.02, 0.05 | planted-signal config |
| Costs (per unit notional, total) | 0, 5, 10, 25 bp | `ExecutionConditions` |
| Sample length T | 252, 1,260, 5,040 | config |
| Cross-sectional dependence | equicorrelation 0.1, 0.5; plus a 1-factor M1.1 market | M1.1 |
| N | 10, 50 | config (memory check required at N = 50, T = 5,040) |

The full factorial (5×3×3×4×3×3×2 = 3,240 cells) is infeasible. The proposed design:
1. **Core grid** (primary): regime × φ × ρ × costs at T = 1,260, N = 10, c = 0.3.
   That is 5×3×3×4 = 180 cells.
2. **Sample-length arm:** T ∈ {252, 5,040} at Gaussian, φ = 0.9, all ρ and costs
   (2×3×4 = 24 cells).
3. **Dependence arm:** c ∈ {0.1, 0.5} plus the factor model, at Gaussian, φ = 0.9, ρ = 0.05,
   10 bp, N ∈ {10, 50} (6 cells).

### B2. Defects

These are kept from v2:
- look-ahead;
- cost omission;
- instantaneous execution;
- retrospective weights.

New defects, each implemented only in `defects.py` and AST-allowlisted:
- **stale feature treated as current.** The strategy sees `s_{t-1}` labelled as `s_t`. This
  is the effect of AUD-M2-01. It is expected to *lower* edge, a negative control for
  "defects always inflate".
- **sign-free confirmation.** Discovery picks sign(IC) in-sample and assessment uses |IC|
  (AUD-M5-05).
- **first-instrument scoring.** AUD-M5-01, applied to a strategy-selection step.
- **survivorship.** Assets whose cumulative return falls below −60 % are removed from the
  panel ex post.
- **availability lag ignored.** The signal published with a one-period lag is used at its
  observation time.

### B3. Primary hypotheses (few, powered)

1. **P1.** Δ net Sharpe (delay 0 − delay 1, planted signal tilt) increases with cost
   level. Test: a seed-level linear trend across the 4 cost levels.
2. **P2.** The planted − null net Sharpe difference falls with cost and rises with φ.
   Test: sign of the coefficients in a seed-level regression over the core grid.
3. **P3.** The cost-omission Sharpe inflation equals turnover × 252 × cost / σ within ±5 %
   (an equivalence test; TOST bounds fixed in advance).
4. **P4.** Survivorship raises equal-weight annual mean on the null DGP (positive control,
   magnitude reported).
5. **P5.** Stale-feature use lowers planted signal-tilt gross Sharpe (negative control).

All other contrasts are secondary, with Holm correction within each table. The
family-wise α for the primaries is 0.05 with Holm across P1–P5.

### B4. Replications and budget

* Per cell, R = 150. This is chosen from v2 standard deviations to give ≥ 90 % power for
  Δ = 0.05 Sharpe at α = 0.01 (z ≈ 2.326):
  R ≈ ((2.326 + 1.282) × 0.149 / 0.05)² ≈ 116, rounded up for heavier-tailed regimes.
* The v2 cost was ≈ 15 s per seed for 3 strategies × 5 variants × 2 DGPs.
* v3 core grid: 180 cells × 150 seeds ≈ 27,000 seed-units. Single-process time is about
  4.7 days at v2 speed.
* **Not feasible as one run on this machine.** It must be either:
  - staged, with each stage preregistered with its own budget and ledger;
  - or reduced, for example to R = 60 for the exploratory stage, with the confirmatory
    stage restricted to the cells the exploratory stage designates.
* Parallelism of at most 4 processes with 1 BLAS thread each, and a measured memory guard.
* A memory and throughput pilot (R = 2 per cell) must run first and be recorded as smoke.

### B5. Exploratory versus confirmatory

* **Stage 1, exploratory:** the full grid at R = 60. It reports effect surfaces and decides
  nothing.
* **Stage 2, confirmatory:** P1–P5 on fresh seeds (a disjoint seed root) at R = 150,
  restricted to the cells named in a preregistration written after Stage 1 and before
  Stage 2.

### B6. Known limitations fixed in advance

- Synthetic only.
- Long-only.
- Costs are assumptions.
- No market impact calibrated to data.
- Sharpe differences are not adjusted for estimator non-normality beyond the seed-level CLT.
- Effect surfaces are conditional on M1 generator families.

## References (bibliographic details checked against publisher or index records, 2026-12-06)

* Lo, A. W. (2002). The Statistics of Sharpe Ratios. *Financial Analysts Journal* 58(4),
  36–52. doi:10.2469/faj.v58.n4.2453. Only the abstract-level content was checked; the full
  text was not read. The √((1 + SR²/2)/Y) approximation is the standard i.i.d. result. Lo
  shows serial correlation changes it.
