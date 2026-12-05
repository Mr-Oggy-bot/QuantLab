# M5 discovery engine: scientific red-team audit (`29787c5`, as merged in `013b0e7`)

Scope:
- code: `src/quantlab/discovery/*` and `evaluation/discovery_attribution.py`;
- design: `campaigns/m5_recovery_v1/prereg.toml`, `scripts/m5_pilot.py`;
- evidence: the replay run `20261205T221251135091Z_m5_recovery_v1`, whose scientific
  records the M5 audit reports as identical to the initial run;
- claims: `docs/M5_PROVISIONAL_AUDIT.md`.

All numbers below come from:
- `results/audit/m5_evidence_reanalysis.txt`;
- `results/audit/m5_signflip_reanalysis.txt`;
- the audit tests;
- the M5 preregistration values quoted from the committed TOML.

## 1. What M5 has demonstrated

* A typed, bounded expression language whose evaluator is causal:
  - future perturbation does not change past values;
  - dataset extension preserves prefix values;
  - window, lag and rank operators match an independent explicit-loop reference to 1e-12
    (audit tests).
* Conservative canonicalization:
  - commutation, double negation and constant folding merge correctly;
  - non-commutative forms and different horizons are kept distinct.
* An append-only, hash-chained trial ledger. Proposal and outcome receipts cover rejected,
  duplicate and over-budget proposals. I did not re-verify the chain here; Codex's audit
  reports 7,680 verified events per run.
* Isolation:
  - discovery has no import route to the sealed-data loader;
  - `MarketData` refuses simulator objects and non-synthetic M2 partitions.
* On a design with planted IC 0.38, ranking by |IC| keeps the planted terminal at the top.

## 2. What M5 has not demonstrated

1. **Discovery of an unoffered mechanism.**
   - `signal0` (the planted predictor) is a terminal. Every algorithm evaluated it at
     proposal generation 2, in 96/96 trials.
   - The regime case's best observable form is a hand-built proposal keyed to the name
     `signal0` (AUD-M5-02). It was the most frequently selected expression in case F
     (8/48), yet case F passed no screen.
   - "63/64 direct recovery" is therefore a property of *ranking an offered terminal*, not
     of search.
2. **Panel predictability.** Only instrument 0 of 3 is scored (AUD-M5-01).
3. **Out-of-sample replication with a fixed sign.** The screen is two-sided (AUD-M5-05):
   - 60 of 288 assessed candidates reversed sign;
   - all 6 pure-null "false leads" are reversals.
4. **Error rates.** The pure-null rate needs an effective count of independent events:
   - Case A: 48 selections, 28 distinct expressions, 29 distinct (seed, expression)
     evaluations. The 6 crossings are 2 distinct (seed, expression) events.
   - With 2 seeds per case, no error rate can be estimated with useful precision. M5's own
     audit says so for the null.
5. **Realistic signal strength.** The planted IC of 0.38 is far above any IC an equity
   researcher would expect. Recovery at IC 0.38 says little about recovery at 0.02–0.05,
   where Phantom Alpha shows the economic edge is already marginal.
6. **Economic relevance.** The objective is cost- and turnover-blind, and it is scored at
   h = 1, which is delay-0 economics (AUD-X-01, AUD-X-03).

## 3. Item-by-item review

