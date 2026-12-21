# PROGRESS

## Status

| Milestone | Status | Date |
|---|---|---|
| **M0** Specification and environment | **Remediation gate met locally**, 1be966b; original evidence retained; remote CI unexecuted | 2026-12-06 |
| M1 Synthetic generators and oracles | **All local gates met**, final audit below; independent human audit and remote CI unexecuted | 2026-12-06 |
| M2–M11 | Not started | — |

No research claim has been made.

## Environment (observed 2026-12-05)

| Item | Observed |
|---|---|
| OS | Windows 11 Home Single Language 10.0.26300 |
| CPU | 13th Gen Intel Core i7-13620H, 10 cores / 16 threads |
| RAM | 15.70 GB total (2.47 GB free at inspection time) |
| Disk | 491 GB free on C: |
| GPU | NVIDIA GeForce RTX 4060 Laptop GPU (driver 32.0.16.1091) per WMI. `nvidia-smi` refused (insufficient permissions). VRAM unverified: WMI's 32-bit field reports 4 GB, a known cap. Not used. |
| Python | 3.12.10 (also present: 3.15, the `py` default; not used, D-001) |
| Git | 2.55.0.windows.5. Repo initialised, **no commits** |
| WSL2 | Ubuntu-24.04 and docker-desktop distros installed (stopped). Not used |
| venv | `C:\Users\wibblebonk\.venvs\quantlab` (outside OneDrive, D-003) |
| Packages | numpy 2.5.5, scipy 1.18.1, pydantic 2.14.4, pytest 9.2.0, hypothesis 6.170.28, ruff 0.17.6. Full freeze: `results/m0/environment.txt` |

## M0 evidence

**E1 — Test suite.** `python -m pytest -p no:cacheprovider --durations=12 -q`
→ `83 passed in 92.34s`, exit 0. Full output: `results/m0/pytest_output.txt`.
The earlier run of 82 tests also passed. Test 83 (`test_no_single_signal_predicts_under_null`)
was added after mutation testing found a gap (E4).

**E2 — Lint.** `ruff check src tests` → "All checks passed!".
`ruff format --check` → "26 files already formatted". See `results/m0/ruff_output.txt`.

**E3 — Clean-environment install.** Built a wheel (`pip wheel --no-deps .`) and installed it
into a fresh `py -3.12` venv. That venv contained only quantlab and its declared deps
(numpy, scipy, pydantic + transitive). Ran `python -I -m quantlab run
configs/m0_planted_signal_smoke.toml --no-data` and `verify` in that venv → `VERIFIED`. The
returns content hash `879e4a3c…57ed90` matched the dev-venv run exactly. Same machine and same
package versions, so this is **not** a cross-machine check.

**E4 — Mutation check.** `python scripts/mutation_check.py` → `ALL MUTANTS DETECTED`
(6/6). Output: `results/m0/mutation_output.txt`. Mutants: look-ahead in the planted signal;
null leaking IC 0.10 into signal 0; null leaking IC 0.03 into the last signal; missing t
unit-variance scaling; untransposed Cholesky factor; wrong AR(1) innovation scale.
**Negative finding, kept on record:** in the first round, the IC-0.10 leak mutant
*survived* the null tests (15/15 passed). The pooled p-value calibration test dilutes a leak
confined to one of 50 signals. Fixed by adding a per-signal Bonferroni test (D-012). Residual
detection limit: |IC| ≳ 0.017 at the tested size.

**E5 — Smoke experiments** (`python -m quantlab run configs/<name>.toml`). Each was
re-verified after the final code formatting (`results/m0/verify_output.txt`: 3 × VERIFIED,
all 8 checks PASS).

| run_id | Generator | Notable descriptive statistics (single seed, no inference) |
|---|---|---|
| `20261205T163601812681Z_m0_null_market_smoke_fd9bac18` | null_market@0.1.0 | pooled std 0.009992 (true 0.01); mean pairwise corr 0.295 (true 0.3); largest \|mean IC\| over 50 null signals = 0.01335 (signal 43), ≈ 3.0 null SEs |
| `20261205T163602575967Z_m0_null_market_fat_tails_e968951b` | null_market@0.1.0 (t₅) | pooled std 0.010062; mean pairwise corr 0.306; largest \|mean IC\| = 0.00795 (≈ 1.8 SE) |
| `20261205T163603342225Z_m0_planted_signal_smoke_6f7bec63` | planted_signal@0.1.0 | planted signal 0 is the top-ranked of 50 with mean IC 0.0362 (true 0.03; ≈ 1.4 SE from truth) |

Observations. These are illustrations, not findings.
* In the Gaussian null run, the best of 50 *useless* signals reached ≈ 3.0 SE. A naive
  "t > 2" rule would have declared a discovery. This is exactly the selection effect C1 will
  quantify over many seeds. The SE ignores the max-over-50 selection, which is the point.
* The same run's mean lag-1 return autocorrelation is −0.0175. Allowing for cross-asset
  correlation (c = 0.3), that is roughly −2.4 of its standard errors: a single-seed
  fluctuation, consistent with the zero-autocorrelation test passing at T = 20 000. Recorded,
  not interpreted.
* These manifests have `git.commit = null`: the code state is not pinned (D-009).

## M0 gate checklist

