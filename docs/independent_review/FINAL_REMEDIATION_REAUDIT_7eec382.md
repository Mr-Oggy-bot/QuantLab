# Final independent remediation re-audit: `integration/m2-m5` at `7eec382`

Reviewer: Claude (independent auditor), branch `audit/claude-remediation`.
Date: 2026-12-06.
Scope: the M2–M5 integration remediation of my audit findings (`c8fa3bc`, expanded at
`5fe0ac2`), including Codex's two follow-up corrections.

This report records observations. It declares no acceptance. Integrated acceptance, M6 and
promotion to `master` are owner decisions.

## 0. Summary

| Question | Answer |
|---|---|
| **A.** Does the synthetic integrated foundation pass independent local verification? | **Conditional pass.** No Critical or High finding remains open on `7eec382`. All ten priority findings are Resolved or Resolved-with-documented-policy (§3). Two Medium items need owner action before they are relied on: AUD-RA-01 (a latent stale-reference path in the M2→M5 panel bridge) and AUD-RA-02 (cited evidence is not committed). |
| **B.** Is full real-market and formal research acceptance established? | **No.** No real-market data, live vintage source, approved partition or held-out statistical discovery control exists (§8). Nothing in this re-audit bears on real-market validity. |
| M6 | **Conditional progression may be authorized by the owner**, with the external-data and real-market blockers in §8 kept open. Conditions are in §9. |

## 1. Subject, audit commit and environment

| Item | Value |
|---|---|
| Subject (audited) | `7eec382d306d531ccc4f2dc743aeddf32c5890b7`, "Finalize directional assessment receipts and scheduled market references". It is the committed HEAD of `integration/m2-m5`. Parent: `5e5b763`. |
| Both follow-ups committed? | Yes, both are in `7eec382`. `src/quantlab/discovery/search.py`: `orient_assessment` returns `objective=None`. `src/quantlab/data/features.py`: `Freshness.expected_reference`; `discovery/market.py` passes it through from `from_m2`. |
| Codex worktree | `C:\Projects\QuantLab-Integration` was dirty: 6 modified docs and untracked `experiments/remediation/`, `results/.../remediation/*`. **Not used, not modified.** Every subject check ran on a `git archive` extract or a fresh `git clone` of `7eec382`. |
| Audit commits | `8a9b096` (tests, tools and evidence) and the commit containing this report. |
| Preserved branches | `audit/claude-integration` at `c8fa3bc` and `agents/claude-m3` at `8e5a451`, both untouched. `audit/claude-remediation` has history `5fe0ac2` → `8a9b096` → this report. |
| Linux | WSL2 `Ubuntu-24.04`, kernel `6.18.58.1-microsoft-standard-WSL2`, Python 3.12.3. Pinned: numpy 2.5.5, scipy 1.18.1, pydantic 2.14.4. Full freeze in `results/audit/reaudit_7eec382/00_environment.txt`. |
| Windows | Python 3.12.10 venv `quantlab-claude-m3` (audit tooling and the Windows suite runs). |
| Limits | Threads 1 (WSL) or 2 (Windows). No sealed data. No external services. |

## 2. Commands run and results (this session)

Logs are in `results/audit/`. `reaudit_7eec382/NN_*.txt` files come from
`audit_lab/reaudit_wsl.sh 7eec382 5fe0ac2 5e5b763 …`. Each runs in a fresh clone and records
`COMMAND`, `HEAD`, `STATUS_BEFORE/AFTER` and `EXIT`.

### 2.1 Subject's own gates (WSL clean clone of `7eec382`)

