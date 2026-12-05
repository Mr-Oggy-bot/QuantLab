# Prioritized findings: independent audit of M2–M5 (subject `013b0e7`)

Details, counterexamples and remediation are in [INTEGRATION_RED_TEAM.md](INTEGRATION_RED_TEAM.md)
and [M5_SCIENTIFIC_AUDIT.md](M5_SCIENTIFIC_AUDIT.md). Each entry has execution evidence in
`results/audit/` or an executable test in `audit_lab/tests/`. "Owner" names the track that
must act. The auditor does not edit Codex branches.

**No Critical finding was confirmed.** Integrated acceptance is not declared here.

| Priority | ID | Severity | Component | Finding | Evidence | Owner |
|---|---|---|---|---|---|---|
| 1 | AUD-M5-05 | High | M5 pilot screen | `abs(IC)` screen counts out-of-sample sign reversals as confirmations. All 6 null "false leads" are reversals | m5_signflip_reanalysis.txt | Codex M5 |
| 2 | AUD-M5-01 | High | M5 `_score` | Only instrument 0 is scored, so results depend on instrument order | strict xfail `test_m5_score_is_permutation_invariant` | Codex M5 |
| 3 | AUD-M5-02 | High | M5 search | True predictor offered as a terminal and evaluated at generation 2 in 96/96 trials. The gate is hard-coded on `signal0` | strict xfail `test_search_is_equivariant_to_relabelling_signals`; m5_evidence_reanalysis.txt | Codex M5 |
| 4 | AUD-X-01 | High | M5↔M3 | M5 h = 1 label = M3 delay 0 (idealised). Delay 1 earns h = 2 | `test_m5_horizon_one_label_is_the_delay_zero_return`; Phantom Alpha v2 H3 | integration |
| 5 | AUD-X-03 | Medium-High | M5↔M3 | Cost-blind objective. Planted IC 0.05 gives net Sharpe +0.05 | Phantom Alpha v2 manifest | integration / M6 |
| 6 | AUD-M5-04 | Medium | M5 reporting | Duplicate and sign-equivalent identities inflate counts. 6/48 = 2 distinct events | m5_evidence_reanalysis.txt | Codex M5 / M6 |
| 7 | AUD-M5-03 | Medium | M5 `_score` | Candidate-specific rows, contrary to the spec's "common eligible observations" | `test_s12_…` | Codex M5 |
| 8 | AUD-M2-01 | Medium | M2 features / M4 | Silently stale features when the latest input is published late | strict xfail `test_missing_latest_return_is_rejected_or_flagged` | Codex M2 |
| 9 | AUD-INT-01 | Medium | integration | Root ledger lacks M3 events. M3 runner still appends there | `git show 013b0e7`, hash check | integration |
| 10 | AUD-M4-01 | Low | M4 | Vacuous `validate_label` call (the real gate is correct) | `test_s03_research_regression_…` | Codex M4 |
| 11 | AUD-M4-02 | Low | M4 | `synthetic_momentum` output has no origin index | code reading | Codex M4 |
| 12 | AUD-M3-01 | Low | M3 | Lot floor drops one lot at float grid points (29 → 28) | strict xfail `test_f08_…` | Claude M3 |
| 13 | AUD-X-02 | Low (latent) | M4↔M3 | Weight-sum tolerance 1e-9 vs 1e-12. Not observed in 400 outputs | `test_m4_optimiser_outputs_…` | shared policy |
| 14 | AUD-INT-02 | Info | integration | No M2→M3 or M4/M5→M3 bridge committed. Requirements 1–8 not yet testable end to end | `git show --stat 013b0e7` | integration |

## Recommended order of remediation

1. **Before any further M5 result is reported:**
   - AUD-M5-05: a sign-respecting screen;
   - AUD-M5-01: a panel estimand plus a permutation test;
   - AUD-M5-02: a name-neutral search with a randomised planted index.
   These three change the meaning of existing M5 numbers. The existing records stay as they
   are; corrected runs are new experiments.
2. **Before the first M4/M5→M3 bridge:**
   - AUD-X-01: bind the horizon to the execution configuration;
   - AUD-X-03: an edge classification field;
   - AUD-X-02: the feasibility policy;
   - AUD-M2-01: a staleness policy.
3. **Governance:** AUD-INT-01 (ledger) and AUD-M5-04 (effective family definition for M6).
4. **Low:** AUD-M3-01, AUD-M4-01, AUD-M4-02.

## Status of the 18 M3 failure modes (M2_M3_M4_M5_INTEGRATION_REVIEW §B)

| # | Failure mode | Audit result |
|---|---|---|
| F1 | split while an order is pending | verified correct (`test_s08_…`) |
| F2 | sizing that ignores pending orders | verified netted (`test_s05_…`) |
| F3 | tradable at decision, untradable at fill | verified cancelled (`test_s11_untradable_…`) |
| F4 | beyond-horizon orders | verified recorded, never filled |
| F5 | tiny NAV with a fixed fee | verified no overdraft (`test_f05_…`) |
| F6 | non-zero rf | out of scope (rf = 0); unchanged limitation |
| F7 | delisting / survivorship | contract gap; untestable until M2 bridge |
| F8 | lot boundary | **defect AUD-M3-01** |
| F9 | adapter price-index drift | not re-tested here (existing test rtol 1e-13 at T = 80); open |
| F10 | stale batches across rebalances | verified (`test_f10_…`) |
| F11 | dividend on untradable day | verified paid (`test_f11_…`) |
| F12 | annualisation P | API requires explicit P; unchanged |
| F13 | Sortino denominator | covered by existing metric tests; not re-tested |
| F14 | NW bandwidth off-by-one | statsmodels oracle (WSL); not re-tested |
| F15 | embargo asymmetry | existing split tests; not re-tested |
| F16 | strategy mutating its snapshot | verified impossible (`test_f16_…`) |
| F17 | common-random-numbers order dependence | not re-tested |
| F18 | runner hash scope | documented; unchanged |