See `docs/ACCEPTANCE_CRITERIA.md §M0`. M0.1–M0.9 are all met with the evidence above.
Caveats: M0.7 provenance lacks a commit hash until the owner commits. CI is defined but not
executed.

## Files created in M0

`pyproject.toml`, `.gitignore`, `README.md`, `AGENTS.md`, `PROGRESS.md`,
`.github/workflows/ci.yml`; `src/quantlab/{__init__,__main__}.py`,
`src/quantlab/reproducibility/{__init__,config,manifest,runner}.py`,
`src/quantlab/simulation/{__init__,base,null_market,planted_signal}.py`;
`configs/m0_{null_market_smoke,null_market_fat_tails,planted_signal_smoke}.toml`;
`tests/conftest.py` + `tests/{unit,integration,mathematical,property_based,leakage,statistical}/test_*.py`;
`scripts/mutation_check.py`; `docs/` (11 documents); `experiments/` (3 runs + `ledger.jsonl`);
`results/m0/` (evidence logs).

## Human decisions required

1. **First git commit** (D-009). After it, re-run the three smoke configs so manifests pin
   code. The old runs stay.
2. **Move the repo out of OneDrive** (D-003 / T17)?
3. **Licence** (D-010).
4. **Definition of "edge"**, gross or net of costs, for C1 (MATH SPEC §7.1).
5. Approve the **campaign factor levels and the 24 CPU-hour budget** per campaign
   (EXPERIMENTAL_CAMPAIGNS.md).
6. Data policy: exclude `yfinance`/Yahoo pending a ToS review (LIT PLAN §6)?
7. VS Code: select the interpreter `C:\Users\wibblebonk\.venvs\quantlab\Scripts\python.exe`.
   The IDE currently flags pydantic as "not installed", which means it is using a
   different interpreter.

## M1 implementation plan (not started)

Order matters: each generator lands with spec + ground truth + tests + mutants before the
next one starts.

1. **Infrastructure.** Manifest schema v2: full `pip freeze` hash, BLAS thread env vars,
   `supersedes`. Commit a lock file. Add `statsmodels`, `arch` as **test-only oracles** (ADR).
2. **Heterogeneous factor null**: `r = μ_i + B_i f_t + σ_i η_{t,i}`, with known covariance
   `BΣ_fB' + D`. Tests: covariance recovery and eigen-structure.
3. **GARCH(1,1) null** (Gaussian/t). Ground truth: stationarity `α+β<1`, unconditional
   variance `ω/(1-α-β)`, the squared-return ACF `ρ_1 = α(1-αβ-β²)/(1-2αβ-β²)` with
   `ρ_h = ρ_1(α+β)^{h-1}`, and the kurtosis condition. Oracle: `arch` parameter recovery over
   ≥ 200 seeds, CI coverage reported.
4. **Log-normal stochastic volatility**: closed-form moments and squared-return ACF.
5. **Markov regime switching** (means, vols, correlations, **signal IC per regime**, which
   feeds C2). Ground truth: P, stationary distribution, expected durations `1/(1-p_ii)`.
   Oracle: transition counts on the simulated latent path.
6. **Structural-break wrapper** (known break dates; parameter jumps).
7. **Correlated-innovation predictive regression** (Stambaugh setting). Oracle: the
   first-order OLS bias approximation vs Monte Carlo.
8. **Block bootstraps** (moving, stationary) of an input return matrix, with signals redrawn
   independently ("real-returns null"). Validated on AR inputs with known ACF: preserved below
   block length, attenuated beyond.
9. **Cost/liquidity disturbance process** (log-AR(1) spreads with regime levels).
10. Extend `mutation_check.py` with ≥ 2 mutants per generator. Update MATH SPEC §8+,
    KNOWN_LIMITATIONS and ACCEPTANCE M1 evidence.

Exit gate: ACCEPTANCE_CRITERIA.md §M1, executed and recorded here.


## M0 remediation session ? 2026-12-05

Initial baseline: `9952baa93189026833c3ce5945c1b551164fc112`.
Precommit review: `results/m0_remediation/precommit_review.json`.
Relocation command: `RELOCATION VERIFIED: 229 files; original retained`.
Per-file hashes: `results/m0_remediation/relocation_integrity.json`.
Active repository: C:/Projects/QuantLab. Original OneDrive snapshot retained.
Prescribed venv initially failed: missing Python312 executable. Official signed
installer returned `Installer exit: 0`; venv returned `Python 3.12.10`.
`python -m pip check` returned `No broken requirements found.` Full current-session
suite remains NOT EXECUTED until recorded below. No M1 advancement yet.


### M0 remediation gate met locally

See docs/M0_REMEDIATION_REPORT.md. `python -m ruff check src tests` ->
`All checks passed!`; `python -m ruff format --check src tests` ->
`27 files already formatted`; `python -m pytest -q -p no:cacheprovider` ->
`87 passed in 99.39s (0:01:39)`. `python scripts/mutation_check.py` ->
`ALL MUTANTS DETECTED` (results/m0_remediation/mutations.txt). Clean install
verification -> `CLEAN INSTALL VERIFIED; HISTORICAL RETURNS HASH MATCH`.
All historical smoke output hashes match (smoke_comparison.json); historical
manifests and ledger prefix preserved. M0 source will be committed before M1.


## M1.1 implementation and preregistration

