# M1.4 hidden Markov market acceptance

Execution subgate met locally; overall M1 remains open. Prerequisite SV gate
164dd22. New regime_market@1.0.0 supports configurable transition probabilities,
state means, cross-asset covariance, coefficient patterns and within-state signal
decay. Regime labels, ages and effective coefficients remain oracle-only.

Executed Linux commands:

* `python -m ruff check src tests` -> `All checks passed!`
* `python -m ruff format --check src tests` -> `47 files already formatted`
* `python -m pytest -q -p no:cacheprovider` -> `155 passed in 55.95s`
* `python scripts/mean_pilot.py configs/m1_4_regime_mean.json` -> `MEAN PILOT ACCEPTED`

`python scripts/mutation_check.py` (Windows numerical environment) ->
`ALL MUTANTS DETECTED`. New wrong covariance orientation, wrong transition row,
omitted decay and future-emission filtering mutants each fail the named independent
covariance, transition-count, decay or scalar-Bayes checks. Prior mutants remain
detected. Logs: results/m1_4/{ruff,format,pytest,mean_pilot,mutations}_initial.txt.
No threshold or tolerance was loosened after observing output.

Pilot `20261205T181651701068Z_m1_4_regime_mean_v1`: four targeted covariance-regime cases with 385 independent
replications each. All null size, CI coverage and planted-power criteria met the
fixed preregistration. Every hypothesis, failure to reject and its data hashes are
retained. Independent ledger rederivation: results/m1_4/ledger_verification.json.
Smoke `20261205T181915345971Z_m1_4_regime_smoke_fd8d220b` verified. Per-run manifests record code hashes,
dirty exploratory status, environment, configuration, seeds, outputs and timings.

Performance from the pilot manifest: wall 25.4207971 seconds,
CPU 22.424394821 seconds, peak working set 108908544 bytes.
All cases respected their pilot limits. One BLAS thread per serial pilot; test and
mutation processes used bounded concurrency.

Independent evidence: scalar DGP reconstruction; transition counts and stationary
occupancy; state-conditional multi-asset covariance; geometric durations; all four
coefficient patterns; one-state decay; nonunique stationary truth abstention;
scalar Bayes forward recursion and prefix invariance. Opposite-sign coefficients
can cancel signal-only marginal mean prediction while filtered history conveys
state information. Coefficient presence is not a universal truth label.

The true-parameter forward filter is evaluation-only and exact for decay=1.
It is not a research feature provider. General state-age filtering for decay!=1
is unresolved and raises explicitly. No smoothed state labels or hidden breakpoints
are exported. Age zero is an initialization convention; age-based stationary
statements are labelled limits. Nonzero state means can create return-history
predictability even with zero signal coefficients; mean-null cases use zero means.
No strategy, costs, economic-advantage or novelty claim. Remote CI/human audit
remain unexecuted. No later generator started before this subgate.

Every numeric pilot result below traces to the run above; intervals are Wilson 95%.

| Case | True slope | Rejection [CI] | Coverage | Bias | RMSE |
|---|---|---|---|---|---|
| 0 | 0.0 | 0.0494 [0.0318,0.0758] | 0.9506 | 4.5251387e-06 | 0.00028338421 |
| 1 | 0.001 | 0.9506 [0.9242,0.9682] | 0.9584 | -1.3534172e-05 | 0.00027221056 |
| 2 | 0.0 | 0.0416 [0.0257,0.0664] | 0.9584 | 2.1659321e-06 | 0.00029131399 |
| 3 | 0.001 | 0.9273 [0.8969,0.9492] | 0.9455 | -2.6481705e-05 | 0.00028751596 |
