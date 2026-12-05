# M1.2 GARCH specification and preregistration

Gate dependency: factor subgate committed at 8d8974f. Generator garch_market@1.0.0.
h_t=omega+alpha*epsilon_(t-1)^2+beta*h_(t-1), epsilon_t=sqrt(h_t)*z_t.
omega>0, alpha,beta>=0, alpha+beta<1. z has unit variance, independent over time,
Gaussian or common-scale multivariate Student (nu>4). E[h]=omega/(1-alpha-beta).
h0 is deterministically set to that variance, not sampled from a stationary law;
second moments are constant from initialization, while higher stationary moments
are limiting results. r0=mu+epsilon0; for t>=1, r_t=mu+c*s_(t-1,0)+epsilon_t.
This special initial row lets residual0 and all subsequent h be identified under
the true-parameter model from observable F_t. Signals use independent AR streams.
Without a planted coefficient volatility prediction does not imply mean prediction.

Let s=alpha+beta, k=E[z^4], q=k*alpha^2+2*alpha*beta+beta^2.
Finite fourth moment iff q<1; then E[h^2]=hbar^2*(1-s^2)/(1-q) and
E[epsilon^4]=k*E[h^2]. gamma0=k*E[h^2]-hbar^2 and
gamma1=(alpha*k+beta)*E[h^2]-s*hbar^2. Squared-residual ACF lag1=gamma1/gamma0
and lag j equals rho1*s^(j-1). If q>=1, fourth-moment/ACF labels are null, not false
finite numbers. Student k=3*(nu-2)/(nu-4). Return moments with planted means differ.

Independent reference: arch GARCH.simulate with the identical explicit z sequence,
zero burn and initial_value=hbar. Oracle parameters never enter research features.
Parameter fits use only observed univariate zero-mean null returns, scaled by 100,
normal or t likelihood matching the simulated law, robust covariance. These are
finite-sample MLE/QMLE diagnostics, not an exact-recovery requirement. Report every
fit/convergence failure, parameter bias/RMSE and robust 95% CI coverage with Wilson
intervals. Severe algorithm failure or wrong reference recursion blocks advancement.

Before execution: 385 independent seeds per innovation family (same worst-case
.05 MC halfwidth derivation as M1.1, exceeding the legacy >=200-seed criterion).
T=2520; omega=5e-6, alpha=.08, beta=.87; Gaussian and Student nu=8.
Null and planted c=.001 mean regressions use independent phi=0 predictors; report
size/power, bias/RMSE and coverage through the shared estimator. Fixed null size
and mean CI coverage gate: 99.9% binomial band around .05/.95. Planted-power lower
Wilson 95% bound must exceed .8 at T=2520. Parametric fits: >=99% convergence;
absolute average parameter bias <= mean reported standard error for each of
omega,alpha,beta (a gross-misspecification check, not proof of unbiasedness).
Parameter CI coverage is reported as a finite-sample result, including undercoverage;
no exact asymptotic coverage is assumed as a generator acceptance premise.

Fast tests: deterministic/prefix checks; exact arch recursion at rtol 1e-13,
atol 1e-16; positivity and invalid configurations; a=0=b yields iid variance;
volatility recursion mutations and omitted alpha term must fail independent checks.
Moment calibration: long-run variance SE for mean epsilon^2 uses
sqrt(gamma0*(1+2*rho1/(1-s))/T), threshold 7 SE after an initial transient discard.
No manual predictive index arithmetic in inference; use observable predictive pairs.

Execution serial, one BLAS thread, 1800-second wall/CPU per configuration pilot
limits. No final campaign is authorized above the existing 86400 CPU-second plan.

Primary references verified for API and recursion (accessed 2026-12-05):
https://arch.readthedocs.io/en/stable/univariate/generated/generated/arch.univariate.base.ARCHModel.fit.html
https://arch.readthedocs.io/_/downloads/en/stable/pdf/ (forecasting recursion)
These document arch 7.2.0; installed arch 9 source/API is checked locally before use.
The moment derivations above are explicit project calculations, not attributed
literature claims. Original GARCH papers remain unverified here.

Fast scalar mean-regression assertions use seven standard errors for null and
coefficient error; planted rejection is checked at p<.001. Fixed before execution.