| Step | Command | Result line | Exit |
|---|---|---|---|
| 20 | `python -m ruff check src tests` | `All checks passed!` | 0 |
| 21 | `python -m ruff format --check src tests` | `118 files already formatted` | 0 |
| 22 | `python -m pytest -q` | `382 passed in 29.52s` | 0 |
| 23 | `pytest audit_lab/tests` (Codex's adopted copy) | `80 passed in 1.83s` | 0 |
| 30 | `scripts/audit_remediation_mutations.py` | `AUDIT REMEDIATION MUTANTS DETECTED: 8/8` | 0 |
| 31 | `scripts/m5_mutations.py` | `M5 MUTANTS DETECTED: 12/12` | 0 |
| 32 | `scripts/m2_m5_mutations.py` | `INTEGRATION MUTANTS DETECTED: 12/12` | 0 |
| 33 | `scripts/m3_mutation_check.py` | `ALL MUTANTS DETECTED` | 0 |
| 34 | `scripts/m2_mutations.py` | `M2 MUTANTS DETECTED: 11/11` | 0 |
| 35 | `scripts/m4_mutations.py` | `M4 MUTANTS DETECTED: 11/11` | 0 |
| 36 | `scripts/mutation_check.py` (M1) | `ALL MUTANTS DETECTED` | 0 |
| 40 | `scripts/experiment_provenance.py` | `PROVENANCE INDEX VERIFIED: 5 historical ledgers, 192 chains` | 0 |
| 41 | `scripts/m2_m5_evidence.py --historical` | `HISTORICAL EVIDENCE CHECKED: 402 exact blobs, 3 matching M1 replays, 7 differing, 192 M5 chains` | **1** |
| — | same, Windows, disposable clone `scratchpad/winclone` at `7eec382` | `HISTORICAL EVIDENCE CHECKED: 402 exact blobs, 10 matching M1 replays, 0 differing, 192 M5 chains` | 0 |
| 60–63 | fresh `python3.12 -m venv`, `pip install .`, `pip check`, import every module with `PYTHONPATH` unset | `No broken requirements found.`, `71 modules imported` | 0 |

In step 41, the 7 Linux differences are all M1 runs originally generated on Windows. Only their
regenerated signal hashes differ, and the archived bytes are exact. Windows reproduces all 10.
Codex's blocker register already records this ("Bitwise M1 replay across environments"). It
predates the remediation (AUD-RA-04, §6).

The first Windows attempt (`windows_historical_evidence_7eec382_attempt1_no_git.txt`) failed
because I ran it in a `git archive` extract, which has no `.git`. That was a tooling error on
my side; the file is kept.

### 2.2 Independent suite

| Run | Where | Result line |
|---|---|---|
| Unchanged `5fe0ac2` suite on `7eec382` | Windows | `22 failed, 101 passed, 3 xfailed in 22.83s` (`windows_reaudit_suite_7eec382.txt`) |
| same | WSL clean clone of `5fe0ac2` (step 50) | `22 failed, 101 passed, 3 xfailed in 9.13s` |
| same, `--runxfail` (step 51) | WSL | `16 failed, 110 passed in 9.20s` |
| **Converted suite `8a9b096` on `7eec382`** | Windows | `131 passed, 16 xfailed in 41.95s` (`windows_converted_suite_7eec382_final.txt`) |
| **same** | WSL clean clone, `CLONE_HEAD 8a9b0962…`, 0 changed paths | `131 passed, 16 xfailed in 13.24s` (`reaudit_7eec382/80_*`) |
| same, `--runxfail` | WSL | `16 failed, 131 passed in 11.29s` (`81_*`) |
| `ruff check audit_lab`, `ruff format --check audit_lab` | WSL clone of `8a9b096` | `All checks passed!`, `23 files already formatted` |

The 22 failures of the unchanged suite were investigated individually:
- **9 strict XPASS.** The 9 original strict xfails whose defect is resolved (§3.1).
- **12 characterization tests.** These asserted the observed defect and now fail because it is
  gone. One of them, `test_m505_sign_reversed_candidate_keeps_a_high_objective`, failed with
  `TypeError: '>' not supported between 'NoneType' and 'float'`. That is an unrelated
  exception, so I did **not** count it as defect detection. Its assertion is now
  `objective is not None and objective > 0.3`, so it fails by `AssertionError`.
- **1 original guard.** `test_freshness_sweep_matches_brute_force_and_reports_true_observation`
  fails because default exact freshness now rejects 99 fresh off-close windows (AUD-RA-05).

The 3 XFAILs were the remaining original xfails. Each failed for a reason I examined:
- the panel-coverage policy (§3.1);
- the masked copy now abstaining (`None` objective);
- the sweep's degeneracy floor (`ok > 50`) tripping at `ok = 30`. That floor is a test-quality
  guard, not a subject property. It is now 20 under the default policy and 50 under the
  scheduled policy, with the reason written in the code.

In the converted suite, every xfail is `strict=True, raises=AssertionError`. Any other exception
or an unexpected pass turns the run red.

### 2.3 Mutation analysis (tests can fail)

`python audit_lab/mutation_remediation.py results/audit/windows_mutation_reaudit_7eec382_final.txt 7eec382`
→ `RESULT killed 14/14 applicable (16 defined)`, exit 0.
- Two old mutants are `NOT APPLICABLE`: `lot_overbuys_one_lot` and `m5_score_last_instrument`.
  The code they patched no longer exists.
- Replacement mutants of the remediated code are all killed:
  - `assessment_receipt_keeps_objective`
  - `assessment_direction_re_estimated`
  - `scheduled_reference_ignored`
  - `scheduled_reference_accepts_newer_close`
  - `lot_grid_uses_binary_values`
  - `panel_score_first_asset_only`
  - `feasibility_tolerance_loosened`
  - `horizon_binding_relaxed`

Earlier runs, kept as records:
- `…_attempt1_xfail_targets.txt`, `killed 11/13`. Both freshness mutants targeted tests that are
  now strict xfails. A strict xfail exits 0 whether the code is mutated or not, so these
  mutants could not be detected.
- `…_attempt2_sweep_target.txt`, `killed 12/13`. `freshness_ignores_availability` survived the
  scheduled sweep. Under fail-closed exact freshness, the defence-in-depth witness check
  rejects the window anyway.
- Running the full suite on that mutant gave 5 failures, all in the independent vintage oracle
  (`test_s01_*`, `test_s02_*`), so the mutant was retargeted to
  `test_s02_revision_is_used_only_after_it_is_available`.
- `…7eec382.txt`, `killed 13/13`, ran before the Phase 4 sweep and its mutant were added.

### 2.4 Evidence preservation and chains (WSL clean clone of `5fe0ac2`)

| Step | Command | Result |
|---|---|---|
| 52 | `audit_lab/verify_m5_chains.py 7eec382` | `RESULT PASS` (2 runs × 96 trials × 7,680 events, 0 problems) |
| 53 | `verify_evidence.py 013b0e7 7eec382` | `RESULT PASS` |
| 54 | `verify_evidence.py 5e5b763 7eec382` | `RESULT PASS` (440 files, 0 added under evidence paths) |
| 55 | `verify_evidence.py 8e5a451 7eec382 --moved experiments/ledger.jsonl=…` | `RESULT PASS` |

### 2.5 Discovery-challenge replication (WSL clean clones)

| Step | Command | Result |
|---|---|---|
| 10, 11 | `scripts/m5_discovery_challenge.py` twice at `7eec382` | runs `20261206T002845154311Z`, `20261206T002941819136Z`, exit 0 (≈56 s each) |
| 12 | `--verify` both | `M5 CHALLENGE CHAINS VERIFIED … 96` ×2; `M5 CHALLENGE REPLAY MATCHES ALL TRIAL RECEIPTS` |
| 70 | same at `5e5b763` | run `20261206T003440967369Z`, exit 0 |
| — | compare `summary` of `7eec382` run A with the `5e5b763` run | `summary equal: True` |

The follow-up changed the receipt schema but not one challenge outcome.

Committed: `challenge_subject/manifest_a.json`, `challenge_prior/manifest.json`, and
`trials_a_sha256.txt` (sha256 of the 96 trial ledgers). The 21 MB of raw ledgers are not
committed; the code and seeds regenerate them.

## 3. Finding-by-finding disposition

Priority order is as requested. "Resolved" means: the original counterexample was reproduced at
`013b0e7`, it no longer reproduces at `7eec382`, an independent replacement or regression test
passes, and a mutant shows that test can fail.

| Finding | Severity (orig.) | Disposition | Basis |
|---|---|---|---|
| **AUD-M5-01** panel score used only instrument 0 | High | **Resolved.** The complete-cohort partial-panel case is **superseded by documented architectural restriction**. | The score now equals the documented estimand: equal-weight mean of per-instrument time-series Pearson IC on a fixed finite cohort (0.43291711157798446 = reference). Invariant across all 24 instrument orders. Rotation characterization now fails. Mutant `panel_score_first_asset_only` is killed. **Policy:** a candidate missing any cohort cell abstains (`missing_on_cohort`). Coverage is 0.75 and order-invariant, and per-instrument effective counts are reported (0, 399, 399, 399). Recorded in Codex's DECISIONS. The original "3 valid instruments are scored" assertion is kept as a POLICY strict xfail. |
| **AUD-M5-05** sign-free assessment objective | High | **Resolved (library level).** | Direction is frozen at discovery (`Score.direction`). The assessment receipt carries `objective=None` and a directional status. A 4-way table (pre ± × post ±) gives positive, negative and two `sign_instability` cases, and anything below the floor is `inconclusive` for either sign. The receipt has no ranking objective. Mutants `assessment_direction_re_estimated` and `assessment_receipt_keeps_objective` are killed. The planted reversal (old objective 0.925) is now `sign_instability`. |
| **AUD-M5-02** name-dependent search (`signal0` gate) | High | **Resolved.** | No `signalN` literal in the discovery source. Proposals are equivariant to relabelling. The hand-built-gate characterization now fails. Claim limitation in §5: challenge targets are grammar-reachable compositions, not novel structure. |
| **AUD-X-01** discovery horizon not bound to execution delay | High | **Resolved.** | `require_execution_horizon` accepts only `timing == "close"` and `h == delay + 1`, and rejects `next_open`. On the anti-persistent DGP (ρ = 0.1, φ = −0.8, T = 20 000), the bound-horizon IC equals the oracle ρφ^d within 4/√T for d = 0, 1, 2. Mutant `horizon_binding_relaxed` is killed. |
| **AUD-M5-03** selective invalidity outranks the identical signal | Medium | **Resolved**, with the partial-panel case **superseded by policy** (same restriction as M5-01). | Fixed-cohort scoring: the masked copy abstains and cannot outrank its source (old 0.611 vs 0.127). Rewritten assertion: "source is ranked; masked objective is None or ≤ source". The characterization `selective_invalidity_outranks` now fails. |
| **AUD-X-03** gross vs net comparison mixed | Medium | **Resolved as reporting separation.** | Matched gross and net comparisons are reported separately in the subject's integration tests (step 22 passes). I added no new independent test this phase. Economic inference remains out of scope. |
| **AUD-M2-01** stale return window returned without a flag | High | **Resolved (fail-closed), with an availability cost (AUD-RA-05).** | Default policy: `stale_returned` went from 136/300 at `013b0e7` to 0. Scheduled policy: 0 stale returned and 0 fresh rejected. Original test `test_missing_latest_return_is_rejected_or_flagged` passes. Mutants `scheduled_reference_ignored`, `freshness_strict_availability_boundary` and `freshness_ignores_availability` are killed. |
| **AUD-M3-01** lot rounding loses a lot on float grid points | Medium | **Resolved.** | 0 of 396 exact grid points mismatched (6 at `013b0e7`). No overdraw on 300 random binary-float NAVs. Guard: never overbuys. Mutant `lot_grid_uses_binary_values` is killed. |
| **AUD-X-02** allocation feasibility tolerance | Medium | **Resolved.** | Solver residuals ≤ 1e-9 are repaired on one coordinate, and the repair magnitude is audited. Excesses of 2e-9, 1e-6 and 1e-3 are rejected. Repair is equivariant to instrument order. Mutant `feasibility_tolerance_loosened` is killed. |
| **AUD-INT-01** shared root ledger / chain integrity | Medium | **Resolved.** | Per-run chains (step 52 PASS, independent verifier that imports no quantlab). Root ledger preserved (steps 53–55 PASS). |
| AUD-M4-01 | — | Resolved | Subject tests and M4 mutants 11/11 pass. No new independent test this phase. |
| AUD-M4-02 | — | **Partially resolved** | A legacy values-only wrapper remains. |
| F18 (runner hashes exclude git-ignored code) | Low | **Unresolved** | No change observed. Still a review item. |

### 3.1 The 12 original strict xfails

| # | Original test | Now | Correspondence |
|---|---|---|---|
| 1 | `test_oracle_m5_discovery::test_m5_score_is_permutation_invariant` | regression (passes) | unchanged assertion |
| 2 | `test_m501_score_invariant_under_all_24_instrument_permutations` | regression | unchanged |
| 3 | `test_m501_score_matches_a_documented_panel_aggregation` | regression | unchanged; matches mean time-series IC |
| 4 | `test_m501_panel_coverage_counts_all_instruments` | **strict xfail (POLICY)** | Original assertion kept. Replacement: `test_reaudit_7eec382::test_m501_coverage_and_abstention_are_order_invariant`, same data, documented abstention contract |
| 5 | `test_oracle_m5_discovery::test_search_is_equivariant_to_relabelling_signals` | regression | unchanged |
| 6 | `test_m502_search_source_is_name_blind` | regression | unchanged |
| 7 | `test_m505_sign_reversal_never_yields_a_positive_assessment_objective` | regression | Unchanged. It passes because `objective` is `None`, and removing a field is not a fix by itself. The directional semantics are therefore verified separately by `test_m505_frozen_direction_and_status` (4 cases) and `…below_floor_is_inconclusive…` |
| 8 | `test_m503_masked_copy_cannot_outrank_its_source_on_common_rows` | regression, rewritten | The original compared two numeric objectives. Under abstention the masked objective is `None`. The new assertion "source ranked; masked is `None` or ≤ source" is the same order relation, with abstention counted as not outranking. Justification is in the docstring. |
| 9 | `test_oracle_m2_temporal::test_missing_latest_return_is_rejected_or_flagged` | regression | unchanged |
| 10 | `test_freshness_no_stale_window_is_returned_unflagged` | regression | unchanged; degeneracy floor made policy-specific (above) |
| 11 | `test_oracle_m3_execution::test_f08_lot_rounding_reaches_exact_grid_target` | regression | unchanged |
| 12 | `test_lot_rounding_reaches_every_exact_grid_target` | regression | unchanged |

The 16 xfails in the converted suite:
- 12 characterization tests (observed defects, which must keep failing);
- 1 POLICY test (#4);
- 1 CONTRACT test (the original freshness guard, AUD-RA-05; replaced by
  `test_freshness_scheduled_reference_sweep_is_exact_safe_and_live`);
- 2 new-finding tests (AUD-RA-01 and AUD-RA-03).

## 4. The two follow-up corrections (Phase 4)

**Ranking objective removed from assessment receipts.**
- `orient_assessment` returns `replace(score, objective=None, direction=…, oriented_pearson=…, directional_status=…)`.
- The direction comes from `candidate.score.direction`, which is frozen at discovery. It is not
  re-estimated on assessment data; mutant `assessment_direction_re_estimated` is killed.
- `assess` rejects data with the same identity as the discovery sample.
- Integrity: the challenge receipt chains verify, and a fresh replay matches every receipt. The
  `5e5b763` → `7eec382` script change only switches the alignment guard from
  `objective is not None` to `status == "scored"`. The summaries are identical.
- **Leakage gap (AUD-RA-03, Low).** The identity check does not stop `assess(..., start=0)` on a
  *superset* dataset that contains the discovery rows. `test_ra03_assessment_window_may_overlap_the_discovery_prefix`
  observes this. The challenge runner itself uses a separate second sample, so registered
  results are unaffected. A strict xfail asks for rejection.

**Explicit expected market references for off-close decisions.**
- Semantics, read from source and confirmed by test: with `Freshness("exact", expected_reference=R)`
  a window is returned only if R is the **newest** observation published by the decision D.
  Otherwise M2 fails closed.
- Safety sweep `test_scheduled_reference_never_returns_unpublished_or_future_information`:
  - every (D, R) pair on an hourly grid over 5 days, R including a non-observation instant and
    a future close, with a late-published final close;
  - brute-force oracle;
  - result: no value is ever returned with an unpublished row, a future reference, an older
    window, or a value different from the oracle product (passes on Windows and Linux).
  - Mutant `scheduled_reference_accepts_newer_close` (`!=` → `<`) is killed.
- **Economically impossible execution:** not reachable through the integration path.
  `require_execution_horizon` accepts only `timing == "close"` with `h = delay + 1`, and
  rejects `next_open`. Off-close references therefore affect *feature availability* only. They
  cannot move an execution price earlier than the information.
- **AUD-RA-01 (Medium, latent).**
  - `MarketData.from_m2` applies one declared `expected_reference` to every origin of a
    multi-date panel. On a 5-day fixture with closes 11–15 and reference day 1, every origin
    receives close 11 (`test_ra01_fixed_reference_repeats_one_close_across_origins`).
  - This is lookahead-safe but silently stale, which is exactly the failure class of AUD-M2-01.
  - No in-repo caller builds a multi-date panel this way today.
  - Required: reject a fixed reference on multi-origin panels, or take a per-origin schedule.
    The strict xfail `test_ra01_multi_date_panel_rejects_or_uses_per_origin_references` turns
    red when either is implemented.

## 5. Scientific claims of the discovery challenge (Phase 5)

All numbers below are from my replicated run `20261206T002845154311Z`, which is identical in
summary to `20261206T003440967369Z` at `5e5b763`. Six seeds per case and arm.

| Case | Grammar: paths with recovery | Terminal baseline |
|---|---|---|
| interaction | 6/6 | 0/6 |
| nonlinear | 6/6 | 0/6 |
| regime | 6/6 | 0/6 |
| redundant | 6/6 (15 distinct families) | 6/6 (18) |
| persistent | 1/6 | 0/6 |
| null | 0 recoveries; 1 false lead | 0; 1 false lead |
| unstable | 0; 5 `sign_instability` | 0; 1 |
| unsupported | 0; 6 paths without a directional lead | 0; 5 |

| Requested check | Finding |
|---|---|
| Targets really unoffered? | **As terminals, yes; as structure, no.** The 5 offered columns are permuted by `SeedSequence([seed, case, 2])`. The targets (`mul(x,z)`, `mul(x,x)`, `where(gt(p,0),x,neg x)`, `lag(x,4)`) are not offered columns. They are depth-2 compositions of the grammar's own operators over offered columns. The challenge shows the search can *compose* registered operators. It does not show recovery of structure outside the grammar. |
| Ground truth inaccessible? | Yes. The oracle driver is used only by the scorer, after the shortlist and the frozen direction are recorded. No discovery code path receives it. In all 96 replicated trial ledgers, every `scorer_classification` event comes after `search_finished` and after the candidate's `assessment_finished` (checked by script on the offloaded ledgers). Related: the subject's M2–M5 mutant `sealed_discovery_boundary` was DETECTED. |
| Comparable budgets and opportunities? | **No.** Both arms share the registered caps (144 attempts, 2.5 M work), but the terminal baseline exhausts its space: 6 proposals per path and 13 824 work units against 921 600 for the grammar. It **cannot represent** any target. The comparison measures expressiveness, not search efficiency under equal effort. |
| Recovery criteria preregistered? | The criteria are fixed in `campaigns/m5_discovery_challenge_v1/prereg.toml` (`minimum_directional_ic` 0.08, `minimum_oracle_alignment` 0.80), and every manifest binds `registration_sha256`. **But git cannot establish temporal order.** The preregistration, generator, runner and published results arrived in the same commit `5e5b763`, and Codex's run directories are uncommitted (AUD-RA-02). Whether the criteria were fixed before results were seen depends on Codex's account. |
| Candidate families fully recorded? | Yes for the replicated runs. Every proposal, outcome, selection and scorer event is in hash-chained per-trial ledgers. The chains verify and the replay matches all receipts. Distinct-family counts per case are in the manifest. |
| Small sample respected? | n = 6 per cell. A 6/6 result has a one-sided Clopper–Pearson 95% lower bound of 0.61 for the per-path success probability *on this DGP*. Signal strength is unrealistically high: the population IC of a unit-variance driver at amplitude 0.55 is a/√(1+a²) = **0.4819**, against real-market ICs that are typically about 0.01–0.05. The targets are found early (first proposed at generations 7–19) and rank 1st (or 2nd for regime). The persistent target `lag(x,4)` was **never proposed** in 5 of 6 seeds before the budget ran out. In seed 720404 it was proposed at generation 80 and ranked 1st (`challenge_case_analysis.txt`). |

**Claim limitation.** These are six successful paths per case on strong, grammar-reachable
synthetic targets. They are not general evidence of discovery capability, and they say nothing
about weak signals, structure outside the grammar, or real markets. The null and unstable cases
behave as the registered rules intend, again at n = 6.

## 6. New and carried findings

| ID | Severity | Status | Description |
|---|---|---|---|
| **AUD-RA-01** | Medium | Open (latent) | A single `expected_reference` on a multi-date `from_m2` panel repeats one close at every origin (§4). |
| **AUD-RA-02** | Medium (provenance) | Open | `docs/INTEGRATION_AUDIT_REMEDIATION.md` at `7eec382` cites challenge and integration evidence that exists only as untracked files in Codex's worktree: `experiments/remediation/…`, `results/.../remediation/{committed,expanded_audit,expanded_followup,followup_overlay,closure_checks}/`. I verified the reported numbers by independent replication (§2.5), not from those files. Before any acceptance record cites them, they must be committed. Their absence also prevents establishing that the preregistration preceded the run. |
| **AUD-RA-03** | Low | Open | `assess` checks only dataset identity. An overlapping superset window is accepted (§4). |
| AUD-RA-04 | Low | Pre-existing, already registered | Linux replay of 7 Windows-generated M1 runs differs in signal hashes (§2.1). Not caused by the remediation. |
| **AUD-RA-05** | Low / contract | Documented trade-off | Default exact freshness rejects fresh off-close decisions: 99 rejections in the default sweep, `ok` 30 vs 120 under a declared schedule. It fails closed, so it costs availability but is not a correctness defect. Callers must declare schedules. |
| F18 | Low | Open | Git-ignored code is not covered by the runner's source hash. |

**Cross-component check.** No new cross-component defect was found beyond AUD-RA-01. What was
exercised:
- the M2→M5 bridge (`from_m2` with declared references);
- the M5→M3 horizon binding (`require_execution_horizon` plus the IC oracle; M3 P&L was **not**
  re-run for X-01 this phase);
- M3 lot sizing on binary NAVs (no overdraw);
- the receipt chain through replay.

Feasibility repair (X-02) was tested on `validate_allocation` alone, **not** through M3
accounting.

Codex's `7eec382` additions to its own copy of `audit_lab` are 2 new tests. No existing
assertion was weakened (`git diff 5e5b763 7eec382 -- audit_lab/tests`).

## 7. Not executed

- The subject's full `pytest` on Windows. It ran only on Linux (step 22).
- Any real-market, live-vintage (ALFRED) or sealed-partition check. These are not authorized
  and the data does not exist.
- Large Monte Carlo characterization of the challenge (power beyond n = 6). NOT EXECUTED.
- Independent re-derivation of AUD-M4-01/02 and AUD-X-03 beyond the subject's tests and mutants.
- Codex's uncommitted evidence files were not read as evidence (AUD-RA-02).
- Remote CI: none exists. Human review: pending.

## 8. External-data and real-market blockers (unchanged by this re-audit)

These come from Codex's committed `docs/INTEGRATION_BLOCKER_REGISTER.md`, and I agree they
remain open:
- live ALFRED vintage acquisition and terms;
- owner-approved real-market scope, licensed source and partition boundaries committed before
  real returns are inspected;
- an execution contract outside the supported synthetic panel (delisting F7, corporate actions,
  universes);
- held-out statistical discovery control. M5 output is descriptive; M1.6 naive stress
  inference and M4 dependent-null DM calibration remain failed;
- the Phantom Alpha scope (a single synthetic configuration);
- the Windows oracle environment;
- bitwise M1 replay across environments;
- human review and remote CI.

## 9. Recommendation

1. **Decision A (synthetic local foundation): conditional pass.**
   - No Critical or High findings remain on `7eec382`.
   - All ten priority findings are Resolved, or Resolved with a documented fixed-cohort
     restriction.
   - The tests behind this are independent and mutation-checked, on Windows and on a Linux
     clean clone.
   - Conditions:
     - **AUD-RA-01** must be fixed, or `from_m2` restricted to single-origin use, before any
       M2-sourced multi-date panel feeds M5 or M6.
     - **AUD-RA-02**: the cited remediation evidence must be committed, or the citations
       replaced by committed run ids, before an acceptance record relies on them.
2. **Decision B (real-market and formal research acceptance): not established.** Every §8
   blocker stands.
3. **M6:** the remaining open supported-scope items are Medium and Low and are bounded above.
   On that basis, **conditional progression to M6 may be authorized by the owner**. Conditions:
   - M6 starts from `7eec382` or a successor that closes AUD-RA-01;
   - every §8 blocker stays explicitly open;
   - M6 claims are limited to synthetic DGPs under preregistration;
   - the §5 limitation is carried forward: the challenge shows composition of grammar
     operators on strong signals, at n = 6.

   I have not started M6 and have not declared acceptance.

## 10. Reproduce

```
# Windows, from a clone of audit/claude-remediation at 8a9b096 or later
python audit_lab/run_subject.py OUT.txt 7eec382
python audit_lab/mutation_remediation.py OUT_MUT.txt 7eec382
# WSL2 (Ubuntu-24.04)
bash audit_lab/reaudit_wsl.sh 7eec382 <audit sha> 5e5b763 <outdir>
bash audit_lab/reaudit_converted_wsl.sh <audit sha> 7eec382 <outdir>
PYTHONPATH=<7eec382 src> python audit_lab/analysis_challenge_cases.py <trials dir>
```
