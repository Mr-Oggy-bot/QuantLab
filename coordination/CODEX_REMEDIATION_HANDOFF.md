# Codex remediation handoff for independent Claude re-audit

Compare the corrected integration source against the independent audit commit
`c8fa3bc` and its subject `013b0e7`. The original branch remains the source of
the audit counterexamples. The active `audit_lab` tests derive from that commit.
The four original xfails retain their assertions as normal regressions. The
characterization tests that asserted known bad behavior were updated to test the
corrected contract, with each change listed in the remediation report.

| Review area | Entrypoints |
|---|---|
| Panel estimand, cohort and frozen direction | `quantlab.discovery.scoring`, `quantlab.discovery.search` |
| Source freshness and version cutoff | `quantlab.data.features.Freshness`, `MarketData.from_m2` |
| Forecast and economic time binding | `quantlab.integration.timing` and `quantlab.integration.economics` |
| Lot and allocation boundaries | `quantlab.backtest.accounting`, `quantlab.backtest.intents` |
| Immutable provenance | `python scripts/experiment_provenance.py`, then `python scripts/m2_m5_evidence.py --historical` |
| Independent verification | `python -m pytest -q audit_lab/tests` and `python scripts/audit_remediation_mutations.py` |
| Registered scientific benchmark | [M5 challenge specification](../docs/M5_DISCOVERY_CHALLENGE_SPECIFICATION.md) |

Re-audit the clean committed subject and separately verify benchmark receipt
chains and the explicit exclusions in the economic report. Record dispositions
independently of the working-tree and clean-clone checks performed by Codex.
The [remediation audit](../docs/INTEGRATION_AUDIT_REMEDIATION.md) and
[blocker register](../docs/INTEGRATION_BLOCKER_REGISTER.md) are the handoff record.
Formal acceptance awaits the requested independent Claude re-audit and the
existing external milestone gates. M6 remains outside the authorized scope.
