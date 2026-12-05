# M3 provisional audit — accounting, execution and backtesting (synthetic data only)

**Status: M3 PROVISIONALLY IMPLEMENTED on synthetic data. Final M3 acceptance is NOT
CLAIMED.** D-M3-01 makes final acceptance depend on verified M2 data integration,
which has not been done. Branch `agents/claude-m3`; nothing has been merged or pushed.

## 1. Acceptance criteria (docs/ACCEPTANCE_CRITERIA.md §M3) against evidence

| Criterion | Evidence | Status |
|---|---|---|
| Two independent P&L implementations agree to 1e-12 on randomized portfolios | `tests/backtest/test_oracle_agreement.py`: 60-digit `decimal` oracle (`evaluation/accounting_oracle.py`, AST-checked to import neither `quantlab.backtest` nor numpy). It covers 40 randomized seeds and branch cases (lots, participation cap, splits, dividends, untradable days, next_open). Tolerance reading: D-M3-03 | met locally. **The 1e-12 absolute-at-capital-1 reading needs human review** |
| Closed-form cases exact (constant weights, single trade, cost-only) | `tests/backtest/test_accounting_handcalc.py` | met locally |
| Execution-delay semantics tested | `tests/backtest/test_timing_and_leakage.py` (delay 0–3 first-earned return, future-invariance, read-only views, M1.8 cost cross-check) | met locally |
| Purging/embargo property tests | `tests/backtest/test_splits.py` | met locally |
| Mutation evidence (AGENTS §7) | `scripts/m3_mutation_check.py` → `ALL MUTANTS DETECTED`, 12/12 `[DETECTED]` lines (`results/m3/mutation_check_windows.txt`) | met locally |

## 2. Verification commands at the checkpoint

| Command (Windows venv `quantlab-claude-m3`) | Result line | File |
|---|---|---|
| `python -m ruff check src tests` | `All checks passed!` | results/m3/final_windows_ruff.txt |
| `python -m ruff format --check src tests` | `84 files already formatted` | same |
| `python -m ruff check scripts/m3_*.py` | `All checks passed!` | same |
| `python -m pytest -q -p no:cacheprovider` | `2 failed, 304 passed in 173.06s (0:02:53)` | results/m3/final_windows_pytest.txt |
| `python scripts/m3_mutation_check.py` | `ALL MUTANTS DETECTED` (12/12) | results/m3/mutation_check_windows.txt |
| Linux (WSL Ubuntu 24.04) clean clone of `e4e6e02` via `scripts/m3_wsl_run.py`: `python -m pytest -q -p no:cacheprovider` | `306 passed in 27.59s` | results/m3/final_linux_pytest.txt |
| same clone: `python -m ruff check src tests` | `All checks passed!` | results/m3/final_linux_ruff_check.txt |
| same clone: `python -m ruff format --check src tests` | `84 files already formatted` | results/m3/final_linux_ruff_format.txt |
| first Linux ruff attempt (a quoted compound command, which the runner does not support) | `EXIT: 127` (`python` not found); retained, not a code result | results/m3/final_linux_ruff.txt |

The two Windows failures are mandatory oracle tests that fail rather than skip when
their package is missing. `statsmodels` and `arch` are blocked by Windows Application
Control (M1.2 record). Both ran in WSL at the baseline. The Linux run is the check of record.

## 3. Phantom Alpha pilot v2 — results

Run `20261205T213529655911Z_m3_phantom_alpha_pilot_v2`.
- Preregistration: docs/M3_PHANTOM_ALPHA_PREREGISTRATION.md (with the budget-only amendment). Config SHA-256 `f840c228…59fb11a` matches the manifest.
- Provenance: commit `a272307`, clean tree. Wall time 2978 s against the 7200 s budget; 2688 s CPU.
- Data: 6000 records. The `dataset_sha256` matches.
- Classification: **exploratory**, synthetic only.

