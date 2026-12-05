# M4 baseline pilot registration

The [committed design](../campaigns/m4_baselines_v1/prereg.toml) fixes all inputs.
This is one exploratory synthetic pilot, executed serially with one BLAS thread.
No real, discovery or sealed data enters the pilot. Comparisons describe the
registered cases. Outcomes of every seed and configured model are recorded.

From a clean checkout of the commit containing the run's design, with QuantLab
installed in the approved WSL2 environment, execute:

```sh
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
timeout 185s python scripts/m4_pilot.py
```

The runner appends a registration event before evaluation and preserves the
per-hypothesis JSONL, run manifest and completion event under `experiments/codex_m4`.

- **Alpha recovery.** Use paired M1 null and planted Gaussian markets with
  independent signals over time, one planted signal and one observable noise
  control. Fit the nested models through the declared cutoff. Compare the
  fitted signal slope to the population linear projection and rank IC to the
  Gaussian truth registry on matched rows. The existing scalar OLS check tests
  zero slope against two-sided alternatives, using its exact conditional
  Student reference under Gaussian independent errors. Record Wilson intervals
  for rejection fractions. Incremental out-of-sample error is descriptive;
  no post-selection inference is used. Report higher-horizon IC as descriptive.
- **Volatility regimes and misspecification.** Compare all prescribed models
  on Gaussian Markov volatility paths and compare Gaussian GARCH fits on M1
  Gaussian and Student innovations generated with equal recursion parameters.
  For each family report fit and forecast failure, positive forecast coverage,
  common-origin proxy metrics and timing. Exclude an origin from comparison if
  any model in its family abstains there. A complete fit failure leaves that
  paired path unscored. Preserve forecasts' failure counts.
  Report regime-dependent proxy losses using actual state only in the scorer.
  Break-spanning and cross-regime differences are descriptive.
- **Dependence-aware forecast comparison calibration.** From existing seeded
  iid Gaussian synthetic returns, construct unit-variance stationary Gaussian
  AR(1) loss differentials of mean zero, and pair each with a constant positive
  shift. The zero-initial-transient construction starts with an independent
  standard Gaussian. H0 is equal expected losses and H1 a mean shift. Compare
  the Bartlett long-run variance to the independent oracle \((1+\phi)/(1-\phi)\).
  Use the registered primary bandwidth for nominal rejection rates and the other
  two as sensitivity diagnostics. Mark observed null calibration as failed if
  nominal size is outside its Wilson interval, otherwise inconclusive at the
  pilot size. Report estimated alternative power and flag it if below the
  registered pilot lower benchmark. No tolerance or estimator is selected by
  these outcomes.
- **Yield curves.** Feed independently evaluated closed-form Nelson–Siegel rates
  into the fitter. Report all parameter errors, the maximum spot error and the
  fit condition number. A flat curve should abstain because it cannot identify
  decay. Treat errors above the fixed tolerance as failures.
- **Portfolio sensitivity.** Draw independent short panels from the M1 factor
  generator with no mean signal. At each registered shrinkage intensity, compare
  sample-covariance minimum variance with the target formed under the true
  evaluation covariance. Report distance in weights, true covariance variance
  ratio and constraint diagnostics. This is a comparison of mathematical targets.
