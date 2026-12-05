# Integration red team: M2–M5 (independent adversarial audit)

Auditor: Claude, branch `audit/claude-integration` (worktree `C:\Projects\QuantLab-Audit`,
base `8e5a451`). Subjects were inspected and executed only as committed snapshots via
`git archive`:
- M1 `c158af4`
- M2 `e5f7866`
- M3 `8e5a451`
- M4 `0986e77`
- M5 `29787c5`
- integration `013b0e7` (the merge of `29787c5` and `8e5a451`)

No other worktree was opened for writing.

**This document does not declare integrated acceptance.**

## Evidence base

| Run | Subject | Result line | File |
|---|---|---|---|
| audit suite, Windows | integration `013b0e7` | `72 passed, 4 xfailed in 2.09s` | results/audit/windows_integration_head_013b0e7.txt |
| audit suite, Linux (WSL clean clone of audit commit `af2a77c`) | integration `013b0e7` | `72 passed, 4 xfailed in 1.89s` | results/audit/linux_auditsuite_af2a77c_on_013b0e7.txt |
| audit suite, Windows | composite `29787c5` + M3 `8e5a451` overlay | `72 passed, 4 xfailed in 2.05s` | results/audit/windows_composite_29787c5_plus_8e5a451.txt |
| audit suite, Windows | M3 only `8e5a451` | `37 passed, 5 skipped, 1 xfailed` | results/audit/windows_m3_only_8e5a451.txt |
| audit suite, Windows | M5 only `29787c5` | `32 passed, 2 skipped, 3 xfailed` | results/audit/windows_m5_only_29787c5.txt |
| project suite, Linux clean clone | integration `013b0e7` | `355 passed in 30.11s` | results/audit/linux_integration_013b0e7_pytest.txt |
| M5 evidence re-analysis | `013b0e7` M5 replay run | see file | results/audit/m5_evidence_reanalysis.txt |
| M5 sign-flip re-analysis | same | `assessed 288 sign flips 60` | results/audit/m5_signflip_reanalysis.txt |

Each strict `xfail` encodes a confirmed defect, identified by its finding ID. If a defect is
fixed, its xfail turns into a failure and forces a review. The audit suite is in
`audit_lab/`. It uses rational and brute-force reference oracles in `audit_lab/reference/`,
which import neither quantlab nor numpy.

## Severity scale

| Level | Meaning |
|---|---|
| Critical | can manufacture an apparently profitable strategy from information that would not have been available, or corrupt evidence |
| High | can materially misstate discovery, significance or economic edge in reported results |
| Medium | wrong in specific conditions or violates a stated contract without a demonstrated large effect |
| Low | latent or bounded effect, defence-in-depth |

**No Critical finding was confirmed.** Several leakage defects could each have manufactured
profitable strategies. I looked for them and none was present, with these exceptions noted:
- look-ahead in M2 availability selection, revision handling, M3 fill timing, M3
  pending/split handling and M5 prefix/suffix label overlap were all tested and behave
  correctly;
- the closest risks are AUD-X-01 and AUD-M5-05, which inflate statistical rather than
  economic evidence.

---

## AUD-M5-01 (High): discovery scores only the first instrument

* **File / function:** `src/quantlab/discovery/search.py::_score`, lines `scores =
  evaluation.values[index, 0]`, `response = labels[:, 0]` and `control = ...[index, 0]`.
* **Violated assumption:** the panel hypothesis language types inputs as *instrument panels*
  and includes cross-sectional `rank`. Its score should be a property of the panel, invariant
  to instrument order. Only column 0 is scored. Neither the specification nor the audit says
  this.
* **Counterexample:** see `audit_lab/tests/test_oracle_m5_discovery.py::test_m5_score_uses_only_first_instrument`.
  - Setup: T = 400, N = 4. The signal predicts assets 1–3 (β = 0.5σ), and asset 0 is noise.
  - The pooled panel IC, computed by the independent reference `reference.stats.pearson`, is 0.368.
  - `_score` returns −0.009.
  - Swapping columns 0 and 1 changes the score to 0.497 (probe output).
* **Expected:** a pooled or cross-sectionally averaged IC that does not change when
  instruments are permuted.
* **Observed:** the score of instrument 0 alone, so results depend on instrument order
  (strict xfail `test_m5_score_is_permutation_invariant`).
* **Consequence:**
  - All M5 recovery statistics in `docs/M5_PROVISIONAL_AUDIT.md` describe asset 0 of 3, not a
    panel.
  - Selection can lock onto one asset's idiosyncratic noise.
  - `rank`-based expressions are scored as one asset's rank.
  - The effective sample is 1/N of what the panel suggests.
