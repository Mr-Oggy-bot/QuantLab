# PROPOSED preregistration: M6 confirmatory calibration (C1)

> **DRAFT. NOT FROZEN. NOT A PREREGISTRATION YET.** This proposal is for the human owner and Codex to review. No confirmatory run may use it until a human freezes a copy. Freezing means a committed TOML with `stage = "confirmatory"` and a hash recorded in `docs/DECISIONS.md`. The lab harness refuses `stage = "confirmatory"` today, by design. Every number below traces either to a recorded command output under `results/claude_m6_calibration/` or to a run_id under `experiments/claude_m6_calibration/`. All pilot evidence cited is **exploratory**.

Machine-readable companion: [`campaigns/claude_m6_calibration/PROPOSED_c1_confirmatory.toml.draft`](../../campaigns/claude_m6_calibration/PROPOSED_c1_confirmatory.toml.draft). The `.draft` suffix keeps it from being loaded by the harness.

## 1. Subject and comparators

* **Subject.** The Codex M6 production falsification engine, through its public API, under the interface in `coordination/CLAUDE_M6_CALIBRATION_CONTRACT.md`. **Status: no engine API exists at the time of writing.** The subject cannot be named by commit until it does.
* **Comparators** run on the same markets (common random numbers):
  * the lab's arms A, B, C (Holm), C_BH, D (Romano–Wolf) and E (D plus dedup, vault and provenance);
  * D in both studentisations, `bootstrap_se` and `iid` (see §6).
* **Parity.** Every arm gets the same discovery data, assessment data, B and block length. Any difference in the information or computation an arm receives must be reported as a column in the results. Statistically, arm E differs from D only through dedup.

## 2. Hypotheses and truth

As in `docs/calibration/SYNTHETIC_TRUTH_SPECIFICATION.md`: H0_j: θ_j ≤ 0 on the frozen-direction score, with truth relative to the offered information set. Candidates repeated within one simulated market are not independent replications. **The replication is the unit.**

## 3. Primary design (proposed)

| Item | Value | Source or reason |
|---|---|---|
| Gating null families | N1, N2, N3, N4, N5, N6, N7 (7) | Classes supported or supported_slow |
| Report-only stress | S1, S2, S3 | Out of assumption or information violation. **Never confirmatory** |
| Alternatives | A1_weak/moderate/strong, A2–A8 | |
| Primary setting | N = 10, K = 50, m = 20, n_d = n_a = 1000, gap = 5, α = 0.05, q = 0.10, B = 999, L = 5 | As in pilot_v1_main |
| Replications | **R = 2000** per environment | §5 |
| Root seed | **A new seed chosen at freeze time**, not 6062026 | The pilot seed has been seen |

**Secondary settings** (R = 1000, report-only unless the owner decides otherwise before freezing): n = 250 with N = 1; L = 20; m = 50; gap 0 and 200.

## 4. Decision criteria (proposed; all fixed before the run)

### 4.1 Error control: both must hold on the primary setting

* **E1 (per family).** For each of the 7 gating nulls, the Wilson 95% upper bound of FWER is ≤ **0.08**.
* **E2 (pooled).** The pooled gating-null FWER (7 × 2000 = 14 000 replications) has a Wilson 95% upper bound ≤ **0.065**.

Operating characteristics, computed exactly by `calibration_lab.design` at `24c79aa` (§§1, 2 and 6 of [`design_calculations_24c79aa.txt`](../../results/claude_m6_calibration/design_calculations_24c79aa.txt)):

| True FWER in every family | 0.040 | 0.050 | 0.055 | 0.060 | 0.065 | 0.070 |
|---|---|---|---|---|---|---|
| E2 pass probability (R = 2000, bound 0.065) | 1.000 | 1.000 | 0.999 | 0.673 | 0.024 | 0.000 |

* **What this does not mean.** 0.08 and 0.065 are **empirical tolerances, not proof of exact 0.05 control.** A procedure at a true 0.06 passes E2 about two times in three. The bounds detect over-size of about 1.5 percentage points or more; they cannot distinguish 0.05 from 0.055.
* **Why E1 alone is not enough.** At R = 2000 and bound 0.08, E1 passes a true FWER of 0.06 with probability 0.938 per family (design §1).
* **Why "within MC error on ≥ 3 families" is not enough.** That is the acceptance-criteria wording. A procedure at 0.06 everywhere satisfies it with probability 0.751 at R = 2000, and 0.964 at R = 1000 (design §7). This proposal therefore *adds* E2 rather than relying on that wording.

### 4.2 Power: absolute and relative, both required