**Independent verification:** `python scripts/m3_verify_phantom_alpha.py <run> configs/m3_phantom_alpha_v2.json`
uses only json, numpy and scipy, and does not import quantlab. It reproduced all 16
decisions. The means are identical (max difference 0.0) and the t-statistics agree
within 2.3e-13 (`results/m3/phantom_alpha_v2_independent_verification.txt`).

### Primary hypotheses (one-sided paired t, R = 200, α = 0.05/16)

| ID | Effect (variant − correct) | Mean diff | t | Seeds > 0 | Decision | Nature |
|---|---|---|---|---|---|---|
| H1a | look-ahead, momentum Sharpe, null | +29.76 | 655 | 200/200 | supported | positive control |
| H1b | look-ahead, momentum Sharpe, planted | +29.71 | 651 | 200/200 | supported | positive control |
| H2a | cost omission, equal-weight ann. mean, null | +0.00179 | 2368 | 200/200 | supported | positive control |
| H2b | cost omission, signal-tilt, null | +0.1188 | 426 | 200/200 | supported | positive control |
| H2c | cost omission, momentum, null | +0.3515 | 1518 | 200/200 | supported | positive control |
| H2d | cost omission, equal weight, planted | +0.00179 | 2390 | 200/200 | supported | positive control |
| H2e | cost omission, signal tilt, planted | +0.1188 | 426 | 200/200 | supported | positive control |
| H2f | cost omission, momentum, planted | +0.3511 | 1515 | 200/200 | supported | positive control |
| H3 | instantaneous (delay 0), signal-tilt Sharpe, planted | +0.124 | 11.75 | 168/200 | supported | informative |
| H4a–f | retrospective weights, ann. mean | +0.0108 … +0.0159 | 467–1103 | 200/200 each | supported (all six) | positive control (exact identity) |
| H5 | planted − null, signal-tilt Sharpe, correct engine | +1.115 | 299.5 | 200/200 | supported | informative |

Positive controls are defects whose sign is fixed per seed by construction: look-ahead
momentum earns max(r,0), omitted costs are strictly positive, and the retrospective bias
is ≥ 0. Their support shows that the harness detects these defects, not that anything
was discovered. Several one-sided p-values print as 0 because they fall below float64's
smallest value.

### Findings to preserve (including negative and unexpected ones)

1. **Planted predictability is almost entirely consumed by costs.** For signal tilt at
   delay 1 on the planted DGP, the mean net Sharpe is **+0.050** and the mean
   annualised net return is +0.0055. The NW positive-discovery rate is 17/200. The same
   strategy on the null scores Sharpe −1.07, so H5's +1.12 difference is mostly the
   *avoided loss*, not a profitable strategy. The planted ρ = 0.05 signal is real (H5)
   but economically marginal under 10 bp costs and daily rebalancing.
2. **Cost omission manufactures apparent alpha.** Planted signal tilt rises to a mean
   Sharpe of +1.085, with 152/200 seeds giving a "significant" NW discovery (correct
   engine: 17/200). On the null DGP, cost omission takes signal tilt from Sharpe −1.07 to
   −0.03, and momentum from −3.06 to −0.02.
3. **One-period look-ahead is catastrophic.** Momentum reaches Sharpe ≈ +26.7 with
   max drawdown ≈ 0.002 and 200/200 discoveries on *both* DGPs. It reverses the strategy
   ranking: momentum ranks first in 100% of seeds; Kendall τ versus correct is −0.33 on
   the null and −0.48 on the planted DGP.
4. **Retrospective weights produce small but systematic gains.** The equal-weight bias is
   +0.01585 per year on the null, matching the preregistered approximation of 0.0159 per
   year. Null false discoveries rise from 8/200 to 14/200 (NW).
5. **Instantaneous execution (delay 0) helps only where there is predictability.**
   Planted signal tilt gains +0.124 Sharpe (H3). Null signal tilt shows Δ = +0.002 (two-sided p = 0.85).
