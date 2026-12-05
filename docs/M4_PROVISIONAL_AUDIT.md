# M4 provisional implementation audit

**M4 PROVISIONALLY IMPLEMENTED.** D-052 authorizes parallel mathematical
implementation and bounded synthetic research. Formal M2 source validation,
M3 execution acceptance and M4 integration and acceptance remain open.

The authorization and original specification were committed as `bac8b6c` before
implementation. `836c5f4` contains the numerical modules, independent references,
adversarial tests and committed pilot design. The model contracts and derivations
are in [M4 research specification](M4_RESEARCH_SPECIFICATION.md). The allocation
and execution bridge is described in [M4 handoff](../coordination/CODEX_M4_HANDOFF.md).

| Area | Implemented scope and independent evidence |
|---|---|
| Alpha | Time-series and cross-sectional momentum, return reversal, volatility scaling, risk-adjusted ranking, observable factor controls, nested regression, Pearson and Spearman IC, conditional strata and matched-horizon decay. Unit checks compare coefficients with a known linear model and verify both M1 synthetic and M2 witnessed, delayed-label input boundaries. |
| Volatility | Rolling historical variance, EWMA, GARCH, EGARCH, GJR, daily-proxy HAR and ridge. Forecasts use matched one-step targets. Installed `arch` recursions were independently compared at fixed parameters. The HAC forecast comparison was independently checked on a finite loss sequence and stressed in the synthetic pilot. |
| Fixed income | Hypothetical fixed-rate cash flows, YTM, duration, convexity, DV01, discount/spot/forward rates, parallel and maturity-specific shocks, and Nelson–Siegel. Closed forms, finite differences, inversion properties and independently generated spot curves were verified. |
| Portfolio | Equal, minimum variance, mean–variance, covariance shrinkage, risk budgeting and volatility targeting. Diagonal and constrained analytic/KKT examples, covariance checks, and an independent active-set enumeration were used. Outputs are target weights and feasibility diagnostics. |

## Executed verification

Commands ran in the approved isolated WSL2 oracle environment with one BLAS
thread against `836c5f4`. [Complete command output](../results/codex_m4/20261205T213950Z).

| Command | Observed result |
|---|---|
| `python -m ruff check src tests` | `All checks passed!` |
| `python -m ruff format --check src tests` | `78 files already formatted` |
| `python -m pytest` | `236 passed in 25.41s` |
| `python -m pytest -q tests/test_m4_arch.py` | `3 passed in 1.25s` |
| `timeout 90s python scripts/m4_mutations.py` | `M4 MUTANTS DETECTED: 11/11` |
| `timeout 185s python scripts/m4_pilot.py` | `M4 PILOT RECORDED`; 499 hypothesis ledger records, 1.988 seconds wall time |

An early focused `python -m pytest -q tests/test_m4_research.py tests/test_m4_arch.py`
returned `1 failed, 16 passed in 10.47s`. A perturbed future suffix pushed the
EGARCH log variance outside its representable range and the batch discarded the
eligible prefix. The filter now preserves valid forecasts and explicitly abstains
at subsequent origins. The focused rerun returned `17 passed in 6.15s` before the
calendar-factor regression test was added. The full suite includes that test.

The first run was `20261205T214058649935Z_m4_baselines_v1`. A clean replay at
`836c5f4` reproduced all 499 non-timing hypothesis records exactly, including the
adverse calibration. Both hypothesis hashes were verified.
[Replay receipt](../results/codex_m4/20261205T214157Z/reproducibility.txt).

## Registered synthetic findings

Results below trace to the [original run manifest](../experiments/codex_m4/20261205T214058649935Z_m4_baselines_v1/manifest.json)
and [individual hypothesis receipts](../experiments/codex_m4/20261205T214058649935Z_m4_baselines_v1/hypotheses.jsonl).
Replay commands and thresholds are in the [pilot protocol](M4_PILOT_PROTOCOL.md)
and [commit-pinned registration](../campaigns/m4_baselines_v1/prereg.toml).

- **Predictive recovery.** Mean holdout Pearson IC was `0.3651` against a planted
  `0.35`. The mean fitted slope was `0.00655` against `0.00700`. Adding the signal
  reduced mean holdout MSE by `5.31e-5`. On the null, mean holdout IC was `0.03075`
  and adding the signal increased mean MSE by `2.52e-6`. The independent scalar OLS
  test rejected in `24/24` planted and `2/24` null paths. The null interval is too
  wide to establish nominal size in this pilot.
- **Volatility regimes.** All seven models returned 600 eligible one-step
  forecasts per model across the three paths. Gaussian GARCH had the lowest
  pooled mean QLIKE point estimate at `-7.3634`. Ridge had the lowest high-state
  mean QLIKE point estimate at `-4.7031`. HAR had the lowest pooled MAE at
  `0.00032667`. State-level raw QLIKE includes a variance-scale term. Compare
  models within the same state using equal-weight means across paths. The
  reported rankings are descriptive.
- **Gaussian likelihood under misspecification.** Under paired Gaussian and
  Student innovations, estimated GARCH shock response varied across the three
  seeds, reaching near zero in both families on seed `42002` despite a true
  response of `0.10`. Average proxy QLIKE was `-8.4482` and `-8.5023` respectively.
  Each value describes its own DGP and target realization. The small comparison
  does not distinguish finite-sample identification from a distribution effect.
- **HAC calibration failure.** At the registered bandwidth `8`, the iid case
  rejected `4/64` nulls, leaving size inconclusive. With AR(1) coefficient `0.5`,
  it rejected `8/64` nulls and `49/64` shifted alternatives. The null Wilson
  interval was approximately `[0.0647, 0.2277]`, above the nominal `0.05` at its
  lower endpoint. Mean estimated long-run variance was `2.2699` against the
  analytical `3.0`. Both registered sensitivity bandwidths also failed size in
  this design. No nominal DM significance is claimed for the regime pilot.
- **Curve recovery.** All three identified curves passed the fixed criteria.
  The largest spot error was `3.32e-12` and the largest decay error `1.81e-8`.
  The flat curve correctly abstained because it does not identify decay.
- **Covariance sensitivity.** Across the 12 registered samples, mean true
  variance ratios to the oracle minimum were `1.0561`, `1.0676`, and `1.1130`
  at shrinkage intensities `0`, `0.5`, and `1`. Shrinkage toward the diagonal
  worsened mean oracle variance in this fixture. It did not support an
  improvement claim.

Per-origin bias, MSE, MAE, calibration intercept/slope and failure/coverage
diagnostics are retained with each path. The largest cumulative fit time across
the three regime-path fits was `0.073 s` for GARCH on this run. Driver runtime is
measured on one environment and excludes checkout and test time. The observed
variance proxy uses daily squared synthetic innovations. No intraday data was
used.

## Remaining dependencies

The approved M3 integration contract must resolve session-to-period mapping,
instrument order, availability provenance, incompatible leverage targets, missing
scores and abstention. Runtime execution tests and economic claims are pending.
The M2 market-data contract and protected evidence remain at the preserved
checkpoint. Live vintage, licensed real-return and sealed-partition `NOT EXECUTED`.
NSS and XGBoost remain optional. The single-step models, pilot-scale inference,
identified synthetic curves, and explicit long-only allocation constraints are
the validated scope of the implementation.