M0 gate commit: 1be966b. Truth registry, explicit observable/oracle contracts,
factor generator, independent algebraic/reference tests and targeted pilot
are implemented. M1.1 validation and pilot: NOT EXECUTED at preregistration.
No later generator started. Statistical thresholds fixed in M1_1_SPECIFICATION.md
and configs/m1_1_pilot.json before execution.


### M1.1 heterogeneous factor subgate met locally

`python -m ruff check src tests` -> `All checks passed!`;
`python -m ruff format --check src tests` -> `38 files already formatted`;
`python -m pytest -q -p no:cacheprovider` -> `112 passed in 104.46s (0:01:44)`.
`python scripts/mutation_check.py` -> `ALL MUTANTS DETECTED`.
`python scripts/m1_1_pilot.py` -> `CALIBRATION ACCEPTED`, run
20261205T172203329560Z_m1_1_calibration. Results, intervals, timings, the elevated
small-sample null result and limitations: docs/M1_1_ACCEPTANCE_REPORT.md.
M1 overall remains open. Next permitted subgate after commit: M1.2 GARCH.


### M1.2 GARCH subgate met in owner-authorized WSL2

Windows failure preserved: `1 failed, 124 passed in 130.32s (0:02:10)` due
to Application Control blocking pandas native imports. Approved isolated Linux
imports succeeded. `python -m ruff check src tests` -> `All checks passed!`;
`python -m ruff format --check src tests` -> `40 files already formatted`;
`python -m pytest -q -p no:cacheprovider` -> `126 passed in 49.35s`.
Independent arch recursion -> `1 passed, 12 deselected in 2.43s`.
`python scripts/m1_2_arch_pilot.py` -> `ARCH PARAMETER PILOT ACCEPTED`, run
20261205T174900664493Z_m1_2_arch_parameter_pilot. Finite-sample undercoverage
retained, not relabelled calibrated. All details: docs/M1_2_ACCEPTANCE_REPORT.md.
Linux CI defined, remote execution NOT EXECUTED. Overall M1 open; M1.3 next after commit.


### Git byte-fidelity remediation after M1.2

`PROTECTED EVIDENCE GIT BYTE MISMATCHES: 14`; all differences were CRLF conversion
(results/m1_2/git_byte_fidelity_audit.json). Working evidence remained unchanged.
.gitattributes disables evidence conversion; original raw bytes are restaged
without editing any manifest, ledger or prior result file. Verification below
must establish raw Git objects match before M1.3 starts.


## M1.3 implementation started after GARCH and byte-fidelity gates

Stochastic volatility model and explicit observable/oracle variance distinctions
implemented. Validation and pilot NOT EXECUTED at this preregistration.


### M1.3 SV subgate met locally

`python -m ruff check src tests` -> `All checks passed!`;
`python -m ruff format --check src tests` -> `44 files already formatted`;
`python -m pytest -q -p no:cacheprovider` -> `139 passed in 60.34s (0:01:00)`.
Shared mean pilot -> `MEAN PILOT ACCEPTED`, run
20261205T180338166537Z_m1_3_sv_mean_v1. Mutations -> `ALL MUTANTS DETECTED`.
Full evidence and elevated leveraged-null rate: M1_3_ACCEPTANCE_REPORT.md.
M1 overall remains open; M1.4 regime switching may start after this commit.


## M1.4 regime generator and forward evaluation oracle preregistered

Implemented only after SV gate 164dd22. Statistical validation and mutations
NOT EXECUTED at preregistration; M1_4_SPECIFICATION.md fixes thresholds.


### M1.4 regime-switching subgate met locally

`python -m ruff check src tests` -> `All checks passed!`;
`python -m ruff format --check src tests` -> `47 files already formatted`;
`python -m pytest -q -p no:cacheprovider` -> `155 passed in 55.95s`.
Regime mean pilot -> `MEAN PILOT ACCEPTED`, run
20261205T181651701068Z_m1_4_regime_mean_v1; mutations -> `ALL MUTANTS DETECTED`.
Evidence and filtering limits: M1_4_ACCEPTANCE_REPORT.md. Overall M1 open;
M1.5 structural breaks next only after this commit.


## M1.5 structural breaks preregistered

Started after regime gate 61254f5. Model/validation thresholds are specified
before execution. Tests and pilot NOT EXECUTED at preregistration.


### M1.5 structural-break subgate met

`python -m ruff check src tests` -> `All checks passed!`; `python -m ruff
format --check src tests` -> `49 files already formatted`; `python -m pytest
-q -p no:cacheprovider` -> `165 passed in 74.70s (0:01:14)`. Mean pilot ->
`MEAN PILOT ACCEPTED`, run 20261205T182658006356Z_m1_5_break_mean_v1; mutations
-> `ALL MUTANTS DETECTED`. Full evidence: M1_5_ACCEPTANCE_REPORT.md. M1.6 next
after this commit. Overall M1 remains open.


## M1.6 correlated innovations preregistered

Started after structural gate 6d5cbc8. Reference tests and targeted bias/size/power
pilot NOT EXECUTED at preregistration. M1_6_SPECIFICATION.md fixes objectives.


### M1.6 generator/bias-diagnosis subgate met

