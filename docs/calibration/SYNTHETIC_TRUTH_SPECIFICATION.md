# Synthetic truth specification — Claude M6 calibration laboratory

Status: **lab 0.2.0**. Branch `agents/claude-m6-calibration`. This lab is independent of `src/quantlab`. It is not a production engine. Every formula below is quoted from the generator docstrings in [`calibration_lab/environments.py`](../../calibration_lab/environments.py). Monte Carlo agreement with each θ is tested in `test_environments.py::test_analytic_theta_matches_long_simulation` (|mean − θ| ≤ 5 Newey–West SE with 60 lags, at T = 40 000).

Literature references are **unverified** (AGENTS.md §1): Stambaugh (1999), Politis & Romano (1994), Romano & Wolf (2005), Holm (1979), Benjamini & Hochberg (1995), Benjamini & Yekutieli (2001) and Newey & West (1987). None has been checked against its primary source in this session. The lab's correctness claims rest on the exact oracle tests, not on these references.

## 1. Hypotheses and information set

* **Timing.** Row t of every market holds a candidate value s_{j,t,i}, known at t, and the return r_{t+1,i} realised after it. Generators produce these predictive pairs directly, so no index arithmetic is needed (spec §1; AGENTS.md §5).
* **Score.** The frozen-direction strategy return, pooled over N instruments: d_{t,j} = (1/N) Σ_i s_{j,t,i} r_{t+1,i}. Net of costs where the environment defines costs.
* **Truth.** θ_j = E[d_{t,j}] given the information set I_t = {all offered candidate values up to t}. Truth is always relative to this information set. A market can be predictable from information outside I_t (A7, A8) while every offered hypothesis is a true null.
* **H0_j: θ_j ≤ 0; H1_j: θ_j > 0.** These apply to the score in its frozen direction.
  * When `fixed_direction = 0`, the direction is chosen on the discovery window as the sign of the HAC t. This is valid only when the score is linear in the position, so that −d is the score of the reversed position.
  * When `fixed_direction = ±1`, the hypothesis is one-sided as written and is never flipped. This is required for net-of-cost scores. See §5, which records a defect found in pilot v1.
* **No look-ahead in construction.** Candidates are unit-variance by construction. Nothing is standardised with sample moments, so no hypothesis uses future information. The single deliberate exception is S3.
* **Mechanism labels.** A label names the equivalence class of the true mechanism. Recovery counts only labels in the environment's `representable` set (lab 0.2.0).
  * Any rejection with θ ≤ 0 is a false discovery, whatever its label.
  * A second true rejection of an already-recovered mechanism is a duplicate.

## 2. Assumption classes and gating

| Class | Meaning | Gates error control? |
|---|---|---|
| `supported` | Strictly stationary, weakly dependent at the block scale, more than 2 finite moments. The joint stationary bootstrap is asymptotically valid. | **Yes** |
| `supported_slow` | Asymptotically valid, but slow to converge (heavy tails or persistence). Finite-sample size is the object of study. | **Yes** |
| `out_of_assumption` | Non-stationary, or dependent beyond any feasible block length. | **No.** Stress only; never confirmatory evidence. |
| `information_violation` | The statistic uses future information. | **No.** Demonstration only. |

`Environment.gates_error_control` is true only for `kind == "null"` with a supported class. The mutant `stress_family_gates_error_control` checks this rule.

## 3. Environments (σ = 0.01 throughout; the scale is irrelevant to studentised inference)

### Nulls: every offered θ_j = 0 exactly

| Name | Class | DGP | Why θ = 0 |
|---|---|---|---|
| N1_iid_gaussian | supported | r ~ iid N(0, σ²); s ~ iid N(0, 1) | s is independent of r |
| N2_factor | supported | r = σ(b_i f + √(1−b_i²) e) with b_i ~ U(0.3, 0.8); s = √0.3 G + √0.3 H_j + √0.4 u | Candidates are independent of returns. The scores are cross-dependent through G and heavy-tailed through G·f |
| N3_garch | supported | GARCH(1,1) with α = 0.08, β = 0.9, unit unconditional variance | Independent candidates. The fourth moment is finite: (α+β)² + 2α² = 0.9732 < 1 |
| N4_heavy_tails | supported_slow | Student-t(3) returns, t(4) signals, both unit variance | Independent. Var(d) is finite but E[d⁴] = ∞ |
| N5_persistent | supported_slow | AR(1) candidates with φ = 0.98; iid returns | d is a martingale difference whose variance drifts slowly |
| N6_stambaugh | supported_slow | φ = 0.98; u_j = √0.8 U + √0.2 v_j; r = σ(−0.9 U_{t+1} + …), so corr(u_j, e) = −0.805 | s_t uses innovations up to t, and r_{t+1} uses only time-(t+1) innovations |
| N7_redundant | supported | 3 null latents with near-duplicate expressions (loadings 0.95 and 0.8, sign(q), q³/√15) | Independent of returns. Strong cluster dependence across hypotheses |
| N8_overlapping_horizon (lab 0.4.0) | supported | AR(1) candidates, φ = 0.9, unit variance; target R_{t,5} = (r_{t+1} + … + r_{t+5})/√5 with r iid N(0, σ²) | Candidates are independent of returns, so θ = 0 exactly. **The scores are not martingale differences.** corr(d_t, d_{t+j}) = 0.9^j (5 − j)/5 for j < 5 and 0 for j ≥ 5, so the long-run variance is 4.258 × Var(d) and an iid studentiser understates the SE by a factor of about 2.06. Tested in `test_overlapping_horizon_null_scores_are_autocorrelated_as_derived` |

