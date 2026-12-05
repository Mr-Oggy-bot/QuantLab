# THE FALSE ALPHA CHALLENGE: flagship campaign design (proposal; not preregistered, not run)

**Research question.** Can trustworthy false-discovery control be achieved without destroying
useful detection power, in synthetic markets where the truth is known? This is an open
question. A negative answer, meaning no protocol reaches both targets, is a publishable
outcome and must be reported as such.

## 1. Arms (identical data, search budget and seeds in every arm)

| Arm | Protocol | What is tested |
|---|---|---|
| A | Naive search: the M5 search on the full sample; report candidates with \|t\| ≥ 1.96 (i.i.d. SE) | the baseline researcher |
| B | Chronological validation, no multiplicity correction: search on discovery, freeze top-k with sign, test each on validation at one-sided 0.05 | Does a holdout alone suffice? |
| C | Conventional correction: B plus Holm (FWER) or BH (FDR) on the frozen top-k, using HAC p-values | Do textbook corrections suffice? |
| D | Dependence-aware falsification: B plus Romano–Wolf stepdown with joint stationary-bootstrap resampling on validation | M6 §4 step 3 |
| E | Full protocol: D plus procedure-level null calibration of the decision threshold, equivalence-class deduplication, execution-bound horizon, M3 net-economic gate, and a one-shot sealed confirmation of the final shortlist | M6 §4 complete |

Arms share the discovery output. A–E differ only in what happens after search. This is a
common-random-numbers comparison.

## 2. Environments (known truth)

* **Null families:**
  - N1: i.i.d. Gaussian;
  - N2: persistent predictors (φ = 0.98) with GARCH returns, which stresses spurious
    regression;
  - N3: a factor-driven cross-section;
  - N4: a regime-switching or break DGP.
* **Alternative families:**
  - A1: a direct offered signal, ρ ∈ {0.02, 0.05};
  - A2: an unoffered transformation (M5_SCIENTIFIC_AUDIT §4, H1);
  - A3: overlapping proxies (H2);
  - A4: a regime-dependent sign (H4);
  - A5: a high-turnover signal that is unprofitable after costs (H6);
  - A6: several true mechanisms mixed with many nulls, giving a non-trivial FDR denominator.
* Signal-name and instrument-order randomisation in every replication (AUD-M5-01/02).

## 3. Metrics (per arm × environment, Wilson 95 % intervals over replications)

Notation:
- V: false confirmations (claims whose equivalence class is not a true mechanism);
- S: true confirmations;
- R = V + S: all confirmations.

| Metric | Definition |
|---|---|
| Empirical type-I error | On a null environment: P(R ≥ 1) for single-hypothesis protocols. Per-hypothesis rejection rate for frozen candidates |
| FWER | P(V ≥ 1) |
| FDR | E[V / max(R, 1)] |
| Power | E[S / number of true mechanisms] |
| True-mechanism recovery | Fraction of replications in which the confirmed set contains the true **equivalence class**, with the correct sign and an execution-consistent horizon |
| Duplicate discovery rate | E[(confirmations − distinct equivalence classes confirmed) / max(R, 1)] |
| Abstention rate | Fraction of replications with no confirmation *and* an explicit abstention record, separated from failures |
| Computational cost | CPU seconds and peak memory per replication, measured (not estimated) |
| Economic edge (A5 and others) | Mean M3 net Sharpe of confirmed candidates at the bound horizon and declared cost |

## 4. Preregistered success criteria (to be fixed in the preregistration before any run)

> Refined in RESEARCH_PREP_REFINEMENT.md:
> - the error-control criterion applies to N1–N3 only (N4 is report-only, §1);
> - ρ = 0.02 is a declared low-power cell (§5);
> - the power ratio is evaluated at ρ = 0.05 with 10 instruments.

Proposed values, to be reviewed by a human before freezing:

* **Error control.** On every null family N1–N4, the upper Wilson bound of the arm's
  procedure-level FWER is ≤ 0.08. On A6, the FDR upper bound is ≤ 0.15 at target q = 0.10.
* **Useful power.** On A1 with ρ = 0.05, power is ≥ 0.5 × arm B's power. On A2 and A4,
  recovery is reported (no threshold; these are open problems).
* **Economic honesty.** On A5, the fraction of confirmations labelled `economic` is ≤ the
  null rate, because a cost-killed signal must not pass the economic gate.
* **Decision:** "E achieves both" if both the error-control and the useful-power criteria
  hold. If error control holds and power fails, the outcome is "control at the cost of
  power", and the power ratio is reported. Any other combination is "not achieved".

## 5. Replication counts from Monte Carlo uncertainty

> **Correction (2026-12-06, RESEARCH_PREP_REFINEMENT.md §6).** The R ≈ 500 claim below is
> wrong. Under the "Wilson upper ≤ 0.08" rule, a procedure with true FWER 0.05 passes one
> family with probability 0.768 at R = 500 (exact binomial), and N1–N3 jointly with ≈ 0.45.
> The revised recommendation is R = 1000 per error-control null family (≈ 0.92 jointly). N4
> is reported without pass/fail. The original text is kept below.

* The Wilson half-width at p = 0.05 is about 1.96 √(p(1−p)/R):
  - R = 200 gives ≈ 0.030;
  - R = 500 gives ≈ 0.019;
  - R = 1,000 gives ≈ 0.0135.
* To show FWER ≤ 0.08 when the truth is 0.05, the upper bound must clear 0.08 with high
  probability. That needs R ≈ 500 per null family; then 0.05 + 0.019 + margin ≈ 0.07.
* Power differences between arms are paired (same data). For a power of 0.5, the SE of a
  paired difference is ≤ 0.5/√R. R = 500 detects a 0.1 difference at about 3.5 SE.
* **Budget.** At 32-attempt M5 searches (≈ 2 s per search on the M5 pilot scale) plus
  bootstrap B = 499 Romano–Wolf on ≤ 20 frozen candidates, each replication is minutes, not
  seconds. 8 families × 500 replications must be staged, with each stage preregistered and
  budgeted, at ≤ 4 processes.

## 6. Exploratory versus confirmatory

1. **Stage 0, smoke:** R = 2 per environment. Measures cost and memory. Decides nothing.
2. **Stage 1, exploratory:** R = 200 on all environments, with all arms. Tunes nothing that
   Stage 2 tests. Any tuning, such as the block length rule or k, is recorded and frozen.
3. **Stage 2, confirmatory:** fresh seed root, R = 500 on N1–N4, A1 and A6, with the frozen
   arms. Criteria are evaluated exactly as preregistered.
4. **Stage 3:** sealed confirmation is not applicable to synthetic data. For any later real
   data, a separate preregistration and one-shot access are required.

## 7. Threats to validity (fixed in advance)

- Synthetic DGP families may be easier or harder than markets.
- Equivalence classes are defined by the truth registry, which is scorer-only.
- The stationary bootstrap is invalid under N4 by construction; that is intended, as a
  stress test.
- Costs are assumptions.
- Compute limits restrict search budgets, and results may not extrapolate to larger
  searches.