`python -m ruff check src tests` -> `All checks passed!`; format ->
`51 files already formatted`; full Linux pytest -> `172 passed in 64.74s (0:01:04)`.
Bias pilot -> `BIAS BENCHMARK ACCEPTED; NAIVE STRESS CALIBRATION FAILURE RETAINED`,
run 20261205T183609516704Z_m1_6_bias_v1. Naive stress nominal size/coverage FAILED,
preserved in M1_6_ACCEPTANCE_REPORT.md. New-component mutations detected.
M1.7 awaits human review of its mathematically incorrect original ACF criterion.


## Final evidence work while M1.7 criterion review is pending

Conservative hypothesis-query API, unverified Attribution Graph concept, conditional
exact M2 plan and performance/memory audit prepared. Original manifests remain
byte-identical; original ledger remains an exact prefix; no data arrays are tracked
(results/m1_review/protected_evidence_audit.json). M1.7 and M1.8 remain unimplemented
until the prerequisite review/gates permit advancement. Overall M1 is not complete.


## M1.7 owner-approved resampling implementation preregistered

Separate classic moving blocks and circular stationary bootstrap implemented,
with exact finite-source references, deterministic edge cases and a precision
cap alongside 7 independent-path MC SE. Tests/pilots NOT EXECUTED at this point.


### M1.7 approved corrected gate met

Linux ruff -> `All checks passed!`; format -> `57 files already formatted`;
full pytest -> `186 passed in 70.60s (0:01:10)`. Separate finite-source dependency
pilot -> `DEPENDENCE PILOT ACCEPTED`; independent-predictor pilot -> `MEAN PILOT
ACCEPTED`; five new mutations detected. Runs: 20261205T190112885153Z_m1_7_exact_dependence_v1
and 20261205T190125285707Z_m1_7_bootstrap_mean_v1. Owner conditions, achieved MC
precision and all edge tests: M1_7_ACCEPTANCE_REPORT.md. M1.8 next after commit.


## M1.8 controlled execution-cost model preregistered

Started only after bootstrap gate ecbd342. Fixed fees, proportional/spread/volatility
costs, delays and liquidity levels implemented; tests/pilot NOT EXECUTED at this
preregistration. M1_8_SPECIFICATION.md fixes timing, units and criteria.


### M1.8 execution/cost subgate met

Linux ruff -> `All checks passed!`; format -> `62 files already formatted`;
full pytest -> `198 passed in 81.41s (0:01:21)`; cost pilot -> `COST PILOT ACCEPTED`,
run 20261205T191414872818Z_m1_8_cost_economics_v1; five new mutations detected.
Negative-net cases retained. See M1_8_ACCEPTANCE_REPORT.md. All eight generator
subgates now have execution evidence; overall M1 final audit is being completed.
No M2 implementation has begun.


## Final M1 audit preregistration

All eight subgates committed through c8b4093. Final producer-exfiltration tests and
direct volatility ACF audit are added before their execution, with fixed criteria.
No M2 code/data inspection has started.


## Final M1 local acceptance ? 2026-12-06

M0 remediation and M1.1?M1.8 complete sequentially; docs/M1_FINAL_AUDIT.md maps
accepted commits, exact evidence, negative findings and remaining limits. M2 is
NOT STARTED; docs/M2_IMPLEMENTATION_PLAN.md is the next implementation plan.

Executed in approved isolated Ubuntu WSL Python: python -m ruff check src tests
-> All checks passed!; python -m ruff format --check src tests -> 63 files already
formatted; python -m pytest -q -p no:cacheprovider -> 200 passed in 80.77s (0:01:20).
Full argv/outputs: results/m1_final/{ruff,format,pytest}.txt.
Final exfiltration mutation command -> ALL MUTANTS DETECTED; all 38 unique
mutants have detection evidence in results/m1_final/mutation_inventory.json.
python scripts/final_volatility_acf_audit.py -> VOLATILITY ACF AUDIT ACCEPTED,
run 20261205T192707710875Z_m1_final_volatility_acf_v1; all four mean/precision gates
passed and summaries were independently recomputed from path receipts.
Windows python scripts/audit_evidence.py --original-copy <retained OneDrive repo>
-> status VERIFIED, 10 regenerated market runs, 11 raw calibration ledgers,
25,410 evaluation records, original manifests byte-identical and original ledger
prefix preserved. No tracked arrays; immutable evidence remains unmodified.

Windows oracle failures, small-sample size issues, arch CI undercoverage and
M1.6 naive stress calibration failure remain recorded. No global inference
calibration, economic profitability, novelty, human audit, other-machine check
or remote CI success is claimed. Git commits are local; no push.

## M2 Track A started, 2026-12-06

The clean `agents/codex-m2` worktree started at `c158af4`. The retained final M1
audit and mutation inventory were inspected. In the Windows-linked worktree,
approved WSL `python -m pytest` returned `1 failed, 199 passed in 43.56s` because
Linux Git interpreted the absolute Windows gitdir pointer as a relative path.
In an isolated Linux checkout of the same commit, `python -m ruff check src tests`
returned `All checks passed!`, `python -m ruff format --check src tests` returned
`63 files already formatted`, and `python -m pytest` returned `200 passed in 22.52s`.
The prescribed Windows venv launcher reported a missing base Python executable.

The proposed market-data contract and partition proposal, typed record and
decision views, cached provider parsers, versioned dataset store, confirmation
receipt mechanism and constrained feature compiler are implemented. An initial
`python -m pytest -q tests/test_m2_temporal.py tests/integration/test_m2_datasets.py`
on the isolated Linux source copy returned `17 passed in 0.46s`. Full M2
validation, the preregistered pilot and actual ALFRED vintage acceptance remain open.

