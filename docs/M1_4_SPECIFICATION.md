# M1.4 hidden Markov market preregistration

Prerequisite SV gate 164dd22. New regime_market@1.0.0; four PCG64 streams.
Z0~initial probabilities, Z_t|Z_(t-1)~P[Z_(t-1),:]. A_t is time since the
last transition, initially zero. Independent AR Gaussian predictors s_t.
r0=mu[Z0]+epsilon0; for t>=1,
r_t=mu[Z_t]+C[Z_t]*delta^A_t*s_(t-1,0)+epsilon_t,
epsilon_t|Z_t~N(0,Sigma[Z_t]) independently over time conditional on states.
P row-stochastic, covariances SPD, 1<=states<=8, assets<=500. Numerical row-sum
validation atol=1e-12 (at most eight float64 terms); admitted rows are normalized.
No hidden state/age/coefficient enters the observable contract.

If stationary distribution pi is unique, pi P=pi; otherwise label unresolved,
not an arbitrary eigenvector. Expected regime duration=1/(1-Pjj); absorbing
infinite duration is null with the stated interpretation. For delta<1, stationary
conditional age weights are (1-Pjj)*Pjj^a in nonabsorbing states; expected
attenuation=(1-Pjj)/(1-delta*Pjj). Consequently the stationary-limit marginal
signal slope is sum pi_j*C_j*attenuation_j. Age0 initialization means this is a
limit, not a claim about every finite row. delta=1 gives sum pi_j*C_j.
Signals predictive in every/one/opposite/no regime are explicit coefficient patterns.
Opposite signs may cancel marginal signal-only mean predictability while history
can convey state information. Nonzero regime means themselves create predictability;
a conditional-mean null requires zero means and coefficients in every state.

Oracle information (Z_t,A_t) predicts next means by summing over P[Z_t,j], with
next age A_t+1 for a stay and zero for a change. Observable information instead
uses the posterior over state and age. An evaluation-only exact forward oracle
for delta=1 computes filtered probabilities from observations through t, then
mixture expectation and covariance. No smoothing or true-state features are exported.
For decay!=1 exact state-age filtering is unresolved and explicitly raises; no
false binary label or truncated approximation is substituted. No research strategy
is implemented here; any future strategy must estimate/filter using available past
data. True parameters in this forward calculation are evaluation-only.

Thresholds fixed before execution: deterministic/prefix/exact small-loop reference
rtol=1e-13 atol=1e-16; transition counts within 7 binomial-martingale SE plus
7^2/3 conservative bounded-increment margin; stationary occupancy within 7 SE
using the known two-state persistence factor. Conditional covariance within 7
Gaussian covariance SE after removing oracle means/predictors; means within 7 SE.
Forward filter agrees with independent scalar Bayes recursion at 1e-13 and is
prefix-stable; oracle-only regime export is rejected. Signal decay tested on
one-state Gaussian noise with known recursion. Mutations: wrong transitions,
omitted decay and future-emission filtering must fail identifiable assertions.
Shared null/planted constant-coefficient benchmark: 385 independent replications
per case (MC halfwidth .05), fixed 99.9% size/coverage bands, planted-power lower
Wilson bound >=.8. Target two covariance-volatility regimes under zero means,
not an exhaustive HMM parameter study. 1800-second per-case CPU/wall budget,
serial BLAS=1, memory guard as other generators. No economic cost claim.


Scope clarification from final audit (D-045): unique stationary distribution alone
does not establish convergence for periodic chains. The legacy stationary_limit
metadata slope is a stationary-regime reference; literal time-limit claims require
ergodicity/appropriate initialization. Finite-time true-parameter forward filtering
remains exact for decay=1 regardless; dynamic query labels may abstain.
