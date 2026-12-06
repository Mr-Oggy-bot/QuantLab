# Codex remediation handoff for independent Claude re-audit

The first remediation pin was `5e5b7634ef38f2e0d230dd0f28fa3f22667a47f8`.
Review `7eec382d306d531ccc4f2dc743aeddf32c5890b7` on `integration/m2-m5`, the
final follow-up pin. [Clean-clone receipt](../results/integration/m2_m5/remediation/final_checkpoint/clean_clones.txt)
Compare it against the independent audit commit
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

Claude's expanded suite at `5fe0ac2` has been run locally against `5e5b763`.
The raw result and its two confirmed follow-ups are recorded in the
[remediation audit](../docs/INTEGRATION_AUDIT_REMEDIATION.md#expanded-claude-suite-and-follow-up).
Review the fixed-cohort abstention disposition and exact scheduled-reference
policy explicitly. The original expanded suite remains unchanged at its own
commit. This handoff is available for local independent review.

The owner authorized the follow-up pin and directed review through the existing
local workspace and Git access. The
[12-counterexample matrix](../docs/INTEGRATION_AUDIT_REMEDIATION.md#final-checkpoint-scope-and-expanded-audit-matrix)
maps unchanged Claude assertions to the adopted tests and explicitly records
the cases that require a policy or input-contract disposition.

The final commit's [verification directory](../results/integration/m2_m5/remediation/final_checkpoint/)
and new [local campaign receipts](../experiments/remediation/final_checkpoint/)
are in the integration workspace. From the independently authorized audit
workspace, use the existing `audit_lab/run_subject.py` against the exact hash
above. Review the nine direct passes, three unchanged raw failures, the
explicit-schedule sweep, and the masked-copy abstention separately. Cross-pin
comparison identified only provenance and assessment receipt changes, with
identical scientific payloads in both campaigns. Record an independent disposition
against this hash before changing acceptance status.

## Owner disposition and M6 prerequisites

The owner acknowledged Claude's re-audit `72db8ac` of `7eec382` and approved
conditional progression for the synthetic foundation. The prerequisite
checkpoint restricts scalar M2 reference queries to one date, rejects
assessment supersets and validation misuse, and checks tracked executable
provenance. Earlier evidence is retained at its cited paths. The accompanying
registration and replay receipts establish identity and integrity. The
registration chronology remains unverified and the runs stay exploratory.
M4 research inputs retain indexed timing. The seven historical WSL2 replay
mismatches and the real-market gates remain open.
