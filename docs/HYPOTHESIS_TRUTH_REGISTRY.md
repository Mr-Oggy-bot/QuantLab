# Hypothesis Truth Registry 1.0.0

The evaluation-only registry `evaluation/truth.py` records a complete DGP contract
for M0 null, M0 planted and M1.1 factor markets. Every truth statement records its
hypothesis, category, allowed information, baseline, horizon, evidence status and
possibly unknown label. Unknown is never coerced to false. Numerical approximation
and empirical estimation are separate statuses, not analytical truth.

Marginal statistical edge means E[r_(t+1)|H_t] differs from E[r_(t+1)].
Incremental edge means conditioning on H_t changes E[r_(t+1)|B_t] for a specified
baseline B_t. Gross economic advantage is positive expected rule P&L relative to
a specified benchmark under feasibility constraints. Net advantage subtracts a
specified cost functional. A negative raw IC can be statistical predictability
without advantage for the unmodified long-signal rule. Means, risk exposures,
constraints and costs must be stated for economic comparisons.

For M0, write y_t=(r_t-mu)/sigma=rho*x_(t-1)+a*e_t,
x_t=phi*x_(t-1)+sqrt(1-phi^2)*u_t, a^2=1-rho^2.
Independent innovations give Cov(y_t,y_(t+1))=rho^2*phi and
Cov(x_t,y_t)=rho*phi. Thus persistent planted signals confer information on
return lags even though no return-lag signal was explicitly planted.
With Gaussian residuals, E[y_(t+1)|y_t]=rho^2*phi*y_t and
Var[y_(t+1)|y_t]=1-rho^4*phi^2. Conditioning on x_t makes y_t redundant:
E[y_(t+1)|x_t,y_t]=rho*x_t. Partial covariance of x_t with y_(t+1)
given y_t is rho*(1-rho^2*phi^2); its residual variance is
1-rho^2*phi^2, so the conditional regression coefficient remains rho.
These finite-dimensional Gaussian formulas do not claim a return-history filter
is equal to a single-lag projection. For Student-t residuals the covariance
identities still hold, while the conditional-on-y_t expectation need not be linear;
its exact functional form is unresolved here.

Oracle-only objects are never accepted by research/features.py. Observations
contain only immutable return/signal arrays and availability timestamps, with an
exact-type boundary and no extensible metadata. The export copies arrays, leaving
no reference to generator parameters or latent state. This is an operational API
boundary, not a security sandbox against hostile Python reflection or a malicious
producer forging correctly shaped features. Causal prefix and correlation tests
must detect future values that timestamp metadata alone cannot identify.


## Conservative query API 1.1.0

`evaluation/hypotheses.py` resolves named asset-0, horizon-one marginal/incremental
mean hypotheses for supported constant/stationary cases. It distinguishes genuine
signal prediction, inherited return-lag information, redundant conditional predictors
and explicitly specified gross rules. Net truth remains unresolved without explicit
cost assumptions. Unsupported dynamic/filter/economic claims return unresolved,
never false. A nonexistent or actually planted signal is never labelled junk.
This scoped API does not claim to classify every arbitrary expression or HMM age
filter. Generator specifications remain the authority for their analytical laws.
Focused command `python -m pytest -q tests/test_hypothesis_registry.py -p no:cacheprovider`
returned `3 passed in 1.06s` in this session; complete review suite follows separately.