* **Remediation:**
  - Score the pooled panel or the mean of per-decision cross-sectional ICs. The second is the
    M4 specification's estimand.
  - Declare the estimand in the hypothesis record.
  - Add a permutation-invariance test. The strict xfail here becomes that test.

## AUD-M5-05 (High): the assessment screen counts out-of-sample sign reversals as confirmation

* **File / function:** `scripts/m5_pilot.py::_trial` uses `high_ic = abs(ic) >=
  minimum_assessment_ic` and `strong_partial = abs(score.incremental) >= ...`. The objective
  in `search.py::_score` also uses `abs(marginal)`.
* **Violated assumption:** a discovered predictive relation has a sign. Confirmation
  requires the same sign out of sample.
* **Counterexample:** taken from committed evidence (`results/audit/m5_signflip_reanalysis.txt`).
  - Of 288 assessed candidates, 60 reverse sign between the discovery prefix and the
    assessment suffix.
  - **All 6 "false leads" in the pure-null case A are sign reversals.** Examples: discovery
    IC +0.135 then assessment −0.176; +0.099 then −0.186.
* **Expected:** an assessed IC with the opposite sign is a failed replication.
* **Observed:** it is counted as `high_ic`.
* **Consequence:**
  - Under a sign-respecting screen, the M5 null false-lead count in this run is 0/48, not 6/48.
  - For planted cases the sign reversal did not occur among direct recoveries. The defect
    still makes any reported "recovery" rate an upper bound for a two-sided relation.
  - M6 must not inherit this screen.
* **Remediation:**
  - Freeze the discovery sign with the candidate.
  - Screen on `sign(discovery IC) × assessment IC`.
  - Report reversals as their own outcome.

## AUD-M5-02 (High, scientific validity): the true predictor is offered, and a hand-built gate is keyed to `signal0`

* **File / function:** `src/quantlab/discovery/search.py::_Proposals.__init__`.
  - Every observable terminal is queued first, so every algorithm evaluates the raw inputs
    first.
  - If inputs named `signal0` and `return` exist, the queue also gets
    `where(gt(volatility(return,4), volatility(return,12)), signal0, neg(signal0))`.
* **Violated assumption:** a discovery benchmark must not encode the identity or form of the
  planted mechanism in the proposal generator. A search should also be equivariant to
  relabelling its inputs.
* **Counterexample:**
  - `test_search_offers_a_hand_built_gate_on_signal0` passes, which shows the gate is
    proposed.
  - The strict xfail `test_search_is_equivariant_to_relabelling_signals` shows proposals
    depend on the column name.
  - Committed evidence: bare `signal0` was evaluated at proposal generation 2 in **96 of 96
    trials** across all four algorithms (`results/audit/m5_evidence_reanalysis.txt`).
  - In case F, the hand-built gate is the most frequently selected expression (8 of 48).
* **Consequence:**
  - "Direct recovery 63/64" measures whether ranking keeps an already-evaluated terminal at
    the top. This is a sorting property, not discovery.
  - The four algorithms are indistinguishable on this metric by construction.
  - The M5 audit already notes that independent discovery "remains unvalidated". This
    finding quantifies why. See docs/independent_review/M5_SCIENTIFIC_AUDIT.md.
* **Remediation:**
  - Remove name-specific proposals.
  - Randomise the planted column index per replication.
  - Add environments where the mechanism is not a terminal.
  - Report recovery against a "terminals only" baseline.

## AUD-X-01 (High, integration): the M5 horizon-1 label is M3's idealised delay-0 return

* **Files:**
  - `src/quantlab/discovery/market.py::MarketData.predictive_rows`: `h = 1` gives the return
    ending at decision `t+1`;
  - `src/quantlab/backtest/contracts.py::ExecutionConfig`: delay `d` with close timing first
    earns `r_{t+d+1}`.
* **Violated assumption:** statistical edge used for economic claims must be measured at the
  horizon the execution contract can actually earn.
* **Counterexample:** `test_m5_horizon_one_label_is_the_delay_zero_return`.
  - Setup: an AR(1) signal (φ = 0.5) with planted ρ = 0.1 and T = 20,000.
  - M5 reports h = 1 IC ≈ ρ and h = 2 IC ≈ ρφ, each within 4 SE of the independent
    reference `ar1_predictive_ic`.
  - The M5 pilot used `horizon = 1`.
  - Phantom Alpha v2 H3 measured the economic size of this gap: planted signal-tilt Sharpe
    +0.124, t = 11.75.
* **Consequence:** discoveries scored at h = 1 overstate what an engine with delay ≥ 1 can earn.
* **Remediation:**
  - Bind each hypothesis's horizon to a declared execution configuration (`h = d + 1` for
    close timing).
  - Record that configuration in the hypothesis identity, per interface requirement 5 in
    `coordination/CLAUDE_M3_HANDOFF.md`.

