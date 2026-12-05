# Threat Model (threats to research validity)

"Adversaries" here are mostly unintentional: bugs, convenient shortcuts, optimistic humans,
and coding agents optimising for green tests. Status is as of M0.

| # | Threat | Mechanism | Mitigation | Status |
|---|---|---|---|---|
| T1 | Look-ahead in synthetic data | Signal built from contemporaneous/future returns | Separate RNG streams; prefix-stability property test; cross-correlogram test; mutation-tested | **Mitigated (M0)** |
| T2 | Look-ahead in real data | Joining on observation date rather than availability date; revised data | Availability timestamps; vintage data; leakage tests | Open (M2) |
| T3 | Holdout contamination | Repeated peeking; tuning on sealed data | Sealing mechanism, pre-registration, access ledger (RESEARCH_PROTOCOL §1) | Designed; open (M2/M6) |
| T4 | Data snooping / multiple testing | Uncounted trials | Append-only search ledger; ledger-derived trial counts | Designed; open (M5/M6) |
| T5 | Retrospective threshold change | Moving goalposts after seeing results | Pre-registration hashes in ledger; changes become new exploratory experiments | Designed; open |
| T6 | Survivorship bias | Universe built from today's constituents | Do not claim PIT universes; fixed ex-ante ETF lists; state residual bias | Policy set; open (M2) |
| T7 | Overlapping labels | Train/test leakage via label horizons | Purging and embargo (property-tested) | Open (M3/M6) |
| T8 | Accounting bugs | Wrong P&L timing, costs, compounding | Independent oracle implementation; closed-form cases | Open (M3) |
| T9 | Invalid statistical test | Wrong size under dependence/heavy tails | Size/power calibration on synthetic DGPs before use | Partly (M0 generator tests are calibrated); open (M6) |
| T10 | Vacuous tests | Tests that cannot fail | Mutation testing; power checks inside the suite | **Partially mitigated**: M0 mutation run found and closed one gap |
| T11 | Synthetic-to-real overreach | Treating simulator results as market facts | Charter language rules; dossier limitation sections | Policy set |
| T12 | Non-reproducibility | Unpinned code, dependency drift, BLAS/GPU nondeterminism | Manifests (config hash, env, git), golden hash, `verify` | Partly: **git commit not yet pinned** (no commit made) |
| T13 | Silent data mutation | Editing arrays/manifests after the fact | Read-only arrays; exclusive-create manifests; content hashes; `verify` detects tampering (tested) | **Mitigated (M0)** for synthetic runs |
| T14 | Agent goal-hacking | An agent loosening tolerances or thresholds to pass | AGENTS.md rules; tolerance changes require a justification comment + ADR; review of test diffs | Policy set; relies on review |
| T15 | Ground-truth leakage into inference | Inference code reads the generator's truth | Architectural rule: inference APIs never receive `ground_truth` | Rule set; enforce with an import-lint test in M5 |
| T16 | Misdefined truth | "True hypothesis" ill-defined for derived expressions/information sets | Information-set-relative truth function (MATH SPEC §7.2) | Open (M5) |
| T17 | Storage corruption | OneDrive sync conflicts on append-only files | Move the repo outside OneDrive (recommended); hashes detect corruption | Open: human decision D-003 |
| T18 | Licence violation | Using data against provider terms | Licence register with terms checked at acquisition | Open (M2) |


## M0 remediation update ? 2026-12-05

T12: local baseline commit established; schema 2 records dirty state, source
inventory, complete dependency versions, RNG and timings. Official runs reject
dirty/unavailable Git. Source digests detect changes but do not replace a source
archive or committed code; historical unpinned runs remain historical.
T17: active copy relocated outside OneDrive with full before/after hash comparison.
Original retained; only C:/Projects/QuantLab is to receive new evidence.
T18: MIT selected for original code; third-party/data terms are separately tracked;
Yahoo Finance/yfinance excluded pending verification. Bounded credential scanning
cannot establish that every possible secret is absent.