6. **Unexpected secondary result, no decision:** return momentum under instantaneous
   execution shows ΔSharpe +0.079 (two-sided p = 0.0044, null DGP) and +0.074 (p = 0.0065,
   planted). The annualised mean difference is not significant (p = 0.85 and 0.70). The
   Sharpe change comes from volatility acting on a **negative** Sharpe (−3.06): higher
   volatility makes a negative Sharpe less negative. Neither result passes a Bonferroni
   correction over the 48 secondary tests. It is recorded as a caution: comparing
   Sharpe ratios is not a monotone performance comparison when the ratios are negative.
7. **Size of the naive and NW mean tests on gross null returns:** 10–13 rejections out of 200 for each
   strategy and test. All lie inside the preregistered Binomial band [2, 21]. This design has no
   serial dependence, so it does **not** rehabilitate the naive test (the M1.6 failure stands).
8. **Look-ahead on equal weight and signal tilt** has no detectable effect (equal weight is
   identical; signal tilt Δ = −0.0025 and −0.004, p ≥ 0.75), as predicted.

### Attempt history (all retained)

| Run | Outcome |
|---|---|
| `…211609568814Z_…_v1_smoke` | R = 2 smoke run; decides nothing |
| `…212413534862Z_…_v1` | refused: dirty tree (stdout redirected into the repo) |
| `…212433700613Z_…_v1` | aborted: tracemalloc overhead of about 25× |
| `…212735665615Z_…_v1` | aborted: budget-infeasible at 21 seeds; not analysed |
| `…213529655911Z_…_v2` | completed. This run is the one analysed above |

## 4. Defects found by independent checks and fixed before any campaign

The defects were found by the oracle or by property tests (D-M3-04):
- dust buys of about 1e-18 shares, each of which would pay a full fixed fee;
- a Sharpe of about 1.2e17 for a constant series.

The decimal oracle replaced an exact-`Fraction` oracle that was too slow (D-M3-03).

## 5. Checklist (docs/independent_review/M2_M3_M4_M5_INTEGRATION_REVIEW.md §C)

* Evidence integrity:
  * The ledger diff has only added lines (checked with `git diff`: 0 removed lines).
  * All failed and aborted runs are retained.
  * The preregistration hash, the v1→v2 config diff (`budget`, `preregistration_id`, `amends` only) and the dataset hash were verified.
* Statistics:
  * Recomputed independently.
  * The decision rule was applied as registered.
  * Thresholds and hypotheses are unchanged.
* Boundaries:
  * The defect allowlist is AST-tested.
  * Adapter test: strategies never receive `oracle_state` or ground truth.
  * No sealed access.
  * No edits to the Codex worktree. Codex branches were read with `git show`.
  * No merges or pushes.
* Not done:
  * human review;
  * other-machine reproduction;
  * peak memory measurement (`NOT MEASURED`, D-M3-07);
  * a full code review of M5.

## 6. Open items and limitations

* **M2 integration (blocks final acceptance).** The session→period map, availability
  placement, ActionCoverage refusal, delisting and currency handling are open. See the
  integration review §1–3.
* **Shared numerical feasibility policy (unresolved).** M4 `_checked` accepts weight sums
  off by up to 1e-9. M3 rejects Σw > 1 + 1e-12 and never renormalises. A target summing
  to 1 + 5e-10 passes M4 and raises `InfeasibleAllocation` in M3. No policy has been agreed;
  M3 behaviour is unchanged.
* **Abstention semantics (unresolved).** M3 has two forms: `None` (no new orders;
  pending orders stand) and an explicit target (zeros mean liquidation). It cannot
  express per-asset abstention. A shared definition of "abstain", "liquidate" and "zero
  exposure" is needed before any M4/M5 bridge.
* Phantom Alpha covers a single parameter point, Gaussian innovations, long-only
  strategies and assumed costs. It does not test heavy tails, regimes, lots or participation caps.
  H3 had no prior power calculation.
* Eighteen failure modes are not covered by the current mutants (review §B). Examples:
  split adjustment of pending orders, sizing that ignores pending orders, delisting.
* rf = 0, no financing or borrow, no pay-date dividend timing, no market impact
  calibrated to data.
