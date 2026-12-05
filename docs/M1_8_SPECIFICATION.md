# M1.8 execution costs/liquidity preregistration

Prerequisite owner-corrected bootstrap gate ecbd342. New cost_liquidity@1.0.0 wraps
unchanged planted_signal@0.1.0 arrays. Extra independent PCG64 roles 4/5 generate
stationary Gaussian log-liquidity ell_t, AR persistence a and variance v=s^2/(1-a^2).
Full spread=base*regime_multiplier_t*exp(ell_t-v/2), preserving its stated mean.
Liquidity multiplier may change at a hidden controlled date. Volatility rate=
k*abs(r_t), available at close t. No empirical market-impact model is claimed.

Orders are currency notional changes. A decision at close t fills at f=t+delay,
using conditions available at fill close f; first eligible return is r_(f+1).
Cost per asset/order = fixed_fee*1(nonzero order) + abs(change_notional)*
(proportional_rate + full_spread_f/2 + volatility_rate_f). All components are
nonnegative currency; rates dimensionless. Zero orders cost zero. Missing fill
conditions raise rather than silently shifting time. Future quotes are unavailable
at earlier decisions. Receipts are cost accounting only, not a production backtester.

Analytical evaluation rule: stationary notional=scale*s_t, unconstrained asset 0,
zero-excess cash benchmark, opening boundary excluded. Mean turnover=2*sqrt((1-phi)/pi).
Gross at delay d =scale*sigma*rho*phi^d. For Gaussian zero-mean underlying returns,
Corr(s_t-s_(t-1),r_(t+d)) =rho*(phi^abs(d-1)-phi^d)/sqrt(2*(1-phi)).
For zero-mean jointly Gaussian A,B, E|A||B|=sd(A)sd(B)*2/pi*
(sqrt(1-c^2)+c*arcsin(c)), independently checked by numerical integration.
This determines volatility-dependent expected costs without falsely assuming
independence from turnover. Spread shocks are independent of signals. For nonzero
return means/non-Gaussian folded products, net truth is unresolved when vol costs
are active. A regime needs a specified fill timestamp. Positive statistical/gross
prediction can coexist with negative net advantage under the stated model.

Before execution: exact bills and dimensions at 1e-12 currency; sign symmetry,
scale response, zero orders, negative-input rejection, delay/availability constraints;
spread mean within 7 long-run SE using lognormal AR covariance bound; deterministic
prefix and underlying-array identity. Numerical folded-product integration absolute
1e-10. Mutations: signed costs, ignored delay, same-period return eligibility,
charged zero orders. Each must fail identifiable independent checks.

Pilot R=385 independent paths per case, T=2520. Compare path-average gross, costs
and net against analytical expectations; MC SE is across independent paths, not
observations within a path. Require mean error <=7 MC SE and MC SE<=1.5e-5 per
unit notional scale. Deterministic component tests detect smaller accounting bugs;
large delay/net-sign controls test economic timing. Four cases: no delay, delay 3,
delay 1 with stochastic spread/liquidity shift, weak signal with high proportional
cost. Pilot per-case CPU/wall<=1800s, serial BLAS=1, conservative 2GB guard.
No financing, inventory constraints, order book, impact calibration or profitability
promise. Full regression and final M1 audit precede any M2 implementation.
