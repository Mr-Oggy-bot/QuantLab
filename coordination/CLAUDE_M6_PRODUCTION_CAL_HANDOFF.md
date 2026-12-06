# Claude M6 production-calibration handoff

**Branch:** `agents/claude-m6-production-cal`. It is a dedicated successor checkpoint created from `agents/claude-m6-calibration` at `edd3681`, which is preserved unchanged. Worktree: `C:\Projects\QuantLab-M6Cal`. Lab 0.5.0.
**Subject:** Codex M6 engine at `integration/m2-m5` `2db1439`.
**Not touched:** Codex worktrees and branches, `integration/m2-m5`, master, remotes, shared git configuration. No production code was modified. No merge or push.
**Status:**
* **M6 is NOT accepted.**
* The production engine **matches an independent recomputation exactly**, but **has not been calibrated**: the v5 production pilots are NOT EXECUTED, because they are gated on unresolved blockers.
* No confirmatory run. M7 not started.

Main document: [`docs/calibration/M6_PRODUCTION_CALIBRATION.md`](../docs/calibration/M6_PRODUCTION_CALIBRATION.md). Revised preregistration proposal: [`docs/calibration/PREREGISTRATION_PROPOSAL_M6_C2.md`](../docs/calibration/PREREGISTRATION_PROPOSAL_M6_C2.md).

## For the human owner: decisions needed

1. **The prerequisite blockers are not fixed at 2db1439.** PRQ-01 (Windows and Linux), PRQ-03 (Windows) and PRQ-04 (Linux) were re-verified as open. There is also a new **PRQ-05**: PRQ-01 reaches the M6 assessment path, where reused discovery rows with one extra column are assessed with adjusted p = 0.0125.
   * **Decide** whether to wait for Codex's fixes (the task's condition) or to authorise a *kernel-level* v5 pilot. A kernel-level pilot feeds lab differences straight to `evaluate_differences`, which neither PRQ-01/05 nor F18 touches. If authorised, it would be labelled as run before the blockers were fixed.
2. **P-02 (family-wide abstention on a structurally zero column).** This is a design question for Codex and the owner (report §3.1). Derived null abstention is about 0.93 with 3 instruments and about 0.02 with 10. It needs end-to-end measurement.
3. **C2 preregistration proposal:** review only. Do not freeze before v5 has been reviewed (approved decision).

## For Codex

* **PRQ-01 and PRQ-05.** Fingerprint labels/returns separately from signal fields (or per field), or require a `PartitionPlan` for M6 assessment. The probes `calibration_lab/prereq_tests/test_prereq_probes.py` and `test_prereq_m6_assessment.py` are strict xfails; they will XPASS (and so fail loudly) once fixed.
* **PRQ-03 / PRQ-04:** unchanged at 2db1439 (result files `prereq_probes_{windows,linux}_2db1439_lab7805346.txt`).
* **P-02:** consider treating a constrained all-zero fit as a per-hypothesis structural non-rejection rather than a family numerical failure. The decision is yours and the owner's.
* **P-06:** please expose an index-matrix (or index-callback) test hook. The exact comparison currently relies on replaying the documented index law.
* **P-04:** per-draw HAC on the concatenated resampled series. The bootstrap-world denominator differs from the original one at fixed (l, q). The derivation predicts N8 FWER of about 0.10 at (l, q) = (5, 2) and about 0.058 at (10, 5) (`n8_production_studentisation_derivation.txt`). This is a prediction; v5 measures it.

## How to resume

* **Exact comparison** (any subject commit):
  `PYTHONPATH=<clean subject clone>/src python -m calibration_lab.compare_production`
* **Prerequisite probes:**
  * Windows: `python -m calibration_lab.prereq OUT COMMIT`
  * Linux: a fresh WSL clone with `QUANTLAB_SHARED_REPO=/mnt/c/Projects/QuantLab`, plus `PYTHONPATH=<subject>/src python -m pytest calibration_lab/prereq_tests/test_prereq_m6_assessment.py`
* **v5 pilots** (only when authorised):
  `bash calibration_lab/run_production_pilots_wsl.sh <lab commit> <subject commit> <OUT> campaigns/claude_m6_calibration/pilot_v5_*.toml`
  * Update `subject_commit` in the configs if the subject changes; that is a new commit and a new config version.
  * Then run `python -m calibration_lab.tabulate`.

## Executed in this session

TO FILL

## NOT EXECUTED

* The v5 production pilots (gated).
* Any confirmatory run.
* End-to-end abstention and power measurement of `freeze_family` → `assess_family`.
* Review of the SPA adapter (`economic.py`).
* Full-text literature verification (abstracts and bibliographic records only).
* A non-distribution Python test of F18.

## Left for manual cleanup (rm -rf not attempted)

* WSL clones:
  * `/home/wibblebonk/m6cal_final_1318308`
  * `/home/wibblebonk/m6cal` (reused by `run_pilots_wsl.sh`)
  * `/home/wibblebonk/m6cal_prq`
  * `/home/wibblebonk/m6cal_prq_cf1b685`
  * `/home/wibblebonk/m6cal_prq_7805346`
* Windows: the subject clone in the session scratchpad (`...\scratchpad\subject_2db1439`).