### Stress: reported, never gating

| Name | Class | DGP | Truth caveat |
|---|---|---|---|
| S1_break | out_of_assumption | IC is +0.1, then −0.1 from mid-sample | The full-sample θ = 0, but the local estimands are ±σ·0.1. The null is ill-defined as a stationary hypothesis |
| S2_regime | out_of_assumption | Two-state Markov chain with stay probability 0.995 (duration about 200). State A: volatility 2σ, IC 0.05. State B: IC −0.1 | θ = 0.5σ(2·0.05 − 0.1) = 0 unconditionally. The dependence exceeds any feasible block length |
| S3_stambaugh_insample_demeaned | information_violation | N6 with full-sample demeaning | 0 is the truth of the *causal* hypothesis. The demeaned statistic is biased by construction |

### Alternatives

| Name | DGP | Truth | Representable mechanisms |
|---|---|---|---|
| A1_weak / moderate / strong | One z with corr(z, r_{t+1}) = 0.02 / 0.05 / 0.10, among K − 1 nulls | θ(z) = σ·ic | {z} |
| A2_interaction | r = σ(0.08 x1 x2 + …); the product is offered | θ(x1x2) = 0.08σ; θ(x1) = θ(x2) = 0 (ingredients are true nulls) | {interaction} |
| A3_redundant_true | z plus proxies √l z + √(1−l) η, with l ∈ {1, .9, .8, .7, .6, .5} | θ = σ·0.05·√l | {z}; more than one confirmed proxy counts as duplicates |
| A4_incremental | x1, x2 with corr 0.6; r = σ(0.05 x1 + 0.02 x2 + s_e e) | θ(x1) = σ(b1 + c·b2) [M1]; θ(x2) = σ(c·b1 + b2) [composite 'M1+M2']; θ(x2⊥x1) = σ·0.02·0.8 [M2] | {M1, M2}. The composite counts as a true discovery but not as a recovery |
| A5_costs | d = s r − κσ\|Δs\| with κ = 0.06; fast φ = 0, slow φ = 0.95; all candidates `fixed_direction = +1` | fast: σ(0.05 − 0.06·√(4/π)) = −0.0177σ (gross true, **net false**); slow: +0.0349σ; nulls: −0.0677σ | {fast, slow}; only slow is recoverable |
| A6_mixture | 3 independent mechanisms with IC 0.05 among nulls | θ = σ·0.05 each | 3 |
| A7_outside_grammar | r loads on a hidden AR(1) state h (φ = 0.9, IC 0.1) that no candidate expresses | θ = 0 for every offered candidate | none. The correct outcome is "no discovery", not "unpredictable market" |
| A8_interaction_not_offered | As A2, but the product is not offered | θ = 0 for all | none |

**What a rejection means in A7 and A8.** Every offered hypothesis is a true null relative to I_t, so any rejection is a false discovery. Their "FDR" equals FWER by construction, and both are size checks under a predictable market.

## 4. Seeds and determinism

* **Seeding.** `SeedSequence([root_seed, crc32(env_name), replication])` is spawned into independent market and bootstrap streams.
* **Candidate order** is randomised per replication, so arm ordering cannot correlate with truth.
* **Replication is the unit.** Repeated candidates within one simulated market are never treated as independent replications (task constraint).
* **Determinism tests.** `test_environments.py::test_generation_is_deterministic_and_order_is_randomised` and `test_arms_metrics.py::test_replication_is_deterministic_and_order_free` (records compared without the CPU-time fields).

## 5. Recorded defects in this specification

1. **A5 sign flip (lab 0.1.0, pilot v1).** Arms froze direction = sign(discovery t) for every candidate. That produced −(s r − κσ|Δs|), in which costs become income: the score of no tradable strategy. The 48 noise candidates (θ = −0.0677σ) were scored as false nulls with oriented θ = +0.0677σ. They crowded out the true slow signal. The result was "power 1.000, FDR 0, mechanism recovery 0" in run `20261206T014037139268Z_pilot_v1_main`.
   * **Fixed in 0.2.0** by `Candidate.fixed_direction`.
   * **v1 A5 results are invalid as power or size evidence.** They are kept as recorded.
2. **A4 composite label (lab 0.1.0, pilot v1).** The label 'M1+M2' was counted as a third mechanism with a denominator of 2, giving recovery 1.311. **Fixed in 0.2.0.** The v1 A4 power, FDR and FWER figures are unaffected, because θ is unchanged; only the recovery figure is invalid.
