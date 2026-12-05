# M1.3 stochastic volatility acceptance

Subgate met locally; overall M1 remains open. Preceding gates: c64155b GARCH,
f280e66 byte-fidelity remediation. New stochastic_volatility@1.0.0 uses six
independent PCG64 streams, recorded explicitly in its smoke manifest.

Executed in approved isolated Linux environment:

* `python -m ruff check src tests` -> `All checks passed!`
* `python -m ruff format --check src tests` -> `44 files already formatted`
* `python -m pytest -q -p no:cacheprovider` -> `139 passed in 60.34s (0:01:00)`
* `python scripts/mean_pilot.py configs/m1_3_sv_mean.json` -> `MEAN PILOT ACCEPTED`

`python scripts/mutation_check.py` (Windows, no blocked native oracle import)
-> `ALL MUTANTS DETECTED`. New future-driver and omitted-persistence mutants
fail both Gaussian and Student independent scalar-recursion cases. Prior mutants
remain detected. Logs: results/m1_3/{ruff,format,pytest,mean_pilot,mutations}_initial.txt.

Pilot run `20261205T180338166537Z_m1_3_sv_mean_v1`: six targeted cases, 385 independent replications
per case. Every evaluated hypothesis is retained. Null size, mean CI coverage and
planted-power lower bounds met fixed preregistered criteria; no thresholds changed.
The leveraged null's observed rejection rate is elevated relative to .05; keep its
uncertainty rather than treating the wider fixed acceptance band as proof of
uniform nominal size. Independent ledger rederivation and smoke verification are
in results/m1_3/ledger_verification.json. Smoke `20261205T180619627165Z_m1_3_sv_smoke_16f23681`.

Performance from the same pilot manifest: wall 44.118483548 seconds;
CPU 42.129015706000004 seconds; peak working set 107126784 bytes.
Per-configuration limits respected. Cases ran serially with one BLAS thread;
independent test/mutation processes overlapped under bounded concurrency.

Independent evidence includes scalar recursion, stationary Gaussian/t variance,
Gaussian fourth-moment long-run variance bound, conditional lognormal expectation,
causal leverage correlation, deterministic constant-vol boundary and leakage checks.
Observable-history conditional variance generally requires filtering and is not
assigned the oracle latent-state expression. Student nu=8 has infinite eighth
moment; no finite-variance sample-fourth-moment SE is asserted. Leverage parameter
is a Gaussian-driver correlation, with Student standardized-return correlation
separately derived. Cost assumptions and economic truth remain unspecified.
No latent simulator state enters the research interface. No literature novelty or
real-market claim. Remote CI and independent human audit remain unexecuted.

Every numeric pilot result below traces to the run above. Intervals are Wilson 95%.

| Case | Innovation | Leverage | True slope | Rejection [CI] | Coverage | Bias | RMSE |
|---|---|---|---|---|---|---|---|
| 0 | gaussian | 0.0 | 0.0 | 0.0545 [0.0359,0.0819] | 0.9455 | -7.153513e-06 | 0.00020200448 |
| 1 | gaussian | 0.0 | 0.001 | 1.0000 [0.9901,1.0000] | 0.9506 | 1.0264989e-05 | 0.0001977878 |
| 2 | student_t | 0.0 | 0.0 | 0.0494 [0.0318,0.0758] | 0.9506 | -1.3416542e-05 | 0.0002046624 |
| 3 | student_t | 0.0 | 0.001 | 0.9974 [0.9854,0.9995] | 0.9532 | -1.4261444e-05 | 0.00021074363 |
| 4 | gaussian | -0.6 | 0.0 | 0.0727 [0.0508,0.1031] | 0.9273 | -1.7226511e-05 | 0.00020455473 |
| 5 | gaussian | -0.6 | 0.001 | 1.0000 [0.9901,1.0000] | 0.9636 | -9.9116359e-06 | 0.00020190159 |
