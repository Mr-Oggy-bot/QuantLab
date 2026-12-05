# M1 final local audit ? 2026-12-06

M0 remediation and all owner-authorized M1 execution subgates are complete locally.
M2 is NOT STARTED; its exact implementation plan is in M2_IMPLEMENTATION_PLAN.md.
Independent human review and remote CI are NOT EXECUTED. This is an evidence-backed
self-audit using independent analytical and third-party references, not a claim of
external certification or profitable strategies.

## Acceptance and commit trail

| Gate | Accepted commit | Evidence/report |
|---|---|---|
| M0 baseline / remediation | 9952baa / 1be966b | M0_REMEDIATION_REPORT.md |
| M1.1 heterogeneous factors | 8d8974f | M1_1_ACCEPTANCE_REPORT.md |
| M1.2 GARCH | c64155b | M1_2_ACCEPTANCE_REPORT.md |
| Raw Git evidence byte preservation | f280e66 | D-029; results/m1_2/byte_fidelity_verified.json |
| M1.3 stochastic volatility | 164dd22 | M1_3_ACCEPTANCE_REPORT.md |
| M1.4 hidden regimes | 61254f5 | M1_4_ACCEPTANCE_REPORT.md |
| M1.5 structural breaks | 6d5cbc8 | M1_5_ACCEPTANCE_REPORT.md |
| M1.6 correlated innovations and bias diagnosis | 6ee77ed | M1_6_ACCEPTANCE_REPORT.md |
| M1.7 corrected resampling | ecbd342 | M1_7_ACCEPTANCE_REPORT.md; owner approval D-040 |
| M1.8 controlled execution costs | c8b4093 | M1_8_ACCEPTANCE_REPORT.md |

The final audit commit follows these commits. Older reports saying later gates
were open remain dated historical statements; this report supplies current status.
All eight new generator families are version 1.0.0; original M0 generators remain
0.1.0; registry version is 1.7.0. Contracts, specs and implementation versions
were cross-checked by scripts/audit_evidence.py.

## Final executed checks

Commands ran in existing WSL2 Ubuntu-24.04, Python 3.12.3, isolated venv
/home/wibblebonk/.venvs/quantlab-linux-oracle. The complete WSL argv, one-thread
environment, exit status and output are retained in results/m1_final/.

- python -m ruff check src tests -> All checks passed!
- python -m ruff format --check src tests -> 63 files already formatted
- python -m pytest -q -p no:cacheprovider -> 200 passed in 80.77s (0:01:20)
- QUANTLAB_MUTATION_PREFIX=audit_ python scripts/mutation_check.py -> ALL MUTANTS DETECTED
- python scripts/final_volatility_acf_audit.py -> VOLATILITY ACF AUDIT ACCEPTED
- Windows prescribed venv: python scripts/audit_evidence.py --original-copy
  "C:/Users/wibblebonk/OneDrive - Thapar University/Desktop/Quant Lab" -> status VERIFIED.

All 38 distinct injected defects have current-session detection logs, mapped in
results/m1_final/mutation_inventory.json. Prior generator mutation logs remain;
the final mutation command runs only the two new actual-value exfiltration cases.
True regimes and planted coefficients inserted into legitimate-shaped features
both fail independent predictor-invariance tests. Detection does not prove absence
of other bugs or make the process a hostile-code sandbox.

Final direct squared-return ACF run: 20261205T192707710875Z_m1_final_volatility_acf_v1.
Each case used 385 independent paths, with configuration,
seeds, path receipts, lags and fixed thresholds recorded before execution in
configs/m1_final_acf.json and D-044. Finite-eighth-moment GARCH configurations and
zero-leverage SV cases permit finite path-level uncertainty. The statistic uses
known population mean/variance normalization, rather than claiming an unbiased
sample-ratio ACF. Initial GARCH transients are burned as documented; these are
stationary-limit checks. Independent raw-ledger recomputation matched all summaries.

| Case | Family | Maximum absolute ACF error | Maximum path MC SE | Mean / precision gate |
|---|---|---|---|---|
| 0 | garch_market / gaussian | 0.0018644889 | 0.0013378334 | PASS / PASS |
| 1 | stochastic_volatility / gaussian | 0.0013186511 | 0.0014293249 | PASS / PASS |
| 2 | garch_market / student_t | 0.0011838149 | 0.0015437626 | PASS / PASS |
| 3 | stochastic_volatility / student_t | 0.0015563150 | 0.0013574938 | PASS / PASS |

The fixed seven-SE engineering guard is accompanied by an SE cap of .005 in ACF
units and deterministic/reference/mutation checks. It is not a universal test-size
claim. Bootstrap acceptance separately uses the owner's corrected finite-source
expectations, path-level MC uncertainty and a source-variance precision cap;
its exact deterministic Markov-kernel tests and five mutations meet D-040.

## Independent oracle and environment evidence

