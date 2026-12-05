# M1.7 proposed mathematical gate correction ? awaiting owner review

The original Acceptance Criteria M1.3 states that block bootstrap preserves ACF
up to block length and destroys it beyond. This is not a correct generic statement.
No bootstrap experiment has been executed or criterion changed yet.

Proposed replacement: test exact conditional finite-source lag-product expectations,
with dependence attenuation quantified rather than an exact generic cutoff.

For centered fixed source x and stationary bootstrap with restart probability
p=1/L, indices start uniformly, continue circularly with probability 1-p and
restart uniformly otherwise. At lag h, no restart occurs with probability (1-p)^h;
at least one restart makes the endpoint uniform and independent of the starting
index. Thus E[Y_t Y_(t+h)|x]=(1-1/L)^h gamma_circular(h), not zero for h>=L.
Joint multi-asset resampling uses one common index path, preserving its contemporaneous
source covariance exactly in expectation. Independent predictor streams remove
source/predictor coupling, not return-lag dependence.

For classic noncircular moving blocks of length L, starts are uniform on 0..n-L.
At position offset j let m_j=mean_s x_(s+j). Same-block lag-product expectation
is mean_s x_(s+j)x_(s+j+h); across independent blocks it is m_j*m_k.
Averaging those exact expressions over target positions gives a finite-source
oracle including endpoint effects. Circular stationary-source large-sample behavior
has triangular attenuation (1-h/L)_+ for fixed blocks, not exact short-lag preservation.

Acceptance before execution: 385 independent resamples per controlled source
(worst-case .05 Monte Carlo halfwidth derivation retained); conditional lag-product
sample means within 7 empirical Monte Carlo SE of the exact oracle. Test several
lags below/at/above L and joint covariance; determinism and exact index references;
independent predictor null size/power with the existing fixed binomial bands.
Mutations that alter block length/restart probability or desynchronize assets must
fail. No universal null-market claim. No threshold is adjusted after observations.

Owner review is requested because AGENTS.md ?4 says: "If a tolerance is wrong,
write the derivation in a code comment, add an ADR and get human review."
The derivation will also be included beside the oracle code before execution.


Owner approval received with additional safeguards (D-040) before implementation.
All corrected checks subsequently passed; see M1_7_SPECIFICATION.md and
M1_7_ACCEPTANCE_REPORT.md. The text above is retained as the original proposal.