### M2 local acceptance evidence, 2026-12-06

At `ae100c0`, approved WSL2 `python -m ruff check src tests` returned `All checks passed!`,
`python -m ruff format --check src tests` returned `72 files already formatted`,
and `python -m pytest` returned `218 passed in 25.24s`. The disposable-mutant run
`timeout 1800s python scripts/m2_mutations.py` returned `M2 MUTANTS DETECTED: 11/11`.
A fresh WSL2 virtual environment built and installed the package, imported the M2
modules, and `python -m pip check` returned `No broken requirements found.`
Commands and outputs are in `results/codex_m2/20261205T205931Z`.

Commit `72e98f9` ran `timeout 1800s python scripts/m2_campaign.py` and returned
`M2 ALIGNMENT PILOT ACCEPTED`, run `20261205T205712505913Z_m2_alignment_v1`.
`timeout 1800s python scripts/m2_performance.py` returned `M2 PERFORMANCE LOOKUPS VERIFIED`.
The paired results, initial build failure and replay details are retained in
`docs/M2_ACCEPTANCE_AUDIT.md`, `docs/M2_POINT_IN_TIME_VALIDATION.md` and
`docs/M2_PERFORMANCE_REPORT.md`. The run receipt and ledger hashes were checked.
M2 remains open. Actual ALFRED history and human-approved real-return partitions
are pending, and the proposed M3 interface awaits integration review.

## M4 branch preservation and specification, 2026-12-06

Verified the clean M2 checkpoint and its evidence bytes, then created
`agents/codex-m4` from `e5f7866`. M2 retains its independent branch, audit and open
real-data acceptance criteria. The [M4 research specification](docs/M4_RESEARCH_SPECIFICATION.md)
and [handoff](coordination/CODEX_M4_HANDOFF.md) define the proposed mathematical
interfaces and pilot design. AGENTS.md §8 requires recorded M3 gate evidence.
Provisional M4 implementation and synthetic campaigns await an explicit exception
or the recorded prerequisite gate. M4 code, campaigns and acceptance checks are
NOT EXECUTED.

The unchanged `e5f7866` baseline was rerun in an isolated WSL2 checkout with one
BLAS thread. `python -m ruff check src tests` returned `All checks passed!`,
`python -m ruff format --check src tests` returned `72 files already formatted`,
and `python -m pytest` returned `218 passed in 25.26s`.

### M4 controlled parallel authorization, 2026-12-06

The owner authorized provisional M4 mathematical implementation, numerical
verification and small synthetic campaigns under D-052. This enables independent
work while Claude Code completes M3. Formal acceptance and realized economic
evaluation remain gated. M2 retains its pending source and partition criteria.
The specification and integration handoff are committed before implementation.

### M4 provisional mathematical checkpoint, 2026-12-06

`bac8b6c` records D-052. `836c5f4` implements the models and commits the synthetic
pilot design before execution. In the approved WSL2 checkout, `python -m ruff
check src tests` returned `All checks passed!`, `python -m ruff format --check src
tests` returned `78 files already formatted`, and `python -m pytest` returned
`236 passed in 25.41s`. `python -m pytest -q tests/test_m4_arch.py` returned
`3 passed in 1.25s`. `timeout 90s python scripts/m4_mutations.py` returned
`M4 MUTANTS DETECTED: 11/11`. Initial EGARCH prefix failure and recovery are
recorded in the audit.

`timeout 185s python scripts/m4_pilot.py` returned `M4 PILOT RECORDED` for
`20261205T214058649935Z_m4_baselines_v1`. Clean replay reproduced all 499
non-timing records. Preserve dependent-null Diebold–Mariano over-rejection,
weak GARCH parameter recovery on some paths, and negative shrinkage findings.
See [M4 provisional audit](docs/M4_PROVISIONAL_AUDIT.md). **M4 PROVISIONALLY
IMPLEMENTED.** M2 and M3 prerequisites, actual M3 integration and formal M4
acceptance remain open.

### M5 controlled parallel authorization, 2026-12-06

The owner authorized provisional M5 mathematical implementation and controlled
synthetic research under D-M5-01. Verified M2/M4 evidence and created
`agents/codex-m5` at `0986e77`. The [M5 mathematical specification](docs/M5_MATHEMATICAL_SPECIFICATION.md)
and [handoff](coordination/CODEX_M5_HANDOFF.md) define the design. Formal acceptance
and dependencies remain open.

### M5 provisional discovery checkpoint, 2026-12-06

`da8bcf3` records the authorization and language design. `4d646ac` implements the
typed discovery engine and commits the registration before the initial pilot.
`3fa2b05` isolates search buffers and defers oracle metadata until selection is
frozen. Final WSL2 `python -m ruff check src tests` returned `All checks passed!`,
`python -m ruff format --check src tests` returned `86 files already formatted`,
and `python -m pytest` returned `249 passed in 26.67s`. The command
`timeout 90s python scripts/m5_mutations.py` returned `M5 MUTANTS DETECTED: 12/12`.

