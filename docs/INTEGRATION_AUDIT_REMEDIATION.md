# Independent integration audit remediation

Independent audit `c8fa3bc` reviewed the source merge `013b0e7`. The original
suite reproduced `4 failed, 72 passed in 2.30s` when run with `--runxfail`.
The recorded command and four assertion failures are preserved.
[Original-checkpoint reproduction](../results/integration/m2_m5/audit-original-013b0e7.txt)

The separate prior working-tree bridge partially covered the feasibility and
ledger findings. Its discovery cohort still scored a single instrument and
declared a next-open fill against a close-to-close label. This remediation
applies to the working tree and the owner-authorized new analysis checkpoint.
The original audit branch and experimental history remain intact.

The correction checkpoint for every row below is `5e5b763`. Original
counterexamples come from `c8fa3bc` and the executed `013b0e7` reproduction.

| Finding | Counterexample and cause | Correction and verification | Remaining scope |
|---|---|---|---|
| AUD-M5-01 | Swapping a predictive asset into column zero changed IC. Scoring ignored all other assets. | Equal-asset time-series estimand with distinct cross-sectional and pooled summaries. Original permutation assertion, independent Pearson oracle and opposed-sign/constant examples. | No pooled independence assumption or panel significance. |
| AUD-M5-02 | The historical planted terminal was already offered and the volatility gate was named for `signal0`. | Anonymous feature ordering and generic interaction and conditional forms. Original inverse-relabel assertion and new grammar-vs-terminal challenge. | Generic search can miss an eligible mechanism. |
| AUD-M5-03 | An otherwise identical masked expression omitted leading observations. | Candidate-independent cohort, explicit warmup, per-asset missingness, and abstention for holes. Independent masked counterexample. | The policy can discard incomplete expressions. |
| AUD-M5-04 | Repeated sign or scale variants inflated reported family counts. | New benchmark retains raw trials and reports distinct seed/structural family counts. Historical counts preserved. | Alias counts carry no estimate of an effective independent hypothesis count. |
| AUD-M5-05 | All six historical null threshold crossings reversed sign. Absolute assessment discarded orientation. | Frozen discovery sign; independent assessment labels both directions, reversals and inconclusive scores. Reversal mutation and signed analytic tests. | Threshold outcomes are descriptive. |
| AUD-X-01 | Horizon-one predictive return was already over at the delayed fill. | Explicit close-to-close interval contract, label start/end, submission clock and rejection of mismatched or unsupported openings. Independent horizon and delayed-fill example. | Same-close economics is idealized; open-to-close labels are outside the adapter. |
| AUD-X-02 | M4 and M3 accepted different solver residuals. | Retain the earlier audited single-coordinate feasibility repair and hard cash/box checks. Boundary and silent-normalization mutant remain active. | Long-only, unleveraged contract. |
| AUD-X-03 | A descriptive IC ignored turnover, fees, and partly realized intervals. | Classify marginal and incremental statistical scores separately. Paired M3 accounting for delayed-fill gross and net outcomes with declared costs. | Synthetic cash benchmark and declared fill assumptions. |
| AUD-M2-01 | A window silently ended at the previous close when the latest observation was late. | Exact market reference by default, source-specific carry windows when declared, and witnessed reference/availability checks. Original stale rejection plus explicit carry test. | No universal macro freshness bound. |
| AUD-M3-01 | An exact decimal 29-lot decision floored to 28 under binary sizing. | Rational sizing on the declared decimal grid for lot orders. Original grid assertion and adjacent input tests. | Fractional orders retain floating arithmetic; venue lot precision remains an input contract. |
| AUD-M4-01 | A vacuous validation call used a label's own availability as cutoff. | Remove the redundant call. The actual fit-cutoff filter remains and matches the original independent training-pair oracle. | Calibration limitations carry forward. |
| AUD-M4-02 | Values-only momentum could be joined one or more periods early. | Add an indexed entry point and retain the original values wrapper. | Existing callers must adopt indexed joins when matching returns. |
| AUD-INT-01 | Future M3 events were routed to the shared root despite a separate historical snapshot. | Publish a per-run chain with its own manifest anchor. The read-only provenance index verifies all original sources and M5 chains. | Original ledgers keep their historical schemas. |
| AUD-INT-02 | Source merge lacked integrated adapters. | Earlier working-tree bridges now enter the pinned remediation source, with independent and cross-component regressions. | Formal acceptance and real-market scope remain open. |

