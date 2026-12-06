# Claude remediation verification: re-audit handoff

## Current status (2026-12-06): final re-audit of `7eec382` done

* Subject: `integration/m2-m5` at `7eec382d306d531ccc4f2dc743aeddf32c5890b7` (committed, both
  follow-ups included). Codex's dirty worktree was not used and not modified.
* Report: [FINAL_REMEDIATION_REAUDIT_7eec382.md](../docs/independent_review/FINAL_REMEDIATION_REAUDIT_7eec382.md).
* Converted suite at audit commit `8a9b096`:
  - Windows: `131 passed, 16 xfailed`;
  - WSL clean clone: `131 passed, 16 xfailed in 13.24s`;
  - `--runxfail`: `16 failed, 131 passed`.
* Mutants: `killed 14/14 applicable`.
* Chains and evidence: `RESULT PASS`.
* Challenge replicated: summary identical to the `5e5b763` run.
* Verdict:
  - **A (synthetic local foundation): conditional pass.** No Critical or High finding remains.
    Conditions: AUD-RA-01 (Medium, latent stale reference in `from_m2` multi-date panels) and
    AUD-RA-02 (cited remediation evidence is uncommitted).
  - **B (real-market and formal research acceptance): not established.**
  - **M6:** conditional progression may be authorized by the owner, with the external
    blockers kept open.
* Sections §1–§5 below describe the earlier pre-remediation phase (subject `013b0e7`). Their
  "no checkpoint" statements are historical. The xfail table in §1 is superseded by §3.1 of the
  final report.


* Branch `audit/claude-remediation`, created from the audit checkpoint `c8fa3bc`.
  `audit/claude-integration` is preserved at `c8fa3bc`. Worktree `C:\Projects\QuantLab-Audit`.
* **No Codex remediation checkpoint was available.** `integration/m2-m5` was at `013b0e7`
  when last checked this session. Everything below was run against `013b0e7`. The re-audit
  protocol in §2 is ready to run when Codex commits.
* Nothing in Codex's worktree or branches was modified, and no fix was implemented. Nothing
  was merged or pushed. M6 was not implemented.

## 1. What was added (independent of production code)

| File | Purpose |
|---|---|
| `audit_lab/tests/test_remediation_m5.py` | Expanded counterexamples for the High findings AUD-M5-01/02/05 and AUD-X-01, plus AUD-M5-03. Scores are read from the trial ledger and `assess`, never from private helpers. |
| `audit_lab/tests/test_remediation_semantics.py` | Freshness sweep (300 random vintage schedules, brute-force oracle); lot-rounding sweep (396 exact grid points, `Fraction` oracle); F9, F12–F15, F17 |
| `audit_lab/tests/test_evidence_verifiers.py` | Tamper tests: the chain verifier must detect payload edits, dropped, swapped and truncated rows, non-canonical bytes and unpaired attempts |
| `audit_lab/verify_m5_chains.py` | Independent hash-chain and anchor verifier for committed M5 trial ledgers. It reads `git show` blobs only and imports no quantlab. Checks C1–C8 are listed in the docstring |
| `audit_lab/verify_evidence.py` | Blob-level evidence preservation from a baseline commit to a new one. Ledgers may only grow by appending; `--moved` handles archived ledgers |
| `audit_lab/mutation_remediation.py` | Applies 8 mutants to an extracted subject and checks the targeted tests fail, then pass when restored |
| `audit_lab/bench_unoffered.py` | Exploratory benchmark with targets that are not offered as terminals (H1, H5, H2) |
| `audit_lab/design_calcs.py`, `audit_lab/report_semantics.py` | Power and operating-characteristic tables; sweep case mix and mismatch listing |
| `docs/independent_review/RESEARCH_PREP_REFINEMENT.md` | Refines M6 and the False Alpha Challenge, including a **correction** of the challenge's replication count |

### Strict xfails (12) and what remediation must do

Each test fails today on its intended assertion; I checked this with `--runxfail`. A fix makes
it XPASS, and the strict mark turns the run red. That is the signal to convert it to a plain
test after review.

