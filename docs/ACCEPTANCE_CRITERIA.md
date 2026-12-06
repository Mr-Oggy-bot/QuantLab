# Acceptance Criteria

General rule: a criterion is met only with **execution evidence**, meaning a command, its
output and the manifest or log location. Compiling or passing unit tests is necessary but
not sufficient. Tests of statistical procedures must show both size and power.

## Global criteria (every milestone)

* G1 `ruff check` and `ruff format --check` clean.
* G2 Full test suite passes. Runtime is recorded.
* G3 Every new stochastic component has (a) determinism tests, (b) calibration tests against
  an independent oracle, and (c) at least one power/mutation check showing the tests can fail.
* G4 DECISIONS.md, KNOWN_LIMITATIONS.md and PROGRESS.md are updated.
* G5 No tolerance or threshold is loosened without a justification comment and an ADR.

The owner conditionally accepted the synthetic M2–M5 foundation on December 6,
2026, following independent re-audit `72db8ac315b4bef43c39b1e1b3180d06e35ea277`
of `7eec382d306d531ccc4f2dc743aeddf32c5890b7`. Synthetic M6 development is
authorized after the prerequisite checkpoint. Full real-market and formal
research gates remain open. See [the blocker register](INTEGRATION_BLOCKER_REGISTER.md).

## M0 — Specification and environment

| # | Criterion | Evidence required | Status |
|---|---|---|---|
| M0.1 | Package importable in a clean environment | Wheel built; fresh venv with only declared deps; `import quantlab`; CLI run + verify | **Met** (PROGRESS.md §Evidence E3) |
| M0.2 | Dependencies and supported platforms documented | README, pyproject, DECISIONS D-001/D-004 | **Met** |
| M0.3 | Initial tests pass with execution evidence | pytest output recorded | **Met** (E1) |
| M0.4 | Generators deterministic under fixed seeds | `test_determinism.py`, golden hash, `verify` | **Met** |
| M0.5 | Null generator has a clearly defined null hypothesis | MATH SPEC §2.2 + `NULL_HYPOTHESIS` in ground truth | **Met** |
| M0.6 | Planted generator has known ground truth | MATH SPEC §3.2 + tests re-deriving each quantity | **Met** |
| M0.7 | Manifests record config, seed and provenance | Manifest schema; integration tests; smoke manifests | **Met**, with caveat: git commit is `null` until the first commit (D-009) |
| M0.8 | Research questions and acceptance criteria explicit | RESEARCH_CHARTER, this file | **Met** |
| M0.9 | Limitations and unresolved maths documented | KNOWN_LIMITATIONS, MATH SPEC §7 | **Met** |

## M1 — Synthetic generators and mathematical oracles

* M1.1 Registry contains: stationary and moving block bootstrap; GARCH(1,1) (Gaussian/t);
  a log-normal stochastic-volatility process; Markov regime switching (means, vols,
  correlations, signal IC); a structural-break wrapper; a correlated-innovation predictive
  regression (Stambaugh setting); a cost/liquidity disturbance process.
* M1.2 Each generator records ground truth and documents limitations. Each is validated
  against analytic properties: stationarity conditions, unconditional variance, the ACF of
  squared returns where known, transition matrices recovered by counting on simulated
  paths, and tail index where known.
* M1.3 Bootstrap generators: validated that block resampling preserves the ACF up to block
  length and destroys it beyond (quantified), on synthetic inputs with known ACF.
* M1.4 GARCH: parameter recovery via `arch` (independent oracle) over ≥ 200 seeds. The
  coverage of 95% CIs is reported, not assumed.
* M1.5 Mutation testing repeated for each generator (≥ 2 injected bugs each, all detected).

## M2 — Point-in-time data

* Licence register with verified terms for each source used. Raw snapshots hashed.
  Availability timestamps on every field. Vintage support demonstrated on one ALFRED series.
  Leakage tests: availability-time joins fail if shifted by −1 period. Data-quality and
  missingness reports. Partition boundaries approved by a human and committed **before**
  inspecting returns.

Local M2 Track A evidence is recorded in [M2 acceptance audit](M2_ACCEPTANCE_AUDIT.md).
The milestone stays open pending an actual permitted ALFRED vintage demonstration
and owner-approved committed real-return partitions. Fixture-only verification
does not satisfy either real-data criterion.

## M3 — Accounting and backtesting

* Two independent P&L implementations agree to 1e-12 on randomized portfolios. Closed-form
  cases (constant weights, single trade, cost-only) exact. Execution-delay semantics tested.
  Purging/embargo property tests.

## M4 — Baseline models

* Volatility models forecast identical targets/horizons. Diebold–Mariano comparisons are
  documented with HAC choice. Bond analytics match closed forms to 1e-10 and numerical
  derivatives for duration/convexity. Nelson–Siegel recovers known parameters on synthetic
  curves. Portfolio optimisers are checked against analytic min-variance/MV solutions.