The maintained audit tests were imported from `c8fa3bc`. The original four xfail
assertions were retained and their marks removed. The older characterization
checks now exercise explicit carry, the decimal lot grid, the defined asset
estimand and generic gates, and candidate completeness. The original
characterizations remain available at `c8fa3bc`. The first focused remediation
run returned `2 failed, 145 passed in 28.06s`: two additional project tests
expected the earlier mixed-reference diagnostics. The revised tests exercise both
the freshness and mixed-reference rejection branches.

The repeated focused run returned `147 passed in 14.99s`. `python
scripts/audit_remediation_mutations.py` returned `AUDIT REMEDIATION MUTANTS
DETECTED: 8/8`. [Focused run logs](../results/integration/m2_m5/remediation/preflight/)

Formal M2–M5 acceptance remains open. Re-audit the pinned checkpoint using
[the handoff](../coordination/CODEX_REMEDIATION_HANDOFF.md).

## Clean-clone verification of `5e5b763`

| Command | Recorded result |
|---|---|
| `python -m ruff check src tests` | `All checks passed!` |
| `python -m ruff format --check src tests` | `118 files already formatted` |
| `python -m pytest` | `381 passed in 29.28s`, maximum RSS `284828 KiB` |
| `python -m pytest -q audit_lab/tests` | `78 passed in 2.14s` |
| `python -m pytest -q tests/test_garch_market.py tests/test_m4_arch.py tests/backtest/test_metrics.py::test_newey_west_matches_statsmodels` | `17 passed in 4.07s` |
| `python scripts/audit_remediation_mutations.py` | `AUDIT REMEDIATION MUTANTS DETECTED: 8/8` |
| `python scripts/experiment_provenance.py` | `PROVENANCE INDEX VERIFIED: 5 historical ledgers, 192 chains` |
| `python scripts/m2_m5_evidence.py --historical` | `402 exact blobs, 3 matching M1 replays, 7 differing, 192 M5 chains`; exit `1` for the same regenerated hash differences present at `c158af4`. |

[Clean-clone command logs](../results/integration/m2_m5/remediation/committed/)

The pinned M1, M2, M3 and M4 mutation runs returned `ALL MUTANTS DETECTED`,
`M2 MUTANTS DETECTED: 11/11`, `ALL MUTANTS DETECTED`, and `M4 MUTANTS DETECTED:
11/11`, respectively. The prior cross-component command returned `INTEGRATION
MUTANTS DETECTED: 12/12`. The original M5 command returned `M5 MUTANTS DETECTED:
11/12`. Its stale-reference mutant bypassed the exact lookup but left the new
freshness check intact. The strengthened injection bypasses both guards and
reruns the same unchanged regression; `python scripts/m5_mutations.py` then
returned `M5 MUTANTS DETECTED: 12/12`. Both results are retained.
[Original M5 mutation run](../results/integration/m2_m5/remediation/committed/mutation_m5.txt),
[Strengthened mutation run](../results/integration/m2_m5/remediation/committed/mutation_m5_strengthened.txt)

