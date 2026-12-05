# Flagship Experimental Campaigns

These are **designs, not results.** Each must be frozen as a pre-registration file
(RESEARCH_PROTOCOL.md §5) before execution. Numeric levels below are proposals for human
review. "System" means the QuantLab pipeline under test. Each campaign reports its
uncertainty: binomial or Wilson intervals over replications, or bootstrap intervals over
replications for continuous metrics.

---

## C1 — False Alpha Discovery

**Question (RQ1).** In markets with no genuine predictive edge, how often does automated
search produce an apparently profitable strategy? Does the falsification framework bring
that rate down to its nominal level?

**System-level hypotheses.**
* H1a: naive selection (best in-sample t-stat or Sharpe among M candidates, threshold
  t > 2) has empirical FDR far above 5%, growing with M.
* H1b: the falsification pipeline has empirical family-wise error / FDR ≤ nominal α (+ Monte
  Carlo error) on every null DGP family tested.
* H1c: the pipeline keeps non-trivial power on planted signals with |ρ| ≥ ρ_min (ρ_min to be
  fixed from pilot runs on *synthetic data only*).

**DGP families.** `null_market` (Gaussian; t₅; c ∈ {0, 0.3, 0.7}; φ ∈ {0, 0.9}); M1 null
variants (GARCH, block-bootstrap of real returns with signals independently re-drawn,
regime-switching variance). Planted variants with ρ ∈ {0.01, 0.02, 0.03, 0.05}.

**Factors.** Search size M ∈ {10, 100, 1 000, 10 000} DSL expressions. Sample length
T ∈ {1260, 2520, 5040}. Selection method ∈ {naive, Bonferroni, BH, Romano–Wolf, SPA,
DSR-filter, full pipeline}.

**Metrics.** Empirical type-I error, FDR = E[V/max(R,1)], power, number of false discoveries
per run, CPU-seconds per run. Truth is defined by the information-set-relative truth
function (MATHEMATICAL_SPECIFICATION.md §7.2). This matters because planted markets with
φ > 0 make past-return rules weakly true.

**Replications.** ≥ 500 seeds per cell for size estimates (MC SE ≈ 1% at 5% level).
Factorial cells are thinned by a fractional design if compute requires it.

**Prerequisites.** M1, M5 (DSL + ledger), M6. **Threats.** The DSL may generate
near-duplicate expressions, which inflates naive M. Report both raw and ledger-estimated
effective M.

---

## C2 — Hidden Regime Dependence

**Question (RQ2).** When a signal is predictive only in some regimes, does the system detect
the conditional validity and locate the transitions? Or does it average the effect away or
over-generalise it?

**DGP.** Two- or three-state Markov chain with known transition matrix. The signal IC is
ρ_on in state A and 0 (or −ρ_on) in state B. Variants: observable regime indicator vs latent
regime; abrupt vs smooth transitions; regime persistence p_stay ∈ {0.95, 0.99, 0.998}.

**Metrics.** Accuracy of the regime-conditional IC estimates (bias, RMSE vs truth).
Change-point localisation error (periods). Rate at which a regime-specific edge is wrongly
declared unconditional. Rate at which an unconditional edge is wrongly declared
regime-specific (the false-conditionality control).

**Prerequisites.** M1 (regime-switching generator), M4 (regime module), M6 (stability tests).

---

## C3 — Strategy Fragility

**Question (RQ3).** What minimal plausible perturbation invalidates a strategy's estimated
advantage? Does the adversarial breaker find it reliably and cheaply?

**Design.** Strategies with analytically known break-even boundaries. For the linear rule
on the planted market, the gross per-period edge is `σρ` (MATHEMATICAL_SPECIFICATION.md
§3.2(7)). With turnover τ and proportional cost κ, the break-even cost is `κ* = σρ/τ`.
Delay of d periods scales the edge by φ^d, so the break-even delay is known in closed form.
Perturbation dimensions: cost, delay, slippage, missing data, correlation shock, volatility
scaling, window choice, benchmark substitution. **Constraint sets are declared before
search:** for example, costs within published ranges for the asset class, delays ≤ 2 periods.

**Metrics.** Distance between the breaker's minimal perturbation and the analytic boundary.
Evaluations needed vs grid search. Rate of "destructive but implausible" perturbations
(outside the constraint set). This rate must be 0 by construction and is tested.

**Prerequisites.** M3 (execution/costs), M7.

---

## C4 — Financial Observational Equivalence

**Question (RQ4).** When distinct DGPs produce observationally similar data but imply
different future-return distributions or decisions, does the system abstain?

**Candidate constructions** (each needs a formal statement in M8):
1. Regime-switching mean (persistent, small) vs a constant mean with matched unconditional
   moments and autocorrelation, at sample sizes below the identification threshold.
2. A predictive signal with ρ that is either a time-invariant constant or decays after an
   unobserved date ("publication decay"), observed only before the date.
3. Stochastic volatility vs GARCH, with matched first four moments and squared-return ACF up
   to lag L.

**Metrics.** Abstention rate when the DGPs are equivalent (target: high). Abstention rate
when they are distinguishable at the given T (target: low). Calibration of posterior model
probabilities. Decision regret if forced to choose.

**Prerequisites.** M1, M6, M8. **Machine-checkable witness:** for construction (1), exact
equality of the stated moment set, verified symbolically (SymPy) and numerically.

---

## C5 — Adaptive Research Efficiency

**Question (RQ5).** Under a fixed compute budget, does adaptive experiment selection reach
correct verdicts faster than random, exhaustive or fixed-priority scheduling?

**Design.** A population of hypotheses over planted/null DGPs with known truth. Experiments
have costs (CPU-seconds) and outcomes. Schedulers: random; exhaustive (fixed order);
fixed-priority (cheapest first, or highest prior first); heuristic adaptive (expected
falsification value per unit cost); Bayesian design only if the heuristic leaves measurable
headroom.

**Metrics.** Verdict accuracy vs budget curve. Posterior uncertainty reduction per
CPU-second. Experiments to first correct rejection. Total cost to classify all hypotheses
at a target accuracy. Comparisons use paired seeds.

**Prerequisites.** M6, M9.

---

## Cross-campaign rules

* Campaigns use only `synthetic_ground_truth` data, or real returns that are resampled
  *without* the signals (so no real-market claim arises).
* Results are reported whatever the direction, including "the framework did not reduce FDR".
* Compute budget: each campaign ≤ 24 CPU-hours on the reference laptop per full run.
  Pilot runs are capped at 1 CPU-hour and are labelled as pilots.
