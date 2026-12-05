# M1.1 heterogeneous factor market specification and preregistration

Version 1.0.0; new generator, no M0 random streams changed.
Let s_(t,i,k) be independent unit-variance stationary Gaussian AR(1) with phi.
For loadings B (N by q), SPD Q, idiosyncratic scales d_i>0 and coefficients C_i:
r_t=mu+B f_t+diag(d) eta_t+C*s_(t-1,:,0).
Gaussian residuals: f~N(0,Q), eta~N(0,I), independent.
Student residuals: multiply both components by sqrt((nu-2)/W_t), W~chi2(nu),
nu>4, shared per timestamp; this preserves covariance and introduces tail dependence.
Signals are independent of both residual streams. All random streams are separate
PCG64 children; initialized s_-1 is stationary. Factors and shocks are oracle-only.
Cov(r)=B Q B'+diag(d^2+C^2); conditional covariance given observed history is
B Q B'+diag(d^2); E[r_(t+1)|F_t]=mu+C*s_t. For mu=C=0 every observable
history has zero conditional mean, despite cross-sectional dependence.
Factor recovery means regression on realized oracle factors recovers B statistically;
PCA factor rotations are not uniquely identifiable and are not assigned true labels.

Validation thresholds fixed before execution: means within 6 analytical SE;
Gaussian sample covariance element within 7 sqrt((S_ii*S_jj+S_ij^2)/(T-1)).
For common Student scale let kappa=(nu-2)/(nu-4); asymptotic covariance SE
is sqrt((kappa*S_ii*S_jj+(2*kappa-1)*S_ij^2)/T), since the fourth
cross-moment is kappa*(S_ii*S_jj+2*S_ij^2). Independent scipy.stats.multivariate_t
sampling checks this covariance oracle separately. Gaussian oracle-factor OLS
loadings within 7*d_i/sqrt(T*lambda_min(Q)) (null C=0). Determinism, prefix
stability and Gaussian/t behavior each tested. Null and planted inference are
separately calibrated; no exact finite-sample parameter-recovery requirement.

The shared calibration pilot will be committed before execution. OLS procedure:
H0 slope=0 vs two-sided H1; intercept included; Student t_(n-2) reference exact
for independent Gaussian response residuals conditional on signal, and otherwise
only asymptotic. Bias/RMSE/coverage and rejection rates with Wilson intervals
are reported, with missizing retained as a finding rather than fixed by thresholds.
The targeted factor design includes T=252,756,2520; N=5,20,50; K=10,50,200;
phi=0,.5,.9,.98; IC=0,.02,.05,.10, varied one at a time around a small baseline.
Replications R=ceil(1.96^2/(4*.05^2))=385 cap worst-case nominal Monte Carlo
95% halfwidth at .05; Wilson intervals are still reported rather than assumed.
No full Cartesian product. Each configuration has 30-minute wall and CPU pilot
limits; aggregate final campaigns may not exceed the owner's 24 CPU-hour plan.

Mutations must fail named assertions: covariance perturbation, hidden predictive
leak, current/future target shift, exposed coefficient/regime metadata, timestamp
shift. Detection does not establish complete correctness. Analytical tests and
independent simulation complement each other. All costs here are unspecified,
so no net advantage label is assigned.