The package wheel built and installed in a fresh WSL2 venv. `python -m pip
check` returned `No broken requirements found.`, and the installed imports ran.
`python scripts/m3_phantom_alpha.py --replications 2 --tag remediation_ledger`
created smoke run `20261205T235605103750Z_m3_phantom_alpha_pilot_v2_smoke_remediation_ledger`.
Its independent event-chain read verified both events, and the root ledger
digest was identical before and after execution. The smoke classifications
remain inconclusive under the historical protocol.
[Build and forward-ledger logs](../results/integration/m2_m5/remediation/closure_checks/)

### Integrated execution campaign

`python scripts/m2_m5_campaign.py <output>` recorded
`20261205T234709915746Z_m2_m5_integration_v1`. Nine cases completed and the
missing-price case produced its expected refusal. The separate replay ran as
`20261205T234710029940Z_m2_m5_integration_v1`. This protocol was pinned with a
two-session forecast endpoint and delayed closing fill before either run.

The direct predictor fixture had terminal excess return versus synthetic cash
of approximately `−4.48%` in its zero-cost counterfactual. The paired cost
fixture had approximately `−6.60%` net after recorded fees and implicit spread
costs. The pure-null fixture showed a positive single-path terminal return.
These outcomes are descriptive in their registered synthetic conditions.
[Integrated run manifest](../experiments/remediation/integration/20261205T234709915746Z_m2_m5_integration_v1/manifest.json),
[Cost fixture](../experiments/remediation/integration/20261205T234709915746Z_m2_m5_integration_v1/cases/transaction_cost_disturbance.json)

`python scripts/m2_m5_evidence.py --runs <run> <replay>` returned
`INTEGRATION REPLAY MATCHES ALL CASE HASHES`.
[Integrated chain verification](../results/integration/m2_m5/remediation/committed/integration_chains.txt)

### Preregistered discovery challenge

`python scripts/m5_discovery_challenge.py <output>` returned `M5 CHALLENGE
RECORDED` for `20261205T234709927429Z_m5_discovery_challenge_v1`, with `trials=96
failures=0`. The replay `20261205T234710013320Z_m5_discovery_challenge_v1`
returned the same trial receipt digests. Verification checked every trial chain
in both runs and returned `M5 CHALLENGE REPLAY MATCHES ALL TRIAL RECEIPTS`.

| Registered case | Grammar recovery paths | Terminal baseline recovery paths | Other registered outcome |
|---|---:|---:|---|
| Interaction | 6/6 | 0/6 | Unoffered interaction alignment recovered by the grammar. |
| Nonlinear | 6/6 | 0/6 | Unoffered quadratic alignment recovered by the grammar. |
| Redundant proxies | 6/6 | 6/6 | Grammar reported 15 declared seed/families among 18 selections. The terminal baseline reported 18 among 18. |
| Persistent | 1/6 | 0/6 | Limited recovery of the lagged driver. |
| Regime proxy | 6/6 | 0/6 | Conditional forms can use the noisy observable proxy in this design. |
| Pure null | Ineligible | Ineligible | Each arm produced one false lead. |
| Unstable effect | Ineligible | Ineligible | Five grammar and one terminal assessment reversed direction above the floor. |
| Unsupported sine | Ineligible | Ineligible | Grammar reported no directional lead on six paths; terminal baseline on five. |

Per case, the grammar used `921600` deterministic work units and the terminal
baseline used `13824`. Across the campaign, measured CPU totals from the trial
records were approximately `24.25 s` and `2.07 s`, respectively. The primary
command reported `62.00 s` wall time and `111196 KiB` maximum RSS while the
independent replay and other checks ran concurrently. The added effort and the
remaining null leads are part of the result. These are descriptive counts from
the registered synthetic paths and do not calibrate discovery error.
[Challenge run manifest](../experiments/remediation/challenge/20261205T234709927429Z_m5_discovery_challenge_v1/manifest.json),
[Challenge chain verification](../results/integration/m2_m5/remediation/committed/challenge_chains.txt)

## Expanded Claude suite and follow-up

