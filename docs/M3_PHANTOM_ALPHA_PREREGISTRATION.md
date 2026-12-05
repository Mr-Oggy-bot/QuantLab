# Phantom Alpha pilot — preregistration (m3_phantom_alpha_pilot_v1)

Status: **fixed before execution**. Machine-readable twin: `configs/m3_phantom_alpha.json`
(its canonical SHA-256 is written to `experiments/ledger.jsonl` by the runner before any
backtest). Any change after results are seen creates a new exploratory experiment; this
one stands. Classification: exploratory pilot on `synthetic_ground_truth` only.

## Question

How much apparent performance, significance and ranking change can common
implementation defects manufacture, separately from genuine planted predictability?

## Design

* **DGPs** (T = 1260, N = 10, K = 3, σ = 0.01, c = 0.3, φ = 0.9, Gaussian, μ = 0):
  `null_market` and `planted_signal` with ρ = 0.05 on signal 0. With the same seed, the
  planted market's signals and innovations are identical to the null market's (M0 nesting
  property). So DGP comparisons are paired with common random numbers.
* **Strategies** (long-only, fully invested or cash, daily rebalancing): equal weight;
  signal tilt `w ∝ max(s_{t,·,0}, 0)`; return momentum `w ∝ max(r_t, 0)`.
* **Costs:** proportional 5 bp + half-spread 5 bp per unit notional; synthetic assumption.
* **Variants:** correct (delay 1); one-period look-ahead (strategy sees `r_{t+2}`, the
  first return its fill earns); cost omission (costs reported but refunded); instantaneous
  (delay 0); retrospective weights (period return uses end-of-period weights). Definitions:
  `src/quantlab/backtest/defects.py`.
* **Replications:** R = 200 independent seeds `3000000 + rep`. Seeds are the inference
  unit, so cross-seed means are i.i.d. by construction. No within-path independence is
  assumed for any campaign decision.

## Primary hypotheses (one-sided, Bonferroni α = 0.05/16 = 0.003125)

| ID | Claim (variant − correct, paired by seed) | Rationale |
|---|---|---|
| H1a/b | Look-ahead raises return-momentum Sharpe (null, planted) | weights become ∝ max(r_{t+2},0) earning r_{t+2} |
| H2a–f | Cost omission raises annualised mean for all 3 strategies × 2 DGPs | NAV ignores a strictly positive cost stream |
| H3 | Instantaneous execution raises signal-tilt Sharpe (planted) | predictive correlation ρ at delay 0 vs ρφ at delay 1 |
| H4a–f | Retrospective weights raise annualised mean, all 3 × 2 | exact identity: bias = (Σ w r² − r_p²)/(1 + r_p) ≥ 0 per period |
| H5 | Planted − null signal-tilt Sharpe > 0 (correct engine) | genuine planted predictability, the benchmark for "real" alpha |

Decision: *supported* if p < α in the predicted direction; *contradicted* if p < α in the
opposite direction; else *inconclusive*. Paired t on R differences (df = R − 1).

## Secondary (reported, no decision)

All other paired differences (two-sided); look-ahead on equal weight / signal tilt (expected
≈ no effect); instantaneous on the null DGP; gross-return two-sided size of naive and
Newey–West tests on the null DGP against the Binomial(200, 0.05) 0.05%/99.95% band;
spurious positive-discovery rates (one-sided p < 0.05 on net returns) by variant on
the null DGP; strategy-ranking stability (first-place shares, Kendall τ vs correct); H4
magnitude vs the approximation `252·σ²(1−1/N)(1−c') ≈ 0.0159`/year for equal weight.

## Known limitations fixed in advance

Single parameter point; no heavy tails, regimes or breaks; costs are assumptions;
long-only strategies only; Sharpe differences are paired but not adjusted for the
non-normality of Sharpe estimators (the seed-level t-test relies on R = 200 for the CLT).
A supported hypothesis shows the *defect's* effect in this synthetic design only; it says
nothing about any real strategy.

## Amendment v2 (budget only) — 2026-12-06, before any outcome was analysed

`configs/m3_phantom_alpha_v2.json` (`m3_phantom_alpha_pilot_v2`) is v1 with only the
wall-clock budget raised from 3600 s to 7200 s. Hypotheses, seeds, decision rule,
replications and analysis code are unchanged. v1 could not complete within its budget:
one attempt was refused (dirty tree), one aborted (tracemalloc ~25× overhead), and one
was aborted at 21 seeds (~21 s/seed under concurrent machine load, projected ~4200 s).
All three directories and ledger events are retained. No v1 summary was computed or
viewed. The only outcomes seen before v2 are from the R = 2 smoke run, which decides nothing.
