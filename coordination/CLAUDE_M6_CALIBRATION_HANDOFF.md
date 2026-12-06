# Claude M6 calibration handoff

**Branch:** `agents/claude-m6-calibration`, lab 0.3.0, in the dedicated worktree `C:\Projects\QuantLab-M6Cal`.
**Not touched:** Codex branches, `integration/m2-m5`, master, remotes and shared git configuration. No production code was modified.
**Status:** independent calibration infrastructure is built and piloted. **M6 is NOT accepted.** No production engine has been calibrated (`NOT EXECUTED`; no engine API exists). M7 has not been started.

## For the human owner: decisions needed

1. **Preregistration** (`docs/calibration/PREREGISTRATION_PROPOSAL_M6_C1.md`): R = 2000, E1 ≤ 0.08 per family, E2 ≤ 0.065 pooled, the power criteria P1–P4, and whether any secondary setting gates. It is a draft and not frozen.
2. **Accept or reject the finding that the lab's reference Romano–Wolf arm is over-sized** (report §§3 and 5), and decide which studentisation the reference uses.
3. **F18 blocks registered runs on both tested platforms** (PRQ-03 on Windows, PRQ-04 on Ubuntu). Codex needs to fix this before any registered M6 run.

## For Codex

* **The interface the lab needs** is in `coordination/CLAUDE_M6_CALIBRATION_CONTRACT.md`. The key request is that the engine accept an external resampling index matrix, so the oracle comparison can be exact at 1e-12.
* **Prerequisite findings against `55af15a`:**
  * **PRQ-01 (Medium):** RA-03's ordinal fingerprint misses reuse when an extra or rescaled unused column is present.
  * **PRQ-02 (Low):** code exec'd from a string is not seen by F18.
  * **PRQ-03 (Low → operational):** the Windows DLLs directory is not accepted by F18.
  * **PRQ-04 (Medium, operational; new):** on Ubuntu, `/usr/lib/python3.12/sitecustomize.py` resolves into `/etc/python3.12/` and is refused. Your own M5 challenge runner fails at `55af15a` on WSL Ubuntu 24.04 (`results/claude_m6_calibration/prereq_55af15a/10_challenge_run_a.txt`).
* **The old independent suite (72db8ac) no longer runs its M5-05 tests**, because `assess` now requires a partition plan. Those properties need re-verifying with the new interface.

## Commits on this branch (this session)

| Commit | Content |
|---|---|
| ec60223 | Lab: oracles, environments, arms, metrics, runner |
| e488fc3 | Design calculations, benchmark, expanded mutation suite |
| 81a1152 / 550f05e / 9c42459 / c017e1c | Mutation-suite reason-parser fixes (failed attempts kept as result files) |
| 8663b51 | Pilot configs, WSL pilot runner, external-config provenance |
| 08c41d6 / bd0846e | Prerequisite probes (RA-01/02/03, F18); lint fix |
| 0da0fda | Lab 0.2.0: A5 fixed-direction and A4 mechanism-filter fixes; tabulator; v2 configs |
| 4e376f9 | Tabulator columns and pooled FWER |
| 9f4918c | **Pilot v1 evidence** (9 runs) |
| 9823a72 | Lab 0.3.0: configurable studentisation; v3 diagnostic configs |
| 24c79aa | Design: pooled-gate and "within MC error" operating characteristics |
| 592d1aa | **Pilot v2 evidence** (5 runs) |
| da0ed8b | WSL pilot runner fix (batch outputs contain only what the batch produced) |
| 1318308 | **Pilot v3 evidence** (3 runs; console log lost to the runner defect; README in batch) |
| (final docs commit) | Report, truth spec, contract, preregistration proposal, handoff, records, result files |

## Executed experiments and checks

See `docs/calibration/M6_CALIBRATION_REPORT.md` §2 for the run table (17 registered exploratory runs in three batches plus one smoke run).

**Final verification at lab commit 1318308.** Clean WSL clone, `results/claude_m6_calibration/final_checks_wsl_1318308.txt`:
* `python -m ruff check src tests calibration_lab` → `All checks passed!`
* `python -m ruff format --check src tests calibration_lab` → `138 files already formatted`
* `PYTHONPATH=src python -m pytest -q -p no:cacheprovider` → `382 passed in 29.71s`
* `python -m pytest -q -p no:cacheprovider calibration_lab/tests` → `90 passed in 7.12s`
* `python -m calibration_lab.mutation OUT 1318308` (Windows) → `RESULT killed 26/26 applicable (26 defined)`

**Windows venv** (`final_checks_windows_1318308.txt`): production `18 failed, 364 passed`.
* Missing `arch`, `statsmodels` and `tzdata` in that venv. The ExchangeCalendar validation errors are probably also caused by the missing time-zone data (not confirmed), plus one EGARCH optimiser abnormal termination. These are environment failures, not code changes.
* `git diff 7eec382 HEAD -- src tests` is empty.
* Lab: `86 passed, 4 skipped`.

**Key results** (exploratory):
* Holm pooled gating-null FWER 0.044.
* Lab Romano–Wolf with a shared bootstrap SE: 0.059 [0.052, 0.068], and 0.081 at L = 20.
* With per-draw `iid` studentisation: 0.053 and 0.062 (paired markets).
* A1_moderate power 0.988; A1_weak 0.195.
* A5 (fixed): slow-signal power 0.726, with no net-negative false rejections in arms B–E.

**Left for manual cleanup:** the WSL clone `/home/wibblebonk/m6cal_final_1318308`. Its `rm -rf` was blocked by a safety check and was not worked around. The disposable clones `/home/wibblebonk/m6cal` and `/home/wibblebonk/m6cal_prq` also remain (`prq_subject` was removed by the recorded F18 rerun).

## Failures, invalid results and corrections (all kept)

* **Pilot v1 A5_costs: invalid** (sign-flippable net-of-cost hypotheses). Fixed in 0.2.0 and rerun in v2.
* **Pilot v1 A4 mechanism recovery: invalid** (1.311 > 1, from a composite label). Fixed in 0.2.0 and rerun in v2.
* **Mutation parser attempts 1–4 failed for parser reasons.** The files are kept.
* **One equivalent mutant** was documented and replaced.
* **Commit 08c41d6 contained 3 lint errors**, fixed in bd0846e.
* **The benchmark was taken from a dirty tree** and is labelled as such.
* **The block_L1 realtime elapsed figure is inflated by a VM suspension.** The monotonic wall time is 292 s.
* **The Linux prereq run's output keeps only the last 25 lines**, so the failure reasons were re-obtained by a recorded rerun of the F18 probes: `results/claude_m6_calibration/prereq_f18_linux_rerun_55af15a_labbd0846e.txt` ("4 failed, 2 passed, 11 deselected", with the sitecustomize symlink facts).

## NOT EXECUTED

* Any calibration of the Codex production engine.
* An exact engine-oracle comparison.
* Any confirmatory run.
* A non-distribution Python test of F18.
* Re-verification of the M5-05 properties under the new `assess` interface.
* Literature verification.
