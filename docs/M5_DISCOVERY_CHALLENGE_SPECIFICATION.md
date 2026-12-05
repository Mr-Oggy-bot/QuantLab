# M5 observational discovery challenge

The [registration](../campaigns/m5_discovery_challenge_v1/prereg.toml) fixes the
case families, paired seed list, warmup, work limits, shortlist and descriptive
decision rules. A clean analysis commit pins both the registration and the
runner. Each replication generates independent discovery and assessment paths
and keeps the same randomized binding of observed series to input names. Only
the typed observable transport reaches the search and evaluation interfaces.
The scorer receives the oracle driver after the shortlist and orientation freeze.

| Case | Available components | Scorer-side prediction target |
|---|---|---|
| Interaction | Two independent Gaussian components among nuisance columns | Product of the two components |
| Nonlinear | One Gaussian component among nuisance columns | Centered and standardized square |
| Redundant | Three noisy proxies plus nuisance columns | Common latent driver observed through the proxies |
| Persistent | A stationary-initialized AR(1) component | Its four-session lag, with related leads and lags carrying inherited association |
| Regime | A Gaussian component and noisy observable sign proxy | Gaussian component multiplied by the unobserved regime sign |
| Null | Gaussian observable columns | Independent innovations |
| Unstable | Observable component with a weak nonlinear link | Square effect with a different sign in independent assessment |
| Unsupported | Gaussian observable columns | A high-frequency sine of an observed component. Finite piecewise-algebraic expressions cannot represent the sine exactly. |

Predictors and mechanisms are generated independently of the innovation in each
path. The standardized response is assigned to the following simulated close.
These responses are statistical fixtures. They do not enter execution or price
construction. The assignment and role isolation are checked independently in
[the remediation tests](../tests/integration/test_audit_remediation.py).

## Estimands and criteria

A cohort is fixed by the warmup, registered prediction horizon, independently
published labels and observable return controls. Each instrument contributes
one time-series Pearson correlation across its eligible origins. The primary
descriptive estimand is the equal-weight mean over adequately observed,
nonconstant-label instruments. An instrument with a constant candidate score
contributes zero to the fixed denominator and retains an undefined IC in its
receipt. A candidate missing any value on that cohort abstains. Per-instrument
effective counts, missing values and reasons remain in the ledger. A cross-
sectional Pearson IC is computed separately by date and averaged over defined
dates. Pooled Pearson IC is a separate descriptive summary of eligible cells.
Dates, instruments, candidates and related arms can be dependent.

The incremental score averages residual correlations after separately
projecting score and label on an intercept and observable return control for
each instrument. Unidentified residual variation is recorded and contributes
zero to the mean. Absolute marginal and incremental scores with the fixed
coverage/complexity formula rank exploratory proposals. The sign of the mean
discovery IC freezes the candidate orientation. Independent assessment reports
positive predictability, negative predictability, a material opposite sign, or
inconclusive evidence under the registered floor. These labels describe the
synthetic assessment and have no significance or confidence interpretation.

The terminal baseline uses the same cohort, fit-free scoring and assessment
rules with the grammar restricted to available inputs. Full search generates
interactions and conditional forms symmetrically from the observed schema.
The scorer computes held-out alignment with the latent or known driver using
independent per-instrument Pearson calculations. It separately records raw
leads, sign-instability, threshold-based recovery, structural aliases, operator
counts, work and runtime. Family counts are descriptive. A structural sign or
scale alias may still have a distinct expression identity and receipt. Finite
precision and missingness can break apparent algebraic equivalences.

There is no confirmatory H0 rejection procedure. The null is a positive control
for observed false leads, the offered-component alternatives measure recovery
on their registered configurations, and the unsupported case allows either
abstention or a descriptive association from an approximate proxy. The
benchmark supplies no calibrated
false-discovery rate, market causal claim or economic claim.

## Reproduction

In approved WSL2, use a clean clone of the recorded analysis commit and set
`PYTHONPATH` to its `src`. Run `python scripts/m5_discovery_challenge.py <output>`
twice in separate clean clones to create exclusive run directories. Run
`python scripts/m5_discovery_challenge.py --verify <run> <replay>` to verify the
trial-chain anchors and compare scientific receipt hashes. Timing stays in the
manifest. All failed trials and their receipts remain in each run directory.