## M1.1 controls and residual threats

T1/T15: exact observable-only research contract, no oracle imports in feature
pipeline; deliberately shifted future values, exposed coefficients and oracle
state, and timestamps trigger tests. This is an API boundary, not a hostile-code
sandbox. A malicious producer can forge legitimate-shaped observable values.
T9/T10: fixed size/coverage bands, power criterion, independent scalar factor
reference and mutation logs; small-sample elevated size remains a recorded finding.
T16: information-relative truth statuses distinguish unresolved from false; return
lags inherit predictive information under persistent planted signals. Economic
truth requires rule/benchmark/cost assumptions. No ordinary-correlation causality
claim. Oracle factor recovery does not establish latent-factor identifiability.


M1.2: native-policy restriction is preserved; approved isolated Linux executes
the independent third-party oracle. Pinned versions and matched-source numerical
comparison mitigate environment substitution risks. Finite-sample arch CI
undercoverage remains a threat if these intervals are later used for research;
that use needs its own calibration and is not authorized by this generator gate.


M1.3?M1.6: latent SV state, hidden regimes, breaks and innovation components remain
behind the observable-only contract. Forward-only filtering is tested; unsupported
state-age filtering is explicitly unresolved. Biased estimates and naive inference
failures are retained separately from genuine predictive truth. Evidence Git
newline filtering is disabled to preserve raw-byte hashes. Hypothesis-query scope
and graph novelty limits are explicit; no real-data licence approval is inferred.


## Final M1 controls and residual threats ? 2026-12-06

All sequential generators now have independent-reference/calibration/mutation
receipts. Final actual regime/coefficient exfiltration mutations fail observable
predictor-invariance assertions; all 38 unique mutants are mapped in
results/m1_final/mutation_inventory.json. This is a tested software contract,
not a sandbox against arbitrary malicious code or proof of complete correctness.

Bootstrap null misuse is controlled by separate finite-source exact oracles,
owner-approved correction, independent-path uncertainty, precision caps and
semantic mutation controls. Controlled execution tests guard fill timing,
absolute-notional costs and zero orders; empirical impact remains open for M3.
T9 remains material: naive stress inference failed calibration and arch parameter
CIs undercovered. These procedures must not be promoted as calibrated research
inference. Periodic stationary-reference and unsupported filtering limitations
are explicit. Graph novelty and classification improvement remain unverified.

Raw evidence byte fidelity, original-copy comparison and manifest/ledger hash
audits executed; additive Git evidence disables newline filtering. Windows native
security restrictions remain intact; authorized pinned WSL hosts the independent
arch oracle. Remote CI, external review, broader environments, licensing/PIT data,
holdout controls and production accounting still need their own milestone evidence.

## M2 information-set threats

| Scenario | Control | Remaining exposure |
|---|---|---|
| Future return or centered rolling operator | Decision-capped data, next-period targets, nonnegative lags and trailing window operators | A bad provider timestamp can make an ineligible record appear to be historical. |
| Full-sample normalization or contaminated training labels | Strictly earlier feature-fit decisions and explicit label availability cutoff | A surrounding training workflow must also enforce interval purging and embargo where needed. |
| Revised macro series, early fill or DST error | Per-vintage clocks, exact-reference requests, missing-value refusal and named-zone offset checks | Provider dates may have coarse precision or missing historical vintages. |
| Survivorship or retrospective index membership | Known and effective membership events, including removals, contribute to the witness | Source coverage cannot be inferred from a successfully joined dataset. |
| Incorrect corporate action | Raw-bar inputs, certified action coverage, effective dates and distinct split/cash semantics | Complete action and currency metadata are required. M3 owns position and settlement accounting. |
| Cross-sectional timestamp mismatch | Shared reference timestamp and compatible units | Asynchronous markets may yield fewer eligible cross-sections. |
| Sealed replay | Separate confirmation loader, pinned registration and a claim published before the read | Filesystem access outside the confirmation workflow is an operational boundary. |