`timeout 155s python scripts/m5_pilot.py` returned `M5 PILOT RECORDED` for the
initial run `20261205T221000051047Z_m5_recovery_v1` and the replay
`20261205T221251135091Z_m5_recovery_v1`. Scientific trial records matched across
both 96-trial runs and their chains were verified. Retain the null leads, failed
regime screen and attribution abstentions in [the M5 audit](docs/M5_PROVISIONAL_AUDIT.md).
**M5 PROVISIONALLY IMPLEMENTED.** M2/M3 and formal M4/M5 acceptance remain open.



## M3 provisional checkpoint (parallel Track B, agents/claude-m3), 2026-12-06

D-M3-01 authorises parallel M3 work on synthetic data. M2 integration and final M3
acceptance remain open. Full report: docs/M3_PROVISIONAL_AUDIT.md.

* Windows: `python -m ruff check src tests` -> `All checks passed!`;
  `python -m ruff format --check src tests` -> `84 files already formatted`;
  `python -m pytest -q -p no:cacheprovider` -> `2 failed, 304 passed in 173.06s (0:02:53)`.
  The two failures are the statsmodels and arch oracles, which are missing on Windows by policy.
* `python scripts/m3_mutation_check.py` -> `ALL MUTANTS DETECTED` (12/12).
* Linux clean clone of `e4e6e02` (WSL): `python -m pytest -q -p no:cacheprovider` -> `306 passed in 27.59s`;
  ruff check -> `All checks passed!`; format check -> `84 files already formatted`
  (results/m3/final_linux_*.txt; one malformed runner invocation, EXIT 127, retained).
* Phantom Alpha v2 run `20261205T213529655911Z_m3_phantom_alpha_pilot_v2`: 16/16
  preregistered primaries supported, 13 of them positive controls. An independent
  recomputation matched. Preserved findings:
  * The planted signal-tilt net Sharpe is only +0.050.
  * Cost omission yields 152/200 spurious discoveries.
  * Look-ahead reverses the strategy ranking.
  * An unexpected secondary result: the return-momentum Sharpe changes under delay 0 (negative-Sharpe artefact).
  * Three v1 attempts are retained: one refused, two aborted.
* Read-only reviews of Codex M2 (e5f7866), M4 (0986e77) and M5 (29787c5):
  docs/independent_review/M2_M3_M4_M5_INTEGRATION_REVIEW.md.

## M2–M5 controlled source integration, 2026-12-06

The clean integration checkout merged the original M3 checkpoint as the second
parent of `013b0e7`. D-INT-01 and D-INT-02 record the authorization and the
append-only document and ledger resolutions. Checkpoint verification, original
refs and protected evidence are recorded in
[the checkpoint receipt](results/integration/m2_m5/checkpoints.txt).

Before implementing bridges, the combined source ran in a fresh approved WSL2
clone. `python -m ruff check src tests` returned `All checks passed!`.
`python -m ruff format --check src tests` returned `107 files already formatted`.
`python -m pytest` returned `355 passed in 30.82s`; maximum RSS was 282416 KiB
as reported by `/usr/bin/time`.
[Baseline logs](results/integration/m2_m5/baseline/)

The bridge adds the witnessed financial contract, audited long-only allocations,
typed strategy instructions, fixed-cohort discovery and fit binding. The first
focused run of `python -m pytest -q tests/integration/test_m2_m5.py` returned
`2 failed, 9 passed in 6.48s` because two test steps omitted required search-budget
fields. After specifying the fixture budget and adding the pending-order case,
the focused command returned `12 passed in 3.77s`. The synthetic campaign
registration must be pinned with the analysis code before executing its cases.

The bridge recheck in approved WSL2 used an overlay in a disposable Linux clone.
`python -m ruff check src tests` returned `All checks passed!`.
`python -m ruff format --check src tests` returned `113 files already formatted`.
`python -m pytest` returned `367 passed in 29.30s` and maximum RSS `285296 KiB`.
`python scripts/m2_m5_mutations.py` returned `INTEGRATION MUTANTS DETECTED: 12/12`
after adding an assertion for the unintended sale that survived the first run
(`11/12`). The initial M5 mutation command refused a renamed edit site.
The unchanged suite reran after restoring the site and returned
`M5 MUTANTS DETECTED: 12/12`. Original M1–M4 and independent reference results
are recorded in the [acceptance audit](docs/INTEGRATION_ACCEPTANCE_AUDIT.md).

`python scripts/m2_m5_evidence.py --historical` checked `402 exact blobs`,
`192 M5 chains`, and returned `3 matching M1 replays, 7 differing` in WSL2.
The original `c158af4` clean clone shows the same seven run IDs differing in
WSL2. The original receipts and all historical outcomes are retained.

Automatic approval review rejected the local analysis commit under AGENTS.md.
The preregistration commit, end-to-end campaign, integrated replay and clean
clone of the bridge are **NOT EXECUTED**. See the
[blocker register](docs/INTEGRATION_BLOCKER_REGISTER.md).

## Independent audit remediation, 2026-12-06

The owner explicitly authorized the local remediation analysis commit. The
committed Claude audit at `c8fa3bc` was reproduced on `013b0e7` with `--runxfail`,
returning `4 failed, 72 passed in 2.30s`. The four assertions are now normal
regressions. The combined focused audit/project recheck returned `147 passed in
14.99s`. `python scripts/audit_remediation_mutations.py` returned `AUDIT
REMEDIATION MUTANTS DETECTED: 8/8`.
[Original reproduction](results/integration/m2_m5/audit-original-013b0e7.txt),
[Remediation verification logs](results/integration/m2_m5/remediation/preflight/)

