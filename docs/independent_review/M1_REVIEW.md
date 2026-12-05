# Targeted independent review of M1 (for M3 execution work)

Reviewer: Claude (M3 track), 2026-12-06, at commit c158af4. This is an agent review of
code and documents relevant to portfolio execution. It is **not** the outstanding
independent human audit, and it does not re-run M1 campaigns. M1 code was not modified.

## 0. Baseline re-verification (executed in this session)

| Environment | Command | Result |
|---|---|---|
| Windows, new venv `quantlab-claude-m3` (lock-pinned numpy/scipy/pydantic/pytest/hypothesis/ruff, no arch) | `python -m pytest -q -p no:cacheprovider` | `1 failed, 199 passed in 133.25s`; the failure is `test_arch_independent_same_innovations_recursion: ModuleNotFoundError: No module named 'arch'` (results/m3/baseline_windows_pytest.txt) |
| WSL Ubuntu-24.04, new venv `quantlab-claude-m3` from `requirements-linux-oracle.txt`, fresh clone of c158af4 | `python -m pytest -q -p no:cacheprovider` | `200 passed in 24.04s` (results/m3/baseline_linux_pytest.txt) |

The reported "200 passing tests" is reproduced on Linux. The "38 mutations detected"
claim was **not re-executed** here (NOT EXECUTED); it is accepted as reported evidence
with logs in results/m1_final/.

Two failed in-place WSL attempts are kept: `..._gitdir_failure.txt` (worktree `.git`
pointer unreadable by Linux git → `git_state` returned `None`) and
`..._gitdir_env_UNSAFE_run.txt`. The second run exported `GIT_DIR`, and
`test_source_state_includes_uncommitted_source` then failed. Its `git init` had re-initialised the **shared**
repository and written `core.worktree=/mnt/c/Projects/QuantLab-Claude` into
`C:\Projects\QuantLab\.git\config`, breaking the master checkout. The owner authorised
the repair (that line and an empty `.git/branches/` removed; other keys unchanged).

## 1. Findings

Severity: **H** blocks or invalidates M3 work, **M** needs an M3-side safeguard or a
documented limitation, **L** is informational. No H findings.

| # | Sev | Area | Finding | M3 response |
|---|---|---|---|---|
| R1 | M | Latent-state isolation | `SyntheticMarket` carries `ground_truth` and `oracle_state` in the same object as observables; isolation is by convention, via `export_observations` → `Observations`. Any code that holds the market object can read latent state (documented in THREAT_MODEL; not a sandbox). | The M3 adapter splits the market into a strategy-visible panel (returns→prices, signals) and environment-side execution conditions. Strategies only receive `StrategyView`. Tested by invariance to oracle-state changes plus a mutation that leaks oracle state into features. |
| R2 | M | Execution-relevant generator assumptions | M1 provides close-to-close simple **excess** returns only: no prices, opens, volumes, dividends, splits or risk-free rate. | Adapter builds a total-return price from `P_{-1}=100` with cash earning exactly 0 (consistent with excess returns). `next_open` is rejected for M1 data, with no invented opens. Corporate actions are tested on hand fixtures only. |
| R3 | M | M1.8 economic oracle scope | `expected_signal_rule_economics` prices an *unconstrained, signed, notional-target* rule (notional = scale·s_t, rebalanced each period, ignoring price drift of holdings, shorting allowed). A long-only, cash-constrained, share-quantity portfolio is a different rule. | The M1.8 closed forms are not reused as M3 portfolio truth. They are used only to cross-check per-fill cost bills (same notional → same currency cost). |
| R4 | L | M1.8 cost timing | `volatility_rate = k·|r_f|` uses the fill period's realised return, known at the fill close. This is legitimate for an environment-side cost charged at close `f`. It would be look-ahead if a strategy used it before `f`. | Execution conditions are never strategy-visible. |
| R5 | L | Liquidity | `cost_liquidity` produces spreads but no volumes/depth, so liquidity-dependent *quantity* constraints have no M1 ground truth. | Any finite `liquidity_notional` is a configuration assumption, labelled as such. |
| R6 | L | Price positivity | Returns are unbounded below in principle (Gaussian/Student-t). Observed minima in smoke configs: −0.1014 (t₅ null), −0.0770 (GARCH), −0.0571 (SV), far from −1. | Adapter raises on `r ≤ −1` instead of clipping. |
| R7 | L | RNG roles | `cost_liquidity` spawns 6 children while the underlying planted market spawns 4. Verified in this session: `SeedSequence(s).spawn(6)[:4]` has identical spawn keys and state to `spawn(4)`, and roles 4/5 are only used for liquidity. Underlying arrays are unchanged (also tested in M1.8). | None needed. |

## 2. Stationary bootstrap correction (D-037/D-040)

The original M1.3 claim ("preserves ACF up to block length, destroys it beyond") is false
for the stationary bootstrap and correctly replaced. Independent re-derivation: for
the circular stationary bootstrap with restart probability `p`, the index chain has kernel
`K = (1−p)·Shift + p·U` (`U` uniform). It is doubly stochastic, so the uniform start is
stationary. If any restart occurs in `h` steps, the index at `t+h` is uniform and
independent of the index at `t`. Hence
`Cov*(X*_t, X*_{t+h}) = (1−p)^h · γ̂_circ(h)`, an attenuation at every lag with no cutoff.
Checked numerically in this session on a 5-point source by matrix powers of `K`
(h = 1, 2, 3 agree to ≤ 1.2e-16). The implementation (`stationary_indices`) matches
Politis–Romano: uniform first index, restart w.p. `1/L`, circular successor.
M3 does **not** use the bootstrap for inference: the campaign's dependence-aware unit is
the independent seed (§3).

## 3. Statistical calibration failures relevant to M3

* **M1.6 naive OLS stress** (persistent predictor with correlated innovations): rejection
  49/385 = 0.127 at nominal 0.05, Wilson [0.098, 0.164]. Any M3 performance t-statistic
  that assumes i.i.d. returns inherits this kind of failure when strategy P&L is
  serially dependent (for example persistent signals → autocorrelated positions).
* M1.1 small-T elevated null rejection, M1.2 arch α CI coverage ≈ 0.92 and moving-block
  under-rejection remain open.
* **Consequence for M3:** naive Sharpe t-stats are computed only as the *object under
  study* (what a careless researcher would report). Paired campaign inference uses
  independent seeds as the unit, which makes cross-seed means i.i.d. by construction.
  Newey–West statistics are reported with their empirical size on the correct-engine
  null, not assumed calibrated. The M1.6 failure stays recorded and is not relabelled.

## 4. Truth registry

`truth.py`'s `planted_truth` gives gross/net truth only for the abstract linear signal
rule with explicit zero costs, and returns UNRESOLVED otherwise. That is the right default.
M3 portfolios (long-only, normalised, cash-constrained) have **no registry truth**. The
campaign therefore states its own analytical predictions per hypothesis (prereg) and
labels everything else empirical.

## 5. Proposed fixes for integration review (not applied)

1. `tests/integration/test_provenance.py` runs `git init` without isolating the Git
   environment. Proposed fix: pass `env={k: v for k, v in os.environ.items() if not
   k.startswith("GIT_")}` to those subprocesses, so an exported `GIT_DIR` cannot redirect
   `git init` into a real repository. This matters whenever the suite runs in a worktree
   under WSL.
2. `git_state` silently returns `source_sha256=None` when git cannot resolve the
   repository (worktree under WSL). Proposed: also record `git_error` text, so an
   unpinned manifest is diagnosable.
3. Document in THREAT_MODEL that the shared WSL oracle venv's editable install
   points at the master worktree.