Claude's subsequent audit branch `audit/claude-remediation` at `5fe0ac2`
supplied an expanded, independent suite and read-only evidence verifiers.
Running its unchanged `audit_lab/run_subject.py <output> 5e5b763 -- -q -rxX
--runxfail` returned `16 failed, 110 passed in 9.40s`. Some failures are original
characterizations of the old defects. Two expected-behavior differences are
intentional fixed-cohort policy: a candidate with only three complete assets
reports `0.75` coverage and abstains, and an incomplete adversarial copy has no
ranking objective. The independent tests expect those masked candidates to
retain numeric objectives. The adopted regressions preserve the data and check
the documented abstention behavior. The independent archive verifiers returned
`RESULT PASS` for the integration merge, the preserved M3 ledger and both M5
historical trial sets. [Unchanged expanded suite and archive checks](../results/integration/m2_m5/remediation/expanded_audit/)

Two findings warranted follow-up corrections. Assessments now clear the
exploratory ranking objective; the assessment returns the frozen sign,
signed IC and directional outcome. Exact market freshness now accepts an
explicit expected reference from a declared session schedule, so pre-close
decisions can use the last scheduled close without relying on the presence of
unpublished observations. With the unchanged compatible Claude assertions,
the follow-up overlay returned `29 passed, 14 deselected in 9.38s`. Applying
the explicit schedule to the independent freshness fixture reported `136`
stale rejections, `129` eligible observations, and `35` otherwise unavailable
cases. The original expanded result remains evidence; this is a documented
adaptation of its oracle input contract.
[Compatible assertions and scheduled sweep](../results/integration/m2_m5/remediation/expanded_followup/)

On the follow-up working-tree overlay, `python -m ruff check src tests` returned
`All checks passed!`, `python -m ruff format --check src tests` returned `118
files already formatted`, `python -m pytest` returned `381 passed in 29.96s`,
and `python -m pytest -q audit_lab/tests` returned `80 passed in 1.87s`.
The follow-up initially awaited commit authorization. The owner subsequently
authorized the two source repairs and directly associated changes, with Claude
review through its existing local workspace. [Follow-up full regression logs](../results/integration/m2_m5/remediation/followup_overlay/)

## Final checkpoint scope and expanded audit matrix

The final checkpoint clears the discovery-ranking objective in assessment
receipts. It retains the `objective` field with JSON `null` and keeps the
signed IC, frozen orientation and direction status. The challenge scorer now
uses assessment status to decide whether a score is available for alignment.
The scheduled-reference correction accepts a caller-declared observation time
while enforcing publication at the decision cutoff. The M2 adapter records that
reference when supplied and preserves the existing receipt shape when omitted.
The existing close-to-close return label grid still requires matching endpoints.
Neither correction changes a preregistration, scientific threshold, generator
or execution policy. The changed mutation target reinstates stale fallback by
bypassing both restored guards. Its regression assertions are unchanged.