## AUD-X-03 (Medium-High): statistical edge is not economic edge, and the discovery objective is cost-blind

* **File:** `search.py::_score`. The objective is coverage × (|IC| + ½|partial IC|) minus a
  complexity penalty. It has no turnover or cost term.
* **Evidence:** Phantom Alpha v2 (`docs/M3_PROVISIONAL_AUDIT.md`). In the planted DGP the
  planted signal has population IC 0.05 at h = 1:
  - signal tilt at delay 1 with 10 bp per unit notional has mean **net Sharpe +0.050**;
  - turnover is 0.47 per day, and annual cost 0.1188 equals 0.4715 × 252 × 10 bp, an
    independent arithmetic check;
  - without costs, Sharpe is +1.085.
* **Consequence:** an M5 "discovery" with high IC and high turnover can be economically
  worthless. Classification must be explicit (interface requirement 4).
* **Remediation:**
  - Add `edge_class ∈ {statistical, economic}` to M5 receipts.
  - Grant `economic` only after M3 net evaluation under recorded execution assumptions.

## AUD-M5-03 (Medium): candidates are scored on candidate-specific rows

* **File:** `search.py::_score` (`mask` is per candidate).
* **Violated statement:** M5 specification: "Rank by absolute marginal and incremental IC on
  common eligible observations."
* **Counterexample:** `test_s12_candidates_are_scored_on_candidate_specific_rows`.
  - `signal0` and `signal0 + 0·mean(signal0, 64)` produce identical values where both are
    defined.
  - They are scored on 299 and 236 rows respectively.
* **Consequence:**
  - Comparisons mix different samples. A data-dependent mask can select favourable
    sub-periods.
  - The coverage multiplier in the objective partly compensates. I did not measure a large
    effect, so the severity is Medium.
* **Remediation:** score all candidates in a search on one common row set fixed by the
  maximum admissible lookback, or record both scores.

## AUD-M5-04 (Medium): redundant identities inflate the hypothesis family and the event counts

* **Evidence:** `results/audit/m5_evidence_reanalysis.txt`.
  - Case B selected 48 candidates but only 15 distinct expressions, and 4 distinct
    (seed, expression) direct recoveries.
  - In case A, the 6 false leads are 2 distinct (seed, expression) events.
  - `neg(x)` and `add(x, x)` have identical |IC| to `x` under the objective, but they are
    distinct identities.
* **Consequence:**
  - Counts such as 63/64 and 6/48 overstate the number of independent events. With 2 seeds
    per case, the data supports at most 2 independent realizations per case.
  - Any multiplicity correction must use an effective family. Raw counts either overstate
    or understate it.
* **Remediation:**
  - Report distinct (seed, information-equivalence class) counts.
  - Treat sign flips and positive rescaling as equivalent under an |IC| objective. Record
    them as linked, as M5 already does for exact duplicates.

## AUD-M2-01 (Medium): features can be silently stale

* **Files:**
  - `src/quantlab/data/features.py::_rows` and `FeatureCompiler._window`;
  - `src/quantlab/research/alpha.py::return_signal`.
* **Violated assumption:** interface requirement 6 says to reject unsupported data gaps or
  incomplete information coverage.
* **Counterexample:** `test_missing_latest_return_yields_value_with_stale_observation`.
  - Daily returns, with the latest return (day 6) published 6 hours after the day-6 decision.
  - `rolling_return(2)` at the day-6 decision returns a window ending day 5, with no error.
  - The strict xfail requires rejection or an explicit staleness flag.
* **Expected:** an error, or a declared maximum staleness that is checked.
* **Observed:** a causal but stale value. Only `FeatureValue.observation` reveals it.
* **Consequence:**
  - This is not leakage. It is a mislabelled information set: a consumer that aligns by
    decision treats day-5 information as day-6 information.
  - M5 `MarketData.from_m2` requires exact same-origin cells, so it is protected. The M2
    `FeatureCompiler` and M4 calendar regressions are not.
* **Remediation:** add a `max_staleness` (or exact-reference) policy per input. Reject
  otherwise, and record the policy in the witness.

## AUD-INT-01 (Medium, governance): integration splits the M3 ledger history

* **Evidence:**
  - At `013b0e7`, `experiments/ledger.jsonl` equals the 21-line master ledger.
  - The 8 M3 events appended on `agents/claude-m3` live only in
    `experiments/claude_m3/ledger-at-8e5a451.jsonl`. Its SHA-256 is `bfa0843b…`, identical to
    the M3 ledger at `8e5a451`, which I verified. That preservation is correct.
  - However, the integrated `scripts/m3_phantom_alpha.py:52` still appends to
    `experiments/ledger.jsonl`.
