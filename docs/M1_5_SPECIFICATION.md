# M1.5 structural break preregistration

Prerequisite regime gate 61254f5. New structural_break@1.0.0; five fixed independent
PCG64 streams. One signal process is drawn over the full horizon; no reseeding or
splicing unrelated markets. Initial/target factor parameters have common N and q.
Events are sorted, nonoverlapping, with at>=1 and transition width w>=0. Future
events outside a shortened horizon are permitted to test causal prefix stability.

Abrupt w=0 activates target at t=at. Gradual w>=1 uses a_t=(t-at+1)/w during
at..at+w-1; first transition row has a=1/w. B,Q,d,mu,C interpolate linearly.
Convex SPD Q and positive d keep residual covariance B_t Q_t B_t'+diag(d_t^2) SPD;
covariance/correlation is derived, not assumed a linear interpolation. Return
r_t=mu_t+B_t f_t+diag(d_t)eta_t+C_t*s_(t-1,0), with stationary pre-sample signal
for r0, as in factor markets. E[r_(t+1)|observable F_t]=mu_(t+1)+C_(t+1)*s_t under
the fixed DGP; algorithms receive neither the schedule nor parameter paths.

Changing Gaussian/Student laws gradually uses an independent Bernoulli(a_t)
choice of source/target standardized innovation law each period, not a fictional
continuous degrees-of-freedom interpolation. Each law is zero-mean/unit-covariance;
Student common scale uses nu>4. Both common factors and idiosyncratic shocks share
the scale, so covariance remains the specified Sigma_t. Fourth cross-moment
multiplier is k_t=(1-a_t)k_source+a_t*k_target, with k_gaussian=1 and
k_student=(nu-2)/(nu-4). Hidden law choices stay oracle-only.

Preregistered tests: exact independent scalar construction rtol=1e-13 atol=1e-16;
seed/prefix (including a future event outside short horizon); interpolation endpoints
and derived covariance; independent per-period covariance second moment within
7*sqrt(sum_t[k_t*Sigma_ii,t*Sigma_jj,t+(2k_t-1)*Sigma_ij,t^2])/T after removing
oracle conditional means. Mean within 7*sqrt(sum_t Sigma_ii,t)/T.
Post-break degradation is a controlled scalar signal rule, not a backtester:
E[s_t*r_(t+1)]=C_(t+1), Var=mu^2+2C^2+Sigma_ii for iid unit Gaussian signals.
A break from C=.002 to zero must reduce the observed mean product by more than
7 SE of the difference at the fixed large sample; no profitability claim.

Mutations: omit breakpoint, omit gradual interpolation, change future schedule
into past parameters. Each must fail a named independent assertion. Research
contract rejects breakpoint metadata and no path arrays are exported.
Shared pilot: constant zero/positive coefficients across abrupt/gradual volatility,
loadings/correlation and innovation-law changes; 385 seeds per case; fixed 99.9%
size/coverage bands and planted lower Wilson power bound >=.8. 1800-second CPU/wall
per configuration, serial BLAS=1, conservative 2GB array guard. This is a controlled
family, not a model of every structural change or a fitted break detector.
