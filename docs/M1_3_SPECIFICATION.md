# M1.3 stochastic volatility specification and preregistration

Prerequisite: M1.2 accepted at c64155b; byte-fidelity correction f280e66.
New stochastic_volatility@1.0.0. Six independent PCG64 streams, roles fixed in code.
x0~N(m,v), v=sigma_v^2/(1-phi^2), 0<=phi<1, sigma_v>=0.
x_(t+1)=m+phi*(x_t-m)+sigma_v*(lambda*g_t+sqrt(1-lambda^2)*u_(t+1)).
Residual epsilon_t=exp(x_t/2)*z_t, where z_t=g_t for Gaussian returns;
for Student z_t=g_t*sqrt((nu-2)/W_t), W~chi2(nu), nu>4.
W is common across assets (tail dependence), independent over time and of vol.
r0=mu+epsilon0; r_t=mu+c*s_(t-1,0)+epsilon_t thereafter.
Leverage is causal: return shock t affects volatility t+1, not x_t. Driver
correlation lambda differs from standardized return correlation for Student:
Corr(z_t,eta_(t+1))=lambda*sqrt((nu-2)/2)*Gamma((nu-1)/2)/Gamma(nu/2).

Mean reversion: E[x_(t+h)|x_t]=m+phi^h*(x_t-m).
E[epsilon^2]=exp(m+v/2); E[epsilon^4]=kappa*exp(2m+2v),
kappa=3 or 3*(nu-2)/(nu-4). Current z independent of x_t even with leverage.
Observable conditional mean is mu+c*s_t. Observable conditional variance is
E[exp(x_next)|F_observed], generally unresolved filtering, not the latent variance.
Conditional on oracle (x_t,g_t), next residual variance is
exp(m+phi*(x_t-m)+sigma_v*lambda*g_t+sigma_v^2*(1-lambda^2)/2).
For lambda=0, squared residual ACF(h)=(exp(v*phi^h)-1)/(kappa*exp(v)-1).
No such simple formula is assigned for nonzero leverage.

Parameter validation includes finite moments, dimensions and a 2GB conservative
working-array guard. A 12-sigma log-variance envelope bounded by 600 is a numerical
guard, not a bounded-support claim. Overflow still raises rather than fabricating data.
Independent reference: explicit scalar recursion and separately generated joint
Gaussian conditional-moment experiments. No research model receives x, g or variance.

Thresholds fixed before tests: exact scalar reference rtol=1e-13, atol=1e-16;
Gaussian/t determinism and prefix; long-run residual variance at lambda=0 within
7 SE using the upper bound LRV=m2^2*(kappa*exp(v)-1+
2*(exp(v)-1)*phi/(1-phi)), from exp(v*a)-1<=a*(exp(v)-1).
Independent conditional lognormal expectation checked within 7 analytic SE.
Leverage correlation checked within 7/sqrt(T), with conservative dependence
inflation stated in the test. Future-shock leverage and omitted persistence mutations
must fail. Shared mean pilot: 385 seeds per case from worst-case .05 MC halfwidth;
null size and mean-CI coverage in fixed 99.9% binomial bands, planted-power lower
Wilson bound >=.8 at T=2520, coefficient .001. Six targeted cases: Gaussian and
Student, null/planted at zero leverage, plus Gaussian null/planted at lambda=-.6.
Pilot runs are serial, one BLAS thread, 1800-second CPU/wall per case. No full Cartesian
campaign. No economically calibrated cost or market-impact claim.

Gaussian fourth-moment sampling check also uses 7 SE with upper LRV
exp(4m+4v)*(105*exp(4v)-9+18*(exp(4v)-1)*phi/(1-phi)).
For Student nu=8 the eighth moment is infinite; no finite-variance SE is assigned
to sample fourth moments in that setting. This limit is kept explicit.