| Finding | Original expected-failure test in `5fe0ac2` | Final behavior and comparison |
|---|---|---|
| AUD-M5-01 | `test_m5_score_is_permutation_invariant` | Scores use the equal-instrument time-series IC and remain invariant when the first two instruments are swapped. |
| AUD-M5-01 | `test_m501_score_invariant_under_all_24_instrument_permutations` | The published aggregate covers all instruments; the unchanged test checks every ordering in its four-asset fixture. |
| AUD-M5-01 | `test_m501_score_matches_a_documented_panel_aggregation` | The main score equals the equal-weight mean of defined within-asset time-series associations under the documented denominator, with pooled and cross-sectional diagnostics separate. |
| AUD-M5-01/03 | `test_m501_panel_coverage_counts_all_instruments` | The original also requires a ranked score at `0.75` coverage. The adopted counterexample verifies `0.75` coverage and effective counts `[0, 399, 399, 399]`, then abstains because one asset is missing on the fixed cohort. The original assertion and policy difference remain for Claude review. |
| AUD-M5-02 | `test_search_is_equivariant_to_relabelling_signals` | Generic proposals and input bindings are invariant under inverse relabelling in the original search fixture. |
| AUD-M5-02 | `test_m502_search_source_is_name_blind` | The unchanged static scan checks for specific `signalN` names hard-coded as string literals in discovery. |
| AUD-M5-05 | `test_m505_sign_reversal_never_yields_a_positive_assessment_objective` | `assess` carries the frozen discovery sign, records reversal, and sets the assessment objective to `None`, satisfying the original library-level assertion. |
| AUD-M5-03 | `test_m503_masked_copy_cannot_outrank_its_source_on_common_rows` | The original compares two numeric objectives. The incomplete copy abstains and has no objective, so it cannot enter the ranking. The adopted test checks abstention and equality once both candidates use the same complete support. The original assertion remains for Claude review. |
| AUD-M2-01 | `test_missing_latest_return_is_rejected_or_flagged` | An unpublished close cannot fall back to the previous day at a close-time decision. The adopted original assertion requires `Unavailable`. |
| AUD-M2-01 | `test_freshness_no_stale_window_is_returned_unflagged` | The original off-close calls omit a scheduled reference. Exact freshness defaults to the decision instant. Supplying the expected close from the fixture calendar preserves the original oracle's value, observation and stale-rejection checks. The unchanged input contract remains a documented reviewer disposition. |
| AUD-M3-01 | `test_f08_lot_rounding_reaches_exact_grid_target` | Rational lot sizing reaches the original 29-share target; the adopted test also checks adjacent float inputs. |
| AUD-M3-01 | `test_lot_rounding_reaches_every_exact_grid_target` | The unchanged independent sweep compares exact grid targets to a `Fraction` oracle. |

AUD-X-01 has counterexamples and timing guards in the handoff and no strict xfail
in the expanded suite. The remediation retains the explicit delayed-close
execution mapping and separately records the synthetic accounting outcomes.

### Observed dispositions at `7eec382d306d531ccc4f2dc743aeddf32c5890b7`

The unchanged expanded suite ran all 12 selected assertions with `--runxfail`.
It reported `3 failed, 9 passed, 114 deselected in 5.44s`. The nine passing
rows are all matrix rows except `test_m501_panel_coverage_counts_all_instruments`,
`test_m503_masked_copy_cannot_outrank_its_source_on_common_rows`, and
`test_freshness_no_stale_window_is_returned_unflagged`. These three unchanged
assertions remain open for reviewer disposition. The panel-coverage probe
requires an eligible ranking at partial coverage, the masked-copy probe tries
to compare `None` to a number, and the freshness sweep omits the expected close
for off-close decisions. No original assertion was changed or marked passing.
[Verbatim expanded assertions](../results/integration/m2_m5/remediation/final_checkpoint/expanded_original_assertions.txt)

The same clean checkpoint returned `29 passed, 14 deselected in 5.79s` for
the compatible expanded assertions and guards. With the calendar supplied
explicitly, the original freshness oracle verified `136` stale rejections,
`129` eligible observations, and `35` otherwise unavailable cases. The original
selective-missingness fixture returned `missing_on_cohort`, coverage
`0.5898632877625876`, and `1230` missing cells. Its complete candidate retained
a ranking objective. [Separate fixture checks](../results/integration/m2_m5/remediation/expanded_followup_final/)

### Clean-clone verification

