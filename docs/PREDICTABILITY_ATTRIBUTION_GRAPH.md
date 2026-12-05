# Predictability Attribution Graph ? unverified candidate concept

Purpose: attach each predictive relationship to its permitted information set,
horizon, direct/indirect mechanism and economic assumptions. This is an evaluation
concept, not a causal discovery algorithm or established novelty claim.

Candidate node types: observed signals/returns, oracle-only latent variables,
hypotheses, information sets, regimes and cost/feasibility assumptions. Candidate
edges distinguish analytical DGP dependence, numerical filtering relationships,
empirical association and unresolved relationships. Correlation alone never creates
a causal edge. Every edge must identify source generator version and evidence run.

Analytical seed examples:

* Persistent planted signals create return-lag information (rho^2*phi covariance),
  while return lags add no conditional mean information once the current true signal
  is included. A planted-only classifier would mislabel inherited predictability.
* Correlated innovations with beta=0 can bias estimated coefficients without creating
  genuine one-step mean prediction. M1.6's retained naive failures illustrate the
  distinction between estimator artefact and an analytical predictive edge.
* Opposite regime signs can cancel signal-only marginal prediction; state-history
  conditioning can reveal information. General state-age filtering remains unresolved.
* Gross prediction can be economically unusable under costs; a net edge is unresolved
  until rule, benchmark, timing and cost functional are specified.

Initial executable checks are test_hypothesis_registry.py and the independently
verified M0/M1 mathematical identities. They demonstrate label distinctions on named
cases, not a measured reduction in general discovery errors. No graph superiority
experiment has been executed; no numerical accuracy improvement is invented.
Novelty remains unverified until a primary literature comparison and preregistered
comparison against baseline truth labelling are completed. This optional component
must not delay mandatory generator acceptance.