| Finding | Test | Corrected behaviour required |
|---|---|---|
| AUD-M5-01 | `test_oracle_m5_discovery::test_m5_score_is_permutation_invariant` (original) | the score does not change when instruments 0 and 1 are swapped |
| AUD-M5-01 | `test_m501_score_invariant_under_all_24_instrument_permutations` | one value across all 24 orders |
| AUD-M5-01 | `test_m501_score_matches_a_documented_panel_aggregation` | equals pooled, mean time-series or mean cross-sectional IC (today: −0.0047 vs pooled 0.474) |
| AUD-M5-01/03 | `test_m501_panel_coverage_counts_all_instruments` | an invalid instrument 0 does not hide 3 valid instruments; coverage ≈ 0.75 |
| AUD-M5-02 | `test_oracle_m5_discovery::test_search_is_equivariant_to_relabelling_signals` (original) | proposals are equivariant to swapping signal names |
| AUD-M5-02 | `test_m502_search_source_is_name_blind` | no `signalN` string literal in discovery code |
| AUD-M5-05 | `test_m505_sign_reversal_never_yields_a_positive_assessment_objective` | a sign-reversed frozen candidate gets objective ≤ 0 or None (today: 0.925). *Library-level.* A fix applied only in the pilot screen leaves this xfail; it is then verified with §2 step 6 instead |
| AUD-M5-03 | `test_m503_masked_copy_cannot_outrank_its_source_on_common_rows` | a selectively invalid copy cannot outrank its identical source (today: 0.611 vs 0.127) |
| AUD-M2-01 | `test_oracle_m2_temporal::test_missing_latest_return_is_rejected_or_flagged` (original) | a stale window raises `Unavailable` |
| AUD-M2-01 | `test_freshness_no_stale_window_is_returned_unflagged` | no stale window is returned (today: 136 of 300 sweep cases) |
| AUD-M3-01 | `test_oracle_m3_execution::test_f08_lot_rounding_reaches_exact_grid_target` (original) | 29 shares |
| AUD-M3-01 | `test_lot_rounding_reaches_every_exact_grid_target` | 0 of 396 grid points short (today: 6, each exactly one lot) |

**Guards that must keep passing after any fix.** They detect new defects introduced by
remediation:
- `test_m501_guard_replicating_every_instrument_leaves_score_unchanged` (aggregation
  weighting);
- `test_lot_rounding_guard_never_overbuys_and_never_overdraws` (a rounding fix must not
  overshoot);
- `test_freshness_sweep_matches_brute_force_and_reports_true_observation` (any value
  returned must be oracle-exact with a truthful observation, and rejections must be
  justified);
- `test_x01_*` (both must keep holding: the counterexample is a property of the DGP);
- all original non-xfail tests.

**AUD-X-01 has no strict xfail yet.** There is no interface that binds a hypothesis to an
execution delay, so I cannot write an implementation-independent corrected-behaviour test.
- The counterexample is fixed and must be preserved: anti-persistent signal, φ = −0.8. M5 at
  h = 1 reports IC ≈ +0.1, while the executable delay-1 IC is ≈ −0.08, and in M3 the
  delay-0 P&L is positive while the delay-1 P&L is negative.
- When Codex adds the binding, write the replacement test: for a hypothesis bound to
  delay d, the reported IC must equal the oracle corr(s_t, r_{t+1+d}) within 4/√T on this
  DGP.

### Interface-change policy

`_evidence` in the new M5 tests raises `InterfaceChangedError` ("INTERFACE CHANGED") if:
- proposals and outcomes are no longer paired by `generation`;
- outcomes lack `status`;
- evidence lacks `pearson`.

The original tests use `_score` directly and will error if its signature changes. In either
case:
- keep the original test file unchanged;
- add a replacement test that reproduces the *same* counterexample data through the new
  interface;
- record the mapping in this handoff.

Never weaken an assertion without a written mathematical reason.

## 2. Re-audit protocol (run when Codex provides a committed remediation SHA)

```
# from C:\Projects\QuantLab-Audit (or a clean clone of audit/claude-remediation)
python audit_lab/run_subject.py results/audit/windows_remediation_<SHA>.txt <SHA>   # 1 full suite
python scripts/m3_wsl_run.py results/audit/linux_remediation_<SHA>.txt <AUDIT_SHA> -- python audit_lab/run_subject.py results/audit/linux_suite_on_<SHA>.txt <SHA>   # 2 Linux
python audit_lab/verify_evidence.py 013b0e7 <SHA>                                    # 3 evidence
python audit_lab/verify_evidence.py 8e5a451 <SHA> --moved experiments/ledger.jsonl=experiments/claude_m3/ledger-at-8e5a451.jsonl
python audit_lab/verify_m5_chains.py <SHA>                                           # 4 M5 chains
python audit_lab/mutation_remediation.py results/audit/mutation_<SHA>.txt <SHA>      # 5 tests can fail
python audit_lab/analysis_m5_signflip.py <new M5 run dir extracted from <SHA>>       # 6 directional claims
```

For step 2, the WSL wrapper replaces only a bare `python` argument, and its stdout file holds
the result line. Use a relative inner OUTFILE such as `results/audit/inner.txt`, not `/tmp/...`:
Git Bash rewrites `/tmp` into a Windows path, as happened in this session's run. The inner
header then landed in a stray directory inside the disposable clone.

Then:
7. Confirm that each strict xfail in §1 XPASSes and that every guard still passes. Investigate
   each XPASS for *why*: a test that passes because a code path disappeared is not a fix.
8. Diff `docs/` and the M5/M3 audit documents between `013b0e7` and `<SHA>`. Check each
   changed scientific claim against a run id. "63/64" must be re-stated as ranking an offered
   terminal unless a new experiment says otherwise.
9. Confirm the old M5 run directories are byte-identical (step 3) and that corrected analyses
   are **new** run ids.
10. Report observed results only. Any step not run is "NOT EXECUTED".

## 3. Results recorded this session (subject `013b0e7`)

