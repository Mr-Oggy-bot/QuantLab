# Claude M6 production-calibration handoff

**Branch:** `agents/claude-m6-production-cal`. Successor checkpoint created from `agents/claude-m6-calibration` at `edd3681`, which is preserved unchanged. Worktree: `C:\Projects\QuantLab-M6Cal`. Lab 0.5.0.

**Subject:** the Codex M6 engine on `integration/m2-m5`.
* Examined first at `2db1439`.
* Examined now at the remediated checkpoint `ffeeae8403f1b52ec781c3558501ca663ecaf5cc`, through public calibration API v1. The evidence/handoff checkpoint is `3da9e74`.

**Not touched:** Codex worktrees and branches, `integration/m2-m5`, master, remotes, shared git configuration. No production code was modified. No merge or push.

**Status:**
* **M6 is NOT accepted.**
* At `ffeeae8`:
  * the prerequisite blockers are independently resolved;
  * the engine matches an independent recomputation exactly, including on shared indices;
  * the exploratory v5 production pilots have been run (development seed, R = 500).
* No confirmatory run. M7 not started.

Main document: [`docs/calibration/M6_PRODUCTION_CALIBRATION.md`](../docs/calibration/M6_PRODUCTION_CALIBRATION.md). The recommendation is in §8. Preregistration proposal (not frozen): [`docs/calibration/PREREGISTRATION_PROPOSAL_M6_C2.md`](../docs/calibration/PREREGISTRATION_PROPOSAL_M6_C2.md).

## History (kept as recorded)

At `2db1439`:
* PRQ-01, PRQ-03 and PRQ-04 were open, and PRQ-05 was new: discovery rows reused with one extra column were assessed, giving adjusted p = 0.0125.
* v5 was gated and NOT EXECUTED.
* The exact replay comparison gave 33 cases, 0 mismatches.

## For the human owner: decisions needed

1. **P-02: family-wide abstention on a structurally zero column (measured, report §3.1).**
   * Through `freeze_family` → `assess_family`, a null family of 20 candidates with T = 300 per partition abstains in 1.000, 0.998, 0.944, 0.462 and 0.026 of replications for A = 1, 2, 3, 5 and 10 instruments. Abstention coincides with "≥ 1 candidate zeroed" in 500/500 per cell.
   * Power for a single true signal is 0 for A ≤ 3.
   * Decide, with Codex, whether a constrained zero fit is a per-hypothesis non-rejection or a family numerical failure. **Until then, no calibration claim covers the `assess_family` path.**
2. **C2 freeze inputs (proposal §1, §5, §10):**
   * confirm (l, q) = (10, 5) and B = 999, which follow rules stated before v5;
   * decide P-08 (below): a report-only short secondary setting, or a declared minimum-n scope;
   * note that if the true per-family rates equalled the pilot point estimates, C2 would pass with probability about 0.44. **That is not a reason to loosen E1 or E2.** Any tolerance discussion must happen before the freeze, with an ADR.
3. **Confirmatory C2:** not authorised by this work. It needs your separate authorisation after review.

## For Codex

* **PRQ-01/03/04/05:** independently resolved at `ffeeae8` (Windows and Ubuntu). The probes are now regression tests.
* **PRQ-06 (Low, fail-closed, new):** F18 compares `os.path.abspath` with `Path.resolve`. On Windows, a tracked file reached through an 8.3 short-path alias (such as the default TEMP) is refused. Probe: `test_f18_tracked_clean_run_through_a_short_path_alias_is_accepted`, a non-strict xfail on win32.
* **P-02:** see above. This is your decision with the owner.
* **P-08 (new):** at n = 250 and N = 1, the engine's FWER on the Stambaugh null (N6) was 0.110 [0.085, 0.140]. D was 0.108, and v4's HAC-normal Holm was 0.054. The mechanism is not established.
* **P-04 (characterised):** at (l, q) = (5, 2), N8 FWER is 0.108. The variance-ratio derivation predicted 0.104, 0.058 and 0.051 for (5, 2), (10, 5) and (25, 12); the observed values were 0.108, 0.062 and 0.058.
* **Cost:** the production call is 54–137× the lab reference per replication, and P_HOLM recomputes the full bootstrap. Not a defect; it is reported in case a shared-bootstrap Holm path is wanted.

## Executed in this session (each with its recorded output)