* **Consequence:**
  - Future M3 campaign events will go to a root ledger that lacks the M3 history. The M3
    audit's statement about "ledger events" refers to a file that no longer contains them on
    the integration line.
  - This is not a deletion of evidence, but provenance becomes fragmented.
* **Remediation:** either append the 8 M3 records to the root ledger (append-only, permitted),
  or point the M3 runner at the M3 ledger. Record the choice in an ADR.

## AUD-M4-01 (Low): a vacuous label-availability check in `temporal_predictability`

* **File:** `src/quantlab/research/alpha.py::temporal_predictability` calls
  `validate_label(row.label, decision, row.label.clock.availability)`. The training cutoff it
  passes is the label's own availability, so the availability branch can never raise.
* **Actual gate:** `train = label.availability <= fit_cutoff`. It is correct:
  `test_s03_research_regression_excludes_labels_unavailable_at_cutoff` matches the brute-force
  `trainable_pairs` reference.
* **Remediation:** pass `fit_cutoff`, or remove the call, so the check is not mistaken for
  protection.

## AUD-M4-02 (Low): `synthetic_momentum` returns an unindexed array

* **File:** `alpha.py::synthetic_momentum`. Row k corresponds to decision k + lookback − 1,
  but no origin index is returned.
* **Risk:** a caller that pairs it positionally with `feature_target` labels shifts by
  lookback − 1 periods. This is an off-by-k hazard, not an observed misuse.
* **Remediation:** return (origin index, values).

## AUD-M3-01 (Low): lot rounding drops a whole lot on float grid points

* **File:** `src/quantlab/backtest/accounting.py::_round_lot`: `floor(x / lot) * lot`. It is
  used by `engine._orders_from_targets`.
* **Counterexample:** `test_f08_lot_rounding_drops_a_whole_lot_on_float_grid_error`.
  - Target 0.29 × NAV 100 / price 1 = 29 shares.
  - Float arithmetic gives 28.999999999999996, which floors to **28**.
* **Consequence:** under-allocation by one lot. It is conservative in direction (never
  overspends) and bounded.
* **Remediation:** floor with a relative tolerance of a few ULPs, or use rational lots. Then
  the strict xfail `test_f08_lot_rounding_reaches_exact_grid_target` passes. M3 is the
  auditor's own track; this is recorded without changing `agents/claude-m3`.

## AUD-X-02 (Low, latent): weight-feasibility tolerances differ

* M4 `_checked` accepts |Σw − budget| ≤ 1e-9. M3 rejects Σw > 1 + 1e-12.
* In 200 random optimisations, 400 outputs from minimum-variance and equal-weight were all
  accepted by M3 (`test_m4_optimiser_outputs_are_accepted_by_m3_validation`). The mismatch
  was not observed in practice.
* M4 `volatility_target(max_gross=3)` is correctly *rejected* by M3
  (`test_m4_volatility_target_with_leverage_is_rejected_by_m3`).
* **Remediation:** the shared feasibility policy (interface requirement 8). The bridge
  projects to Σw ≤ 1 with a recorded residual.

## AUD-INT-02 (Informational): no bridge has been committed yet

`013b0e7` merges code bases without any M2→M3 panel adapter or M4/M5→M3 strategy bridge.
Interface requirements 1–8 are therefore untestable end to end. The cross-component tests here
cover the parts that exist:
- M2 `realized_return` equals the M3 total-return formula to 1e-15, including a same-day
  dividend and split;
- M4 targets pass or fail M3 validation as expected;
- the M5 horizon matches M3 timing.

Re-run `audit_lab/run_subject.py` against each future integration commit.

## Properties verified (no defect found)

Positive results, preserved as evidence:
- M2 delayed and revised observations match a brute-force vintage oracle.
- M2 refuses return intervals without ActionCoverage.
- M2 applies dividends before same-day splits.
- M2 refuses gaps inside windows.
- M3 delay and next-open timing, pending-order netting, split-adjustment of pending orders,
  dividends on untradable days, the feasibility boundary at exactly 1 + 1e-12, the abstention
  versus liquidation semantics, rejection of NaN prices, beyond-horizon recording, and
  conservation are all correct. The engine's fills replayed in exact rational arithmetic
  match engine NAV to 1e-12 over 6 random seeds with corporate actions.
- M3 is permutation-invariant to 1e-13.
- M3 scales with capital with proportional costs only. The documented fixed-fee exception
  holds directionally.
- M3 replay is bit-identical, and future price changes do not alter past NAV.
- M5 window operators match an explicit-loop reference to 1e-12.
- M5 lag and rank match references.
- M5 is causal under future perturbation and preserves prefixes under dataset extension.
- M5 canonical equivalences hold, and non-commutative expressions are not merged.
- M5 has no import route from discovery to sealed data.
- `MarketData` refuses simulator objects.