Owner-authorized remediation pin `5e5b763` completed `python -m pytest`
with `381 passed in 29.28s`, and `python -m pytest -q audit_lab/tests` with
`78 passed in 2.14s` in a clean clone. The integration and discovery campaigns
ran from this pin in separate clean WSL2 clones. The scientific replays matched
all case and trial receipt hashes. The first unchanged M5 mutation run detected
`11/12`; the surviving stale-reference mutant left a new guard active. The
strengthened injection detected `12/12` with unchanged test assertions.

The subsequent Claude-authored suite at `5fe0ac2` returned `16 failed, 110
passed in 9.40s` on the pinned subject when executed with `--runxfail`,
including old-defect characterizations. Follow-up changes remove the ranking
objective from assessment receipts and add an explicit exact reference for
off-close decisions. The focused working-tree command returned `149 passed in
11.58s`. Compatible expanded assertions returned `29 passed, 14 deselected in
9.38s`, and the independent fixture sweep agrees when supplied with the declared
schedule. [Full remediation audit](docs/INTEGRATION_AUDIT_REMEDIATION.md)

The follow-up WSL2 overlay passed Ruff and formatting, with `381 passed in
29.96s` from `python -m pytest` and `80 passed in 1.87s` from `python -m pytest
-q audit_lab/tests`. The analysis pin and clean campaign evidence stay at
`5e5b763`. A second local commit for the follow-ups needs explicit approval.
Automatic approval review also blocked the separate external Claude Code
submission pending explicit consent for the selected source and logs. The
independent Claude-authored suites and archive checks ran locally.

## Final remediation checkpoint authorization

The owner authorized committing the assessment receipt and scheduled-reference
follow-ups with directly associated tests and documentation. The previous
premises, thresholds and registrations stand. Claude review will use the
existing authorized local workspace. The pre-commit WSL2 overlay ran
`python -m pytest` with `382 passed in 30.76s` and `python -m pytest -q
audit_lab/tests` with `80 passed in 2.21s`.
[Pre-commit command logs](results/integration/m2_m5/remediation/final_precommit/)

The final remediation commit is `7eec382d306d531ccc4f2dc743aeddf32c5890b7`
on `integration/m2-m5`. It is a single follow-up to `5e5b763`. Existing
preregistrations and historical experiment files remain unchanged.

Final clean WSL2 verification returned `382 passed in 29.69s` from `python -m
pytest` and `80 passed in 2.07s` from `python -m pytest -q audit_lab/tests`.
Ruff, formatting, the original mutation suites, integration and remediation
mutations, the fresh install and byte-preservation checks completed. The
unchanged expanded assertions returned `3 failed, 9 passed, 114 deselected in
5.44s`; the three raw failures and separate schedule and cohort fixture checks
are recorded in the remediation matrix. Both final campaign replays matched.
Cross-pin comparison found unchanged scientific payloads and `288` assessment
objectives changed to `null` with the new source pin. The seven historical M1
replay hash differences remain open. Formal acceptance awaits Claude's
independent local disposition for the new commit.
[Final verification logs](results/integration/m2_m5/remediation/final_checkpoint/)

## M6 prerequisite remediation

The owner acknowledged independent re-audit `72db8ac315b4bef43c39b1e1b3180d06e35ea277`
of `7eec382d306d531ccc4f2dc743aeddf32c5890b7`, conditionally accepted the
synthetic foundation and authorized M6 after the prerequisite checkpoint.
Full real-market acceptance remains open. The prerequisite changes address
fixed market references, archival evidence, discovery/validation/assessment
separation, and tracked executable provenance. Original outputs and
preregistrations remain in their original classifications and locations.
Earlier remediation run directories and command logs are archived at the
same paths cited by the previous handoff. The retrospective archive preserves
the original run receipts. Their registration chronology remains unverified.

The WSL2 prerequisite overlay ran `python -m pytest` with `385 passed in
35.34s`, `python -m pytest -q audit_lab/tests` with `80 passed in 1.94s`, and
`python scripts/m5_mutations.py` with `M5 MUTANTS DETECTED: 12/12`. Ruff and
format checks completed. The first overlay exposed a shared row in an older
direction-test fixture. The follow-up fixture uses separate observations and
retains the original direction assertions. The unmodified archived M5 and
integration run pairs matched, and the M3 smoke event chain, configuration
and outcome digests verified from the base clean clone. The corrected mutation
anchor returned `AUDIT REMEDIATION MUTANTS DETECTED: 11/11` from `python
scripts/audit_remediation_mutations.py`.
[Prerequisite test logs](results/integration/m2_m5/remediation/m6_prerequisites_verified/)
[Archive and first overlay logs](results/integration/m2_m5/remediation/m6_prerequisites/)

## M6 candidate implementation

The prerequisite commit is `55af15a0a854ae53ad5ccb9a44c8e03b366ea680`.
The original Claude RA-01 and RA-03 test nodes from `72db8ac` ran with
`python -m pytest -q --runxfail` against this clean pin and returned
`2 passed in 0.88s`. A staged-byte inventory verified 976 archived artifacts
covering 91,439,313 bytes. `git diff --exit-code` verified the existing
experiment and campaign paths byte-identical across the checkpoint.
[Independent prerequisite checks](results/m6/implementation/independent_prerequisites.txt)