| What | Command | Result line | File |
|---|---|---|---|
| Prerequisite probes, Windows (long TEMP) | `python -m calibration_lab.prereq OUT ffeeae8…` (lab ebcfc8b) | `10 failed, 24 passed` (10 strict XPASS: PRQ-01 ×4, PRQ-05 ×4, PRQ-03 ×2) | `prereq_probes_windows_ffeeae8_labebcfc8b_longtemp.txt` |
| Same, default 8.3 TEMP | same | `9 failed, 23 passed, 2 xfailed` (PRQ-06) | `prereq_probes_windows_ffeeae8_labebcfc8b.txt` |
| Prerequisite probes, Ubuntu/WSL2 | WSL clone | `8 failed, 26 passed` (8 strict XPASS: PRQ-01 ×4, PRQ-05 ×4; F18 passes) | `prereq_probes_linux_ffeeae8_labebcfc8b.txt` |
| Probes after conversion, Windows | `python -m calibration_lab.prereq OUT ffeeae8…` (lab 78fe96c) | `34 passed, 1 xfailed`, PYTEST_EXIT 0 | `prereq_probes_windows_ffeeae8_lab78fe96c.txt` |
| Exact comparison, attempt 1 | `python -m calibration_lab.compare_production` | `48 mismatches` (elementwise t\* metric; see D-CAL-10) | `production_comparison_ffeeae8_attempt1_elementwise_tstar.txt` |
| Exact comparison | same (lab 56a6cbe) | `KERNEL CHECKS mismatches=0`; `RESULT 81 end-to-end cases, 0 mismatches` | `production_comparison_ffeeae8_lab56a6cbe.txt` |
| P-02 end to end | `python -m calibration_lab.e2e_abstention OUT 500` (lab 1bdce9b) | table above; wall 3412.5 s | `e2e_abstention_ffeeae8_lab1bdce9b.txt` |
| v5 pilots | `run_production_pilots_wsl.sh 1bdce9b ffeeae8… <batch> <6 configs>` | 6 runs, all `EXIT 0`, `DONE` | `experiments/claude_m6_calibration/batch_v5_1bdce9b/` |
| v5 analysis | `tabulate`, `run_summary`, `paired`, `cost`, C2 plug-in | see report §5–§6 | `pilot_v5_*`, `c2_plugin_acceptance_b664153.txt` |
| Final checks, clean WSL clone at 78fe96c | `ruff check` / `ruff format --check src tests calibration_lab`; `PYTHONPATH=src pytest`; lab tests with and without subject | `All checks passed!`; `155 files already formatted`; `382 passed`; `111 passed, 1 skipped` (subject ffeeae8); `105 passed, 7 skipped` (no subject) | `final_checks_wsl_78fe96c.txt` |
| Mutation suite at 78fe96c | `python -m calibration_lab.mutation OUT 78fe96c` | `RESULT killed 29/29 applicable (29 defined)` | `mutation_78fe96c.txt` |

## How to resume

* **Exact comparison:** `PYTHONPATH=<clean subject clone>/src python -m calibration_lab.compare_production`
* **Probes:**
  * Windows: `python -m calibration_lab.prereq OUT COMMIT`
  * Linux: a fresh WSL clone.
* **Pilots:** `bash calibration_lab/run_production_pilots_wsl.sh <lab commit> <subject commit> <OUT> <configs>`
  * Changing `subject_commit` is a new config commit.
* **Analysis:**
  * `python -m calibration_lab.run_summary OUT C,D,P,P_HOLM <run dirs>`
  * `python -m calibration_lab.paired OUT LABEL=<records>:ARM,<records>:ARM`
  * `python -m calibration_lab.cost OUT <batch>`
  * The per-replication `records.jsonl` files are git-ignored. Each manifest pins `records_sha256`, so the records can be regenerated from (commit, config, seed).

## NOT EXECUTED

* Any confirmatory run (not authorised). M7.
* Under the production engine: stress families S1–S3; alternatives A2, A4, A5, A7 and A8; a declared-span-4 N8 setting.
* C on the v5 short markets (market identity with v4 short is not verified by record comparison).
* A standalone microbenchmark outside the harness.
* Review of the SPA adapter (`economic.py`).
* Full-text literature verification.
* A non-distribution Python test of F18.

## Left for manual cleanup (rm -rf not attempted)

* WSL:
  * `/home/wibblebonk/m6cal`
  * `/home/wibblebonk/m6cal_final_1318308`
  * `/home/wibblebonk/m6cal_final_78fe96c_20261206T150421`
  * `/home/wibblebonk/m6cal_prq`
  * `/home/wibblebonk/m6cal_prq_7805346`
  * `/home/wibblebonk/m6cal_prq_cf1b685`
  * `/home/wibblebonk/m6cal_prq_ebcfc8b`
  * `/home/wibblebonk/m6cal_tests`
  * `/home/wibblebonk/m6prod_1bdce9b_20261206T114632` (holds the v5 `records.jsonl`, about 66 MB)
* Windows:
  * the scratchpad subject clones (`subject_2db1439`, `subject_ffeeae8`);
  * a stray 2-byte untracked file named `--help` in the worktree root, created by an earlier command in this track. It is not evidence.
