# M1.6 correlated-innovation generator and bias diagnosis

Subgate met for generator correctness and preregistered diagnosis. Naive inference
FAILED nominal calibration in the stress case. Overall M1 remains open.
Prerequisite structural commit: 6d5cbc8.

Executed Linux checks:

* `python -m ruff check src tests` -> `All checks passed!`
* `python -m ruff format --check src tests` -> `51 files already formatted`
* `python -m pytest -q -p no:cacheprovider` -> `172 passed in 64.74s (0:01:04)`
* `python scripts/m1_6_bias_pilot.py` ->
  `BIAS BENCHMARK ACCEPTED; NAIVE STRESS CALIBRATION FAILURE RETAINED`

`QUANTLAB_MUTATION_PREFIX=correlated_ python scripts/mutation_check.py`
-> `ALL MUTANTS DETECTED`: removed innovation correlation and a future innovation
in the signal fail independent covariance/forward-null/reference checks. Unchanged
prior mutation evidence remains in its accepted subgate logs. Full current suite
was still executed; no prior statistical threshold changed.

Pilot `20261205T183609516704Z_m1_6_bias_v1`, four cases with 385 independent replications each.
True beta=0 in the stress case: naive rejection 49/385=.1272727273, Wilson 95%
[.0976249777,.1642850026]; CI coverage .8727272727. These are retained failures
of the nominal .05/.95 procedure, not discoveries. Mean estimated slope bias
.00083680453 is positive; the bias-link residual mean is .0000223658161 with MC SE
.0000186382419. The exact bias-link expectation check met its fixed 7-SE bound.
Control rejection 19/385=.04935064935; planted power 385/385 with Wilson lower
bound .9901207581. Every hypothesis is retained; independent ledger rederivation
is recorded in results/m1_6/ledger_verification.json.

Independent raw-innovation recursion, stationarity/innovation covariance, null
forward IC and pathwise intercept-OLS decomposition passed. A biased coefficient
estimate is not a nonzero conditional mean: E[r_(t+1)|F_t]=mu+beta*x_t remains
zero in the null. No bias-corrected research inference method is introduced.

Performance from the same manifest: wall 12.820757175999997 seconds;
CPU 9.435630767 seconds; peak 108990464 bytes.
All pilot limits respected; BLAS=1. Logs: results/m1_6/*_initial.txt.

Reference scope: Stambaugh (1999), NBER Technical Working Paper 0240,
DOI 10.3386/t0240, publisher record/abstract verified at
https://www.nber.org/papers/t0240 . The primary-paper indexed Proposition 4 was
checked; full PDF opening failed, so no full-paper review is claimed. The exact
sample-path identity here is independently derived and tested. No unverified
first-order bias approximation or economic/novelty claim is made.

Every following number traces to this pilot; intervals are Wilson 95%.

| Objective | True beta | Rejection [CI] | Coverage | Bias | RMSE | AR bias |
|---|---|---|---|---|---|---|
| control | 0.0 | 0.0494 [0.0318,0.0758] | 0.9506 | 4.5515025e-05 | 0.00082685139 | -0.016880876 |
| stress | 0.0 | 0.1273 [0.0976,0.1643] | 0.8727 | 0.00083680453 | 0.0013096661 | -0.018007918 |
| diagnostic | 0.0 | 0.0519 [0.0339,0.0789] | 0.9481 | 2.5134343e-05 | 0.00034955738 | -0.0031081567 |
| power | 0.001 | 1.0000 [0.9901,1.0000] | 0.9584 | 1.3232221e-05 | 0.00019731939 | -0.0010756556 |
