# M1.6 correlated-innovation predictive-regression preregistration

Prerequisite structural gate 6d5cbc8. New correlated_predictive@1.0.0.
x_-1~N(0,1), x_t=phi*x_(t-1)+v_t, sigma_v=sqrt(1-phi^2), 0<=phi<1.
r_t=mu+beta*x_(t-1)+u_t. Innovations iid joint Gaussian over time with
Var(u)=sigma_u^2, Var(v)=sigma_v^2, Corr(u,v)=tau. Each asset independent;
remaining signals are independent Gaussian AR junk. Timing is (x_t,r_(t+1)).
E[r_(t+1)|F_t]=mu+beta*x_t, Var=sigma_u^2. Under beta=mu=0 returns have zero
conditional expected excess returns even when tau!=0 and predictors persist.
Predictive IC=beta/sqrt(beta^2+sigma_u^2). Current x/return correlation is not
tradeable one-step prediction.

Own algebraic derivation: write u=lambda*v+e with lambda=tau*sigma_u/sigma_v.
Gaussian e independent of the entire predictor path. For intercept OLS on the
same aligned observations, beta_hat-beta=lambda*(phi_hat-phi)+slope(e on x_lag).
Thus E[beta_hat-beta]=lambda*E[phi_hat-phi]. This is finite-sample estimator bias,
not a nonzero true predictive coefficient. The naive Student-t reference assumes
strict exogeneity of the entire design; correlated innovations violate that even
though the regressor is predetermined. No unverified first-order bias approximation
is used for acceptance and no corrected estimator is introduced for its name.

Primary literature: Stambaugh, Predictive Regressions, NBER Technical Working
Paper 0240 (1999), DOI 10.3386/t0240, https://www.nber.org/papers/t0240 . Publisher
record/abstract verified; indexed primary-paper Proposition 4 supports the bias
link. Full PDF opens failed in this tool, so no full-paper review is claimed.
The pathwise decomposition above is independently derived and tested directly.

Before execution: scalar seeded reference and prefix/determinism at 1e-13/1e-16;
innovation covariance within 7 Gaussian-product SE; unit predictor variance checked
with AR persistence inflation; long null forward IC within 7/sqrt(T). Exact pathwise
OLS decomposition at absolute 1e-12. Mutations remove contemporaneous correlation
or shift a future predictor innovation into features; each must fail.

Pilot: 385 seeds per case (MC .05 halfwidth), controls tau=0 and stress tau=-.9,
phi=.98,T=252; supplementary phi=.5,tau=-.5,T=756; planted beta=.001,tau=0,
phi=.5,T=2520. Controls use fixed 99.9% size/coverage bands; planted lower Wilson
power bound >=.8. Stress objective is to detect naive miscalibration: null rejection
lower Wilson bound >.05, positive mean coefficient bias, and the bias-link residual
mean within 7 Monte Carlo SE. Stress size/coverage failures are retained as expected
method failure, not relabelled successful nominal calibration. Report bias/RMSE,
coverage/intervals and AR bias. All input to inference is observable-only; true
parameters are used only by scorers. Pilot per-case CPU/wall <=1800 seconds,
serial BLAS=1. No market/economic or universal bias claim.
