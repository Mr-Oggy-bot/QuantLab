# M1.5 structural-break acceptance

Subgate met; prerequisite regime commit 61254f5. Overall M1 remains open.
Executed in approved Linux Python environment:

* `python -m ruff check src tests` -> `All checks passed!`
* `python -m ruff format --check src tests` -> `49 files already formatted`
* `python -m pytest -q -p no:cacheprovider` -> `165 passed in 74.70s (0:01:14)`
* `python scripts/mean_pilot.py configs/m1_5_break_mean.json` -> `MEAN PILOT ACCEPTED`
* `python scripts/mutation_check.py` (Windows numerical path) -> `ALL MUTANTS DETECTED`

Full logs: results/m1_5/*_initial.txt. Omitted break, omitted gradual transition
and one-period-early break each fail their independent degradation/timing checks.
All earlier mutants remained detected. Independent scalar construction, future-event
prefix invariance, gradual factor covariance and law-mixture moments, parameter
validation and controlled post-break degradation passed. No statistical threshold
changed. No fitted detector, strategy engine or production backtester was added.

Pilot `20261205T182658006356Z_m1_5_break_mean_v1` retained every hypothesis in four abrupt/gradual null/planted
configurations with 385 replications each. All preregistered size, coverage and
power criteria met. The lower observed null rejection rate in the gradual case
and all intervals remain evidence, not discarded results. Independent ledger
rederivation: results/m1_5/ledger_verification.json.

Performance from this manifest: wall 26.965037605000003; CPU 23.520165118
seconds; peak working set 109305856 bytes. Per-case pilot
limits respected; serial BLAS=1. Breakpoints and paths are oracle-only. Covariance
is derived from interpolated B,Q,d, not assumed linear. Gradual distribution changes
are mixtures. Costs/economic usability and research break detection are unresolved.

All following numbers trace to this run; brackets are Wilson 95% intervals.

| Case | Slope | Rejection [CI] | Coverage | Bias | RMSE |
|---|---|---|---|---|---|
| 0 | 0.0 | 0.0390 [0.0238,0.0633] | 0.9610 | -1.8252972e-05 | 0.0001993578 |
| 1 | 0.001 | 0.9974 [0.9854,0.9995] | 0.9403 | 1.0969517e-05 | 0.00020580494 |
| 2 | 0.0 | 0.0234 [0.0123,0.0438] | 0.9766 | -5.1853706e-06 | 0.00019327394 |
| 3 | 0.001 | 0.9974 [0.9854,0.9995] | 0.9221 | -2.0471039e-06 | 0.00022007549 |