| Command | Recorded result |
|---|---|
| `python -m ruff check src tests` | `All checks passed!` |
| `python -m ruff format --check src tests` | `118 files already formatted` |
| `python -m pytest` | `382 passed in 29.69s`, maximum RSS `284716 KiB` |
| `python -m pytest -q audit_lab/tests` | `80 passed in 2.07s` |
| `python -m pytest -q tests/test_garch_market.py tests/test_m4_arch.py tests/backtest/test_metrics.py::test_newey_west_matches_statsmodels` | `17 passed in 3.90s` |
| `python scripts/audit_remediation_mutations.py` | `AUDIT REMEDIATION MUTANTS DETECTED: 8/8` |
| `python scripts/m2_m5_mutations.py` | `INTEGRATION MUTANTS DETECTED: 12/12` |
| `python scripts/m5_mutations.py` | `M5 MUTANTS DETECTED: 12/12` |
| `python scripts/mutation_check.py` and `python scripts/m3_mutation_check.py` | Both returned `ALL MUTANTS DETECTED`. |
| `python scripts/m2_mutations.py` and `python scripts/m4_mutations.py` | `M2 MUTANTS DETECTED: 11/11` and `M4 MUTANTS DETECTED: 11/11`. |
| `python scripts/experiment_provenance.py` | `PROVENANCE INDEX VERIFIED: 5 historical ledgers, 192 chains` |
| `python scripts/m2_m5_evidence.py --historical` | `402 exact blobs, 3 matching M1 replays, 7 differing, 192 M5 chains`. Exit `1` records the same regenerated hash differences observed at the original M1 checkpoint. |
| Claude's `verify_evidence.py` for `013b0e7` and `8e5a451` with the M3 ledger mapping | `RESULT PASS` for both comparisons. |
| Claude's `verify_m5_chains.py` for the final commit | `RESULT PASS` for both historical runs, with `problems=0` for each. |
| Fresh wheel build and isolated `pip install <wheel>` | `Successfully built quantlab` and `Successfully installed ... quantlab-0.0.1 ...`. |
| Fresh environment `python -m pip check` and isolated import command | `No broken requirements found.` and `Final checkpoint package imports verified`. |

[Final checkpoint command logs](../results/integration/m2_m5/remediation/final_checkpoint/)

### Receipt differences and preservation

Both preregistered campaigns ran twice on `7eec382d306d531ccc4f2dc743aeddf32c5890b7`
with separate run directories. The challenge produced
`20261206T002051862894Z_m5_discovery_challenge_v1` and replay
`20261206T002052067136Z_m5_discovery_challenge_v1`. The integration campaign
produced `20261206T002051966469Z_m2_m5_integration_v1` and replay
`20261206T002052134286Z_m2_m5_integration_v1`. Within the final commit,
verification matched all trial and case receipt hashes across the paired runs.

Against `5e5b763`, the comparator found identical scientific payloads across
all `96` discovery trials and all `10` integration cases, including fitted
forecasts, allocations, timing, costs and NAV. It verified exactly `288`
formerly numeric assessment objectives now serialized as JSON `null`. The
field already existed. Its new value separates assessment from ranking, with
no change to signs, estimates, selection, recovery or false-lead outcomes.
Discovery event receipts pin the new source hash, so their chain digests and
the encompassing receipt hashes change. The off-close reference adds optional
provenance only when a reference is supplied. The preregistered close-grid runs
did not supply one and kept their previous freshness receipt shape.
[Cross-pin comparison](../results/integration/m2_m5/remediation/final_checkpoint/receipt_comparison.txt),
[Challenge replay verification](../results/integration/m2_m5/remediation/final_checkpoint/challenge_chains.txt),
[Integration replay verification](../results/integration/m2_m5/remediation/final_checkpoint/integration_chains.txt)

The Git diff across `experiments` and `campaigns` exited `0`. Separately, `cmp`
exited `0` for the before/after SHA-256 inventories of the previous local M3
smoke, challenge, integration and replay outputs. Historical preregistrations,
experiment files and raw failure evidence were preserved. Independent review
of the final pin remains the acceptance gate.
[Tracked preservation check](../results/integration/m2_m5/remediation/final_checkpoint/scope.txt),
[Local evidence preservation check](../results/integration/m2_m5/remediation/final_checkpoint/previous_local_evidence.txt)