Windows Application Control blocked pandas native DLLs; the failed imports and
full-suite output remain in results/m1_2. No policy was disabled, modified or
bypassed. Existing WSL2 and Docker were inspected; authorized WSL2 was used.
Pinned numpy 2.5.5, scipy 1.18.1, pandas 3.1.2, statsmodels 0.15.0 and arch 9.0.0
all imported. Commands/freeze are in results/m1_2 and requirements-linux-oracle.txt.
The third-party arch recursion test and parameter recovery actually executed;
run 20261205T174900664493Z_m1_2_arch_parameter_pilot retained all 770 fits.
The self-written recursion is an additional check, not a substitute for arch.

Historical comparison 20261205T174946261954Z_windows_linux_comparison verified
14 arrays at fixed rtol=1e-12, atol=1e-14, observed maximum difference 0.0.
This covers its listed configurations and then-existing families on one machine;
it does not validate all later M1 families across operating systems or machines.
The Linux CI workflow is defined and includes the independent oracle and final
statistical checks; remote execution is NOT EXECUTED. No push occurred.

## Evidence integrity and performance

results/m1_final/evidence_audit.json records 10 regenerated single-market runs,
11 verified calibration ledgers, 25,410 evaluation records and 21 ledger events.
Fit attempts, hypotheses and resampled paths are distinct record types, not a
claim of 25,410 independent scientific discoveries. Original manifests are
byte-identical, the original ledger is an exact prefix, and the OneDrive copy
is retained. Existing Git evidence objects match raw files; new ledger entries
only append. Newline filtering for evidence was disabled in f280e66 without
rewriting old working evidence. No tracked data arrays were found.

Performance/memory values trace to run IDs in PERFORMANCE_AND_MEMORY.md. The
bounded precommit scan receipt is results/m1_final/precommit_scan.json; it found
no tested secret patterns or forbidden array/key/sealed paths. Large textual
hypothesis ledgers are intentional evidence. A bounded scan cannot prove absence
of all secrets. git diff --check can flag CR bytes as whitespace in protected
append-only evidence; evidence is not normalized to silence it.

## Retained negative findings and unresolved scope

- Original M0 mutation testing initially exposed a surviving low-IC null leak;
  its failure and the added check remain recorded, followed by detected mutants.
- M1.1 T=252 and some SV cases show elevated null rejection. Pilot engineering
  bands passing do not establish exact nominal size; follow-up remains open.
- arch Student-alpha nominal 95% CI coverage was about .9195, Wilson interval
  excluding .95, in its retained parameter pilot. These are not approved research CIs.
- M1.6 beta-zero stress rejected 49/385 (.1272727), Wilson [.097625,.164285],
  with coverage .8727273. Naive inference FAILED calibration; acceptance covers
  generator correctness and bias diagnosis, not that inference procedure.
- Moving-block null underrejection and negative expected/observed net advantages
  in M1.8 remain negative results. Running a simulator is not statistical success.
- Observable SV variance filtering and state-age filtering for signal decay other
  than one remain unresolved. Hypothesis queries abstain outside supported
  asset/horizon/information sets. Oracle states never enter research features.
- Periodic regimes need not converge from every initialization. The legacy
  stationary_limit_marginal_signal_slope field is a stationary-regime reference,
  not an unconditional time-limit claim (D-045); no historical values were changed.
- Infinite-moment cases do not inherit finite-moment MC/ACF claims. Bootstrap
  resampling is not a universal null. Cost/liquidity models are controlled synthetic
  assumptions, not empirical market impact or a production backtester.
- Every campaign here is exploratory with source inventory/dirty state recorded;
  official campaigns reject dirty Git. No sealed data or real-market data was read.

## Literature and final deliverables

Verified scope is recorded in the individual specifications/reports: official arch
API documentation plus installed arch source and actual execution; Stambaugh (1999)
NBER metadata/abstract and indexed primary Proposition 4 (full PDF open failed);
Politis and Romano (1994) publisher metadata/abstract,
https://doi.org/10.1080/01621459.1994.10476870 . Own derivations and tests are
identified as such. A full-paper or broad novelty review is not claimed; other
seed references in LITERATURE_REVIEW_PLAN.md remain unverified.

The deliverables are M0_REMEDIATION_REPORT.md; versioned simulation registry;
HYPOTHESIS_TRUTH_REGISTRY.md and evaluation/hypotheses.py; Observations and the
oracle export boundary; M1_1 through M1_8 specifications/acceptance reports;
independent tests and calibration/mutation scripts; immutable experiments and logs;
PERFORMANCE_AND_MEMORY.md; THREAT_MODEL.md; KNOWN_LIMITATIONS.md;
M1_INDEPENDENT_AUDIT_CHECKLIST.md; and M2_IMPLEMENTATION_PLAN.md.
PREDICTABILITY_ATTRIBUTION_GRAPH.md remains exploratory: analytical examples only,
no verified novelty or measured classification improvement. M2 has not commenced.