| Topic | Assessment |
|---|---|
| Search-budget comparability | Equal attempt and work caps. Every algorithm spends its first proposals on the same terminals, which dominate outcomes at 32 attempts. Comparisons between algorithms are therefore near-degenerate on these cases. |
| Repeated evaluation of related expressions | Exact duplicates are linked. Sign-flipped (`neg`) and rescaled (`add(x,x)`) forms are separate identities with identical \|IC\|, and both are often selected. Example: in case A, a pair with discovery IC (−0.108, +0.108) were both assessed. |
| Effective family size | Reported family = proposals. The effective family is much smaller and unknown. See §4 for an estimator to preregister for M6. |
| Adaptive selection bias | Discovery IC is selected, so it is biased upward. Assessment on a fresh suffix removes the selection bias for a single frozen candidate. It does not, however, give a valid family-level error rate without the effective count. |
| Candidate-specific missingness | Each candidate is scored on its own valid rows (AUD-M5-03). The coverage multiplier partly offsets this. Contrary to the specification's wording. |
| Canonicalization validity | Sound as far as it goes (tests pass). It intentionally does not merge `lag(lag(x,1),1)` with `lag(x,2)`, or scale and sign equivalents. That is acceptable only if equivalence classes are reported to M6. |
| Numerical stability | Invalid operations are masked and counted. `div` by exact zero is masked, but near-zero denominators are not, so ratios can produce extreme but finite values. Pearson IC on such values is outlier-dominated. **Untested risk**: add a test with a denominator near 1e-300. |
| Attribution graph accuracy | The graph is scorer-side and uses the true generator configuration. "Direct", "redundant" and "inherited" are claims about the DGP, so they cannot be validated by the same DGP. This is fine as a scorer, but should not be described as an inference. |
| Causal interpretation | M5 documentation uses "mechanism" and "direct prediction". These are registry-relative labels and must not be read as causal claims about markets. |
| Hidden final-holdout access | None found. `MarketData.from_m2` rejects non-synthetic partitions. Discovery receives an owned prefix; this was fixed in `3fa2b05`. The assessment suffix starts at prefix − 1, and its label rows do not overlap discovery labels (checked by reading `predictive_rows`). |
| Failed-proposal completeness | Proposal and outcome pairing includes rejections (code reading, `discover`). The audit did not re-verify the chains. |

## 4. Harder discovery environments (proposed; not run)

Each environment states the truth, the observable inputs and what success means. Planted ICs
are in the realistic range 0.02–0.08. Every environment includes a matched null (the same
generator with the effect switched off) and at least 50 seeds.

| ID | Environment | Truth | Offered inputs | Success |
|---|---|---|---|---|
| H1 | Unoffered transformation | r_{t+1} ∝ ρ·(s_t − mean_20(s_t)) | `s` only | Finds a mean-reversion form. The raw `s` must not rank first. |
| H2 | Overlapping information | Three proxies `p_k = s + η_k` with correlation 0.6–0.9 to `s`. `s` is not offered | `p_1..p_3`, noise inputs | Selects any one proxy and labels the others redundant. Does not count three discoveries. |
| H3 | Nonlinear versus simpler spurious | r ∝ ρ·sign(s)·\|s\|^0.5. A spurious `q` matches only in-sample, by construction | `s`, `q`, noise | Rejects `q` out of sample. Keeps the nonlinear form or its best linear proxy. |
| H4 | Regime switch | sign(ρ) flips with a latent regime observable only through realised volatility | `s`, `return` | Finds the gate **without** a hand-coded proposal. |
| H5 | Inherited predictability | φ = 0.98 persistent `x`. Only `x_{t-5}` matters | `x` | Labels lags as inherited from one mechanism and reports one discovery, not many. |
| H6 | Statistical edge that disappears after costs | ρ = 0.05 with φ = 0.3 (high turnover) versus ρ = 0.03 with φ = 0.95 (low turnover) | both | After an M3 net evaluation, ranks the low-turnover signal higher. The statistical ranking is opposite. |
| H7 | Name and order adversary | Planted column index and instrument order randomised per seed | — | Results invariant in distribution (AUD-M5-01/02 regression). |

The "effective number of trials" estimator to preregister for M6: cluster evaluated
candidates by the absolute correlation of their score vectors on the discovery sample
(threshold 0.9). Report the cluster count. As a robustness check, also report the
eigenvalue-based effective number from the candidate correlation matrix. This is a
descriptive quantity until M6 calibrates it.

## 5. Bottom line

M5 is a well-engineered, causal, auditable **hypothesis-evaluation** system. It has **not**
yet been shown to *discover* anything that was not handed to it. Its reported error counts
also need correction:
- a sign-respecting screen;
- distinct-event counts;
- panel scoring.

None of this invalidates the preserved M5 records. Corrected analyses are new experiments.