## M5 — DSL and search ledger

* Type system rejects invalid ops and future access (property-tested on random trees).
  Complexity measure defined. Ledger is append-only (tamper test). Sealed data unreachable
  from discovery (test). Information-set-relative truth function implemented for synthetic
  DGPs.

## M6 — Falsification and null calibration

* For each procedure: documented H0/H1/assumptions/reference distribution/failure modes;
  empirical size within MC error of nominal on ≥ 3 null DGP families, *or* documented
  over-/under-size; power curves on planted DGPs. C1 pilot executed.

## M7 — Adversarial breaker

* Recovers analytic break-even boundaries (C3 designs) within stated tolerance. Never
  proposes perturbations outside the declared constraint set (property test).

## M8 — Identifiability

* At least two observational-equivalence constructions with machine-checkable witnesses. The
  abstention rule is calibrated on C4 designs.

## M9 — Evidence graph and planner

* Evidence graph is append-only, with provenance links to manifests. Planner is compared to
  three baselines on paired seeds with CIs.

## M10 — Real-market campaigns

* Pre-registrations committed before the sealed-holdout run. Dossiers for every
  investigation, including rejected ones.

## M11 — Reproduction and audit

* A clean-machine reproduction from the README alone regenerates every reported number
  (hash match where deterministic). Independent audit checklist completed.


## M0 remediation gate ? owner authorization

Met locally: docs/M0_REMEDIATION_REPORT.md records current-session checks,
clean install, all historical smoke comparisons, immutable-history checks,
provenance extension, MIT decision, budget policy and retained-copy relocation.
CI and independent human review remain unexecuted, not claimed.


## Owner-authorized M1 execution subgates (2026-12-05)

These subgate names follow the authorization, distinct from the original
overall-M1 numbered checklist above. Never mark overall M1 complete from M1.1.

* M1.1 heterogeneous factors: met locally, docs/M1_1_ACCEPTANCE_REPORT.md and
  preserved results/m1_1 logs, calibration manifest and per-hypothesis ledger.
* M1.2 GARCH through M1.8 execution disturbances: not started at this gate.
* Overall M1 registry, independent audit and final deliverables: open.


M1.2 GARCH execution subgate: met using owner-approved WSL2, with genuinely
executed arch recursion and parameter pilot, full Linux test suite and retained
Windows failures; see M1_2_ACCEPTANCE_REPORT.md. Overall M1 and subsequent
subgates remain open. Parameter CI undercoverage is a reported oracle limitation,
not silently asserted nominal calibration.


M1.3 stochastic volatility execution subgate: met locally, supported by
M1_3_ACCEPTANCE_REPORT.md. Overall M1 and M1.4 onward remain open.


M1.4 regime-switching execution subgate: met locally,
M1_4_ACCEPTANCE_REPORT.md. Overall M1 and M1.5 onward remain open.


M1.5 structural-break execution subgate: met locally, M1_5_ACCEPTANCE_REPORT.md.
Overall M1 and M1.6 onward remain open.


M1.6 correlated-innovation generator/diagnosis subgate met locally;
M1_6_ACCEPTANCE_REPORT.md. Naive stress inference calibration explicitly failed.
M1.7 original qualitative ACF claim is under human review via M1_7_GATE_PROPOSAL.md;
no resampling results exist yet and no criterion was silently changed.


## Owner-approved M1.7 replacement (2026-12-06)

The original M1.3 qualitative ACF cutoff statement above is retained for history
but replaced for M1.7 acceptance by M1_7_GATE_PROPOSAL.md and the owner's detailed
conditions recorded in D-040. Stationary bootstrap: exact conditional circular
covariance attenuation (1-1/L)^h; classic moving blocks: separate finite-source
lag-product expectations including offset means and boundaries. Independent-path
MC uncertainty, deterministic tests and mutation evidence are mandatory. This
correction was approved before any M1.7 experiment; no other criterion changes.


M1.7 corrected execution subgate: met under explicit owner approval and all
D-040 conditions, M1_7_ACCEPTANCE_REPORT.md. Overall M1 and M1.8 remain open.


M1.8 controlled execution/cost subgate met locally, M1_8_ACCEPTANCE_REPORT.md.
All eight execution subgates now have evidence; final M1 audit remains to close.


## Final overall M1 local gate ? 2026-12-06

Met locally with execution evidence in M1_FINAL_AUDIT.md: versioned registry and
truth contracts, analytical/reference checks including squared-return ACF, genuine
arch fits over independent seeds, corrected owner-approved bootstrap expectation
checks, per-generator mutations and final full regression. The independent audit
checklist is delivered; external human review and remote CI are NOT EXECUTED.
Historical open statuses above are retained as dated gate snapshots. No other
criterion is weakened; failed inference calibration remains failed. M2 NOT STARTED.
