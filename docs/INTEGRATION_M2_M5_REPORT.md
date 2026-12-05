# QuantLab M2–M5 integration report

The authorized source merge is complete on `integration/m2-m5`. Synthetic
execution and research now share a pinned session and instrument mapping. The
bridge uses raw original marks for accounting and as-of M2 views for research.
It refuses a missing executable mark, an uncovered corporate action, and a
portfolio outside the declared financial constraints.

## Integrated research path

1. Export observable returns and signals from M1 and publish versioned M2 records.
2. Resolve feature vintages against each historical decision and publish labels on
   an independent clock. Give M5 a common eligible cohort and retain every proposal.
3. Freeze the ranked M5 expression at the fit cutoff, fit the M4 line on eligible
   targets, and pass M4's instrument-keyed allocation through the M3 feasibility check.
4. Run the typed instructions in M3 and reconcile cash, holdings, costs, and NAV.
   An abstention preserves pending orders. Explicit liquidation cancels them and
   submits an order to exit current holdings under the declared fill rule.

The [unified financial contract](UNIFIED_FINANCIAL_CONTRACT.md) specifies event,
availability, model and execution semantics. The [feasibility policy](NUMERICAL_FEASIBILITY_POLICY.md)
documents the single-coordinate rounding repair and its audit receipt. The
[acceptance audit](INTEGRATION_ACCEPTANCE_AUDIT.md) maps assertions to executed
checks and reviews the failure modes left open by the original M3 work.

## Evidence status and M6 readiness

The preregistration covers the ten authorized cases. The integrated runner records
candidate outcomes, registered refusals, model fits, weights, decisions and
independent accounting checks. [Preregistration](../campaigns/m2_m5_integration_v1/prereg.toml)

The campaign and its replay are **NOT EXECUTED**. Automatic approval review
rejected the requested analysis commit because AGENTS.md requires an explicit
commit request. Local verification used an overlay in a disposable Linux clone.
The full regression and integration mutation commands reported `367 passed in
29.30s` and `INTEGRATION MUTANTS DETECTED: 12/12`. Verification at the original
M1 checkpoint reproduces the same seven WSL2 hash mismatches as the integration
checkout. [Acceptance audit](INTEGRATION_ACCEPTANCE_AUDIT.md)

Historical negative results remain part of the research record. The M1.6 stress
failure, M4 dependent-null DM failure and inconclusive iid result, and M5 pure-null
selections continue to limit statistical claims. M3's Phantom Alpha evidence is
for its registered synthetic design. The M2 live vintage and real-market gates
remain open. [Known limitations](KNOWN_LIMITATIONS.md)

The integration supplies interfaces and evidence retention for future M6 research.
Advancement remains gated by the owner, unresolved formal milestone criteria,
independent review and remote CI. [Blocker register](INTEGRATION_BLOCKER_REGISTER.md),
[Integration handoff](../coordination/INTEGRATION_HANDOFF.md)
