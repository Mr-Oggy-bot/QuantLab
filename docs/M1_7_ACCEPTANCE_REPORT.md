# M1.7 resampling acceptance ? owner-corrected separate criteria

Subgate met after explicit owner approval, D-040; original cutoff criterion retained.
Preceding generator commit 6ee77ed. Overall M1 remains open until execution costs.

Executed Linux commands:

* `python -m ruff check src tests` -> `All checks passed!`
* `python -m ruff format --check src tests` -> `57 files already formatted`
* `python -m pytest -q -p no:cacheprovider` -> `186 passed in 70.60s (0:01:10)`
* `python scripts/m1_7_dependence_pilot.py` -> `DEPENDENCE PILOT ACCEPTED`
* `python scripts/mean_pilot.py configs/m1_7_bootstrap_mean.json` -> `MEAN PILOT ACCEPTED`
* `QUANTLAB_MUTATION_PREFIX=bootstrap_ python scripts/mutation_check.py`
  -> `ALL MUTANTS DETECTED`

Logs: results/m1_7/*_initial.txt. Independent-path receipts and rederived means/SE:
results/m1_7/ledger_verification.json. Dependency run `20261205T190112885153Z_m1_7_exact_dependence_v1`; mean run
`20261205T190125285707Z_m1_7_bootstrap_mean_v1`. All results and rejected/nonrejected hypotheses retained.

Stationary criterion: exact fixed-centered-source covariance q^h*gamma_circular(h).
The derivation is in the specification and beside evaluation/resampling_oracles.py.
Deterministic finite-state transition-matrix powers verify it for several lags,
including beyond L. Moving-block criterion is separate: exact noncircular offset-
weighted lag products with within-block products and cross-block offset means.
Its finite-source marginal weights differ from stationary uniform sampling.

385 independent paths per method, each 32768 observations; uncertainty uses
path-level metrics, never treating within-path observations as independent.
R derives from the .05 worst-case probability halfwidth budget, and covariance
precision is additionally capped at .0025 source variance per MC SE. Seven SE is
an engineering guard across many comparisons, not an exact Gaussian-tail claim.
The achieved precision is substantially tighter than the allowed cap:

| Method | Maximum MC SE / source variance | Maximum error / source variance | Covariance and precision gates |
|---|---|---|---|
| moving_block | 0.000854396973 | 0.000999464381 | True / True |
| stationary | 0.000784133188 | 0.00116825478 | True / True |

Stationary restart mean 0.12495538154280181 versus .125, independent-path
MC SE 9.499264885579283e-05. Geometric survival and uniform restart-index
frequency gates also passed; complete expected/observed values and uncertainty are
in the immutable manifest. Deterministic tests cover L=1, very large L, L=n for
moving blocks, constants with undefined ACF, joint-asset exact relationships,
restart thresholds and forced circular wrapping.

Five mutations failed named deterministic assertions: 10% incorrect mean block
length (restart probability), fixed-length substitution, broken circular wrapping,
wrong moving-block length and desynchronized assets. Thus the seven-SE guard is
not the sole line of defence against meaningful semantic bugs. No other criterion
was weakened. Independent-predictor size/power gates also passed; moving-block
null underrejection is retained in its pilot interval rather than erased.

Conditional expectations concern a fixed synthetic source, not an unrestricted
real-market null. Joint cross-asset structure and some return-lag dependence
remain; independently generated predictors remove source/predictor coupling only.
No real returns were acquired. The array interface can later accept an approved
source without implying its usage terms or a universal null. No strategy/cost claim.

Reference: Politis, D. N. and Romano, J. P. (1994), The Stationary Bootstrap,
Journal of the American Statistical Association 89(428), 1303?1313,
https://doi.org/10.1080/01621459.1994.10476870 . Publisher metadata/abstract verified;
the exact conditional finite-source algebra is explicitly derived here.

Dependence-pilot performance: wall 18.156466126999998, CPU 15.249393286999998
seconds; peak 111489024 bytes. All per-case budgets respected.