* **P1.** On A1_moderate (IC 0.05), power_any ≥ **0.90** (point estimate) for the subject. Pilot evidence: D 0.988 [0.974, 0.994], run `20261206T014037139268Z_pilot_v1_main`. The design calculation gives ≥ 0.98.
* **P2.** On A6_mixture, mean mechanism recovery ≥ **0.90**. Pilot D: 0.987.
* **P3.** On A2_interaction (offered), power_any ≥ **0.90**. Pilot D: 1.000.
* **P4 (relative, paired).** On A1_moderate, A3, A4 and A6, the difference power_any(subject) − power_any(Holm, arm C) on the same markets has a paired 95% lower bound ≥ **−0.02**. A max-T stepdown should weakly dominate Holm under dependence.
* **Report, but not a criterion.** The ratio to arm B ("the cost of honesty"). The instruction states that half of arm B is insufficient by itself, and it is not used here.
* **P5 (A5).** Two parts:
  * **P5a, size:** on A5_costs, the FWER over the one-sided net-of-cost hypotheses has a Wilson upper bound ≤ 0.08. Any rejection of fast_signal_net (gross-true, net-false) or of a noise candidate is false.
  * **P5b, power:** power for slow_signal_net is **reported without a threshold**. The v2 pilot measured 0.726 [0.685, 0.763] for D (`…025608425320Z`), and a threshold chosen from that value would be tuned to it.
  * The v1 A5 result is invalid (truth spec §5).
  * The subject must accept one-sided, fixed-direction hypotheses for net-of-cost scores (contract §2.3).

### 4.3 Declared limitations: no pass criterion, reported with CIs

* **A1_weak (IC 0.02) has limited power at this configuration, and this is declared before the run.** End-to-end power is predicted at 0.18–0.56 by the design (§4) and measured at 0.195 [0.161, 0.234] for D in the pilot. **No criterion is set, and none may be added after execution.**
* **The short single-instrument setting (n = 250, N = 1)** has power 0.05–0.12 even at IC 0.10 in the pilot. It is a size study only.
* **A7 and A8** (no representable mechanism): every rejection is false. Reported as additional size checks, and flagged if the Wilson upper bound is > 0.08.

### 4.4 Information discipline (pass/fail, deterministic)

* The engine never receives truth.
* Discovery never reads assessment rows.
* Provenance covers every candidate.
* `ineligible_gap` is distinct from non-rejection.

These are checked by the lab's tests and mutants. 25/25 were killed at `0da0fda`; for the 26-mutant result at the final commit, see the handoff.

## 5. Choice of R

From design §§1–2 and 6: at R = 1000, E1's joint pass probability for a correct procedure is 0.817 over 7 independent families, which means 18% false failures. At R = 2000 it is 0.999. The measured cost of the primary grid at R = 2000 is about 0.87 CPU-h for the lab arms, from 0.0781 CPU-s per task in pilot_v1_main, plus the engine's unknown cost. **Recommendation: R = 2000.**

## 6. Unresolved before freezing

1. **The lab's reference arm D (`bootstrap_se`) is over-sized in the pilot.** Pooled gating-null FWER is 0.059 [0.052, 0.068] at the primary setting and 0.081 at L = 20.
   * Per-draw `iid` studentisation reduces this to 0.053 and 0.062 on paired markets (calibration report §5).
   * That studentiser is valid only for martingale-difference scores.
   * A long-run-consistent per-draw studentiser is **not implemented**.
   * The subject is judged against **truth** (E1, E2), never against D. Both D variants are reported as comparators only.
2. **Engine API**: not yet available (contract §4).
3. **P5b** carries no power threshold by design (see §4.2).
4. **Whether any secondary setting gates.** This is the owner's decision.
5. **Literature references remain unverified** (truth spec preamble).

## 7. Staged execution plan (proposed)

| Stage | What | R | Evidence status | Cost (lab arms, measured basis) |
|---|---|---|---|---|
| 0 | Smoke and pilots v1–v3 | 500 | Exploratory (done or running) | Recorded per run |
| 1 | Exact engine-vs-oracle comparison on fixed index matrices | deterministic | Pass/fail at 1e-12 | Seconds |
| 2 | Full-grid dry run of the engine adapter | 200 | Smoke, **not evidence** | ≈ 0.09 CPU-h + engine |
| 3 | **Confirmatory C1**, primary setting, frozen preregistration, new seed | 2000 | Confirmatory | ≈ 0.87 CPU-h + engine |
| 4 | Secondary settings | 1000 | As decided at freeze | ≈ 0.5–1 CPU-h + engine |

No stage is a multi-day campaign. Each stage starts only after the previous one has been reviewed.