| Command | Result line | File |
|---|---|---|
| `python audit_lab/run_subject.py … 013b0e7` (suite dirty; header records it) | `114 passed, 12 xfailed in 32.49s` | `results/audit/windows_expanded_suite_013b0e7.txt` |
| WSL clean clone of `bdd18bf`: `python audit_lab/run_subject.py … 013b0e7` | `CLONE_HEAD bdd18bf5…`; `114 passed, 12 xfailed in 9.69s` | `results/audit/linux_expanded_suite_bdd18bf_on_013b0e7.txt` |
| `python audit_lab/verify_m5_chains.py 013b0e7` | 2 runs × 96 trials × 7,680 events, `problems=0`, `RESULT PASS` | `m5_chain_verification_013b0e7.txt` |
| `python audit_lab/verify_m5_chains.py 29787c5` | `RESULT PASS` (console only, not saved) | — |
| `verify_evidence.py` from c158af4, e5f7866, 0986e77, 29787c5, 8e5a451 (`--moved`) to 013b0e7 | `RESULT PASS` ×5 | `evidence_preservation_checkpoints_to_013b0e7.txt` |
| `python audit_lab/mutation_remediation.py … 013b0e7` | `RESULT killed 8/8` | `windows_mutation_remediation_013b0e7.txt` |
| `python audit_lab/report_semantics.py <013b0e7 src>` | freshness `{'ok': 129, 'stale_returned': 136, 'stale_rejected': 0, 'unavailable_ok': 35}`; lot `396` points, `6` mismatches | `semantics_sweep_counts_013b0e7.txt` |
| `python audit_lab/bench_unoffered.py … 6` | see RESEARCH_PREP_REFINEMENT §7 | `bench_unoffered_013b0e7_seeds6.txt` |
| `python audit_lab/design_calcs.py …` | power and OC tables | `design_calcs_power_and_oc.txt` |

Two of my own tooling errors are kept, not hidden:
- The **first mutation run** reported `killed 6/7`. The mutant "ignore availability" survived
  the freshness sweep. Cause: M2 has a second availability check (defence in depth), so the
  only visible effect is that stale windows become rejected, which the sweep deliberately
  tolerates. I retargeted that mutant to the "stale windows returned today" test and added a
  boundary mutant (`<=` → `<`). The rerun gave 8/8. The first output file was overwritten
  before commit, and this paragraph is its record.
- `semantics_sweep_counts_013b0e7_attempt1_wrong_import.txt` is a failed attempt: the wrong
  `quantlab` was imported because of path-separator handling.

## 4. New observations (no severity changes to the original findings)

* **AUD-M5-03 is exploitable.** A copy of a signal made invalid on unfavourable but causally
  known regime rows scores objective 0.611, against 0.127 for the identical signal, because
  each is scored on its own rows.
* **AUD-M5-05 also occurs on pure noise at small n.** In an interface probe (100 periods,
  noise only), a frozen candidate with discovery IC −0.22 was assessed at +0.28 with a
  positive objective of 0.419. The probe output was printed to the console only, not saved.
  The planted reversal test gives objective 0.925.
* **AUD-M5-01 also costs power.** From the design calculation at ρ = 0.05, 2-year
  validation and k = 20: power is 0.046 with one instrument and 0.771 with 10 independent
  instruments.
* **AUD-M2-01 is common** in a realistic late-publication sweep: 136 of 300 cases stale. The
  reported observation timestamp was truthful in every returned case, so consumers *can*
  detect staleness; M2 does not.
* **AUD-M3-01:** 6 of 396 exact grid points lose exactly one lot. No overshoot and no
  overdraw at any point.
* **F9, F12–F15, F17 verified.**
  - F9: drift ≤ (T+1)u at T = 5000.
  - F12: periods are required.
  - F13: Sortino over all n.
  - F14: NW Bartlett weights, hand case.
  - F15: purged k-fold and walk-forward match a double-loop oracle, with embargo after the
    test fold only.
  - F17: `run_seed` is invariant to DGP and strategy order, and planted(ρ = 0) is
    bit-identical to null.
* **F18 (review, Low).** `git_state` hashes tracked and untracked non-ignored files, excluding
  `experiments/` and `results/`. Git-ignored files are neither hashed nor counted as dirty,
  so code executed from an ignored path is unpinned. Recommendation: refuse to import
  quantlab or scripts from ignored paths, or record `git status --ignored` in the manifest.
* **Unoffered discovery.** On one instrument, a 20-period mean-reversion target was never
  recovered (0/48). One latent mechanism appears as up to 4 distinct top-5 clusters.
  Exploratory, 6 seeds.

## 5. Not done

- No remediation checkpoint existed, so steps 1–10 of §2 have **not** been executed against
  any fix.
- Windows full repository test suite was not re-run this session; only the audit suite was.
- No large Monte Carlo runs: per-replication cost of the challenge is NOT MEASURED.
- F7 (delisting) remains untestable until an M2 bridge exists. F6 is out of scope.
- References were checked against bibliographic records, not full texts.
- No acceptance of anything is declared.