The M6 working-tree implementation passed `python -m pytest` with
`397 passed in 41.15s` on the WSL2 overlay. Ruff lint and format checks
completed. `python scripts/m6_verify_reference.py` returned `INDEPENDENT
REFERENCE MATCH: 480 probability vectors and finite maxT matrices; 20 HAC
panels` against the committed Claude oracle. `python scripts/m6_mutations.py`
returned `M6 MUTANTS DETECTED: 5/5`. The timing smoke at a single numerical
thread used 1,000 rows, 20 hypotheses and 999 draws. The moving-block and
stationary fixtures took 0.4204 and 0.9668 seconds respectively. These times
exclude discovery, fit and empirical replication overhead.
The clean prerequisite clone also ran `python scripts/experiment_provenance.py`
with `PROVENANCE INDEX VERIFIED: 5 historical ledgers, 192 chains`. On the
M6 overlay, `python -m pytest -q audit_lab/tests` returned `80 passed in 2.72s`.
The fresh wheel environment's `python -m pip check` returned `No broken
requirements found.` Its isolated import returned `M6 FRESH WHEEL IMPORTS
VERIFIED`.
[Implementation command logs](results/m6/implementation/)

Claude's independent size and power campaign against this implementation
was NOT EXECUTED in this session. False Alpha Challenge and SPA calibration
remain open. The implementation and contract are available locally for
independent review. [Statistical specification](docs/M6_STATISTICAL_SPECIFICATION.md)
[Coordination handoff](coordination/CODEX_M6_STATISTICAL_CONTRACT.md)

## M6 candidate checkpoint and blocked-run remediation

The original M6 engine, specification, tests and evidence are committed at
`2db14394016367fbb529188a8b1205baaa4b77cc`. Its subsequent pristine WSL2
clone ran `python -m pytest` with `397 passed in 41.49s` and `python -m
pytest -q audit_lab/tests` with `80 passed in 2.20s`. The legacy experiment
and campaign paths matched `55af15a` in the clean clone. [Candidate logs](results/m6/candidate_clean_2db1439/)

Claude's `edd3681` audit identified feature-dependent overlap detection and
registered interpreter compatibility errors. The follow-up uses label lineage,
preserves permissible historical context, and adds a recorded file-backed
runtime policy. A public calibration contract permits the independent lab to
exercise the production numerical kernels with an explicit frozen family and
joint resampling indices. Bartlett HAC remains the production default. Empirical
calibration and confirmatory runs remain open.
[Calibration contract](coordination/CODEX_M6_STATISTICAL_CONTRACT.md)
[Reviewer handoff](coordination/CODEX_M6_CALIBRATION_READY.md)

### Clean checkpoint verification

The exact production candidate with the blockers remediated and the directional
fixture corrected is `ffeeae8403f1b52ec781c3558501ca663ecaf5cc`. The preceding
clean run exposed a coincident zero label in the directional fixture. The
fixture now uses a constant shift that preserves the correlations, and the
failed precursor is retained. [First clean run](results/m6/blocker_clean/regression.txt)

In a clean WSL2 clone, `python -m pytest` returned `416 passed in 49.74s`.
`python -m pytest -q audit_lab/tests` returned `80 passed in 1.82s`. Claude's
`edd3681` prerequisite probe command returned `17 passed in 12.27s` with
`--runxfail`. The raw `72db8ac` audit returned `12 failed, 122 passed, 13
xfailed in 11.12s`. The M5-05 fixture adapter ran the same assertions with the
typed partition API and returned `9 passed, 28 deselected, 1 xfailed in 1.54s`.
[Clean WSL2 logs](results/m6/blocker_clean_recheck/)

`python scripts/m6_mutations.py` returned `M6 MUTANTS DETECTED: 5/5`.
`python scripts/audit_remediation_mutations.py` returned `AUDIT REMEDIATION
MUTANTS DETECTED: 14/14`, including all three new label-reuse mutations.
`python scripts/m5_mutations.py` returned `M5 MUTANTS DETECTED: 12/12`.
The independent reference comparison matched common finite matrices and
per-draw statistics through the public API. The cross-commit engineering
replay matched the original default HAC numerical receipts byte for byte.
[Oracle comparison](results/m6/blocker_clean_recheck/oracle.txt)
[Default HAC replay](results/m6/blocker_clean_recheck/default_hac_replay.txt)

`python -m quantlab run configs/m0_null_market_smoke.toml --official --no-data`
produced `20261206T104439267406Z_m0_null_market_smoke_fd9bac18` in WSL2 and
`20261206T104335417857Z_m0_null_market_smoke_fd9bac18` on Windows. Both
`quantlab verify` commands returned `VERIFIED`. The manifests record Ubuntu's
distribution-owned startup hook and the Windows base interpreter's native
extension. The isolated WSL2 wheel import returned `M6 PUBLIC API v1 IMPORTED
FROM FRESH WHEEL`. No production size or power calibration and no confirmatory
trials were executed. [Windows final logs](results/m6/blocker_windows_final/)

## Contributor quickstart, 2026-12-21

Aligned the introduction with the M6 candidate handoff. Added contributor
instructions, preview notes and CLI replay tests for both smoke configs.
Local Ruff, pytest and demo commands were NOT EXECUTED because the local
process launcher was unavailable. No milestone status changed.
