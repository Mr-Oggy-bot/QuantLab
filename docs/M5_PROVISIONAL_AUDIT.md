# M5 provisional implementation audit

**M5 PROVISIONALLY IMPLEMENTED.** D-M5-01 authorizes the mathematical
implementation and synthetic experiments. Formal M2, M3, M4 and M5 acceptance
remain open. `agents/codex-m5` starts from M4 checkpoint `0986e77`.

| Deliverable | Local evidence |
|---|---|
| Typed language and temporal evaluator | [Mathematical specification](M5_MATHEMATICAL_SPECIFICATION.md). Property tests cover legal trailing expressions, mismatched dimensions, publication alignment, exact panel references and label timing. |
| Canonicalization | Tests verify commutative ordering, double negation, horizon identity and preservation of missingness. Repeated canonical proposals are linked in the ledger. |
| Four search baselines | Random, bounded enumeration, beam and evolutionary search use a common starting set and declared caps. [Performance report](M5_PERFORMANCE_REPORT.md) |
| Immutable hypothesis history | Exclusive append writer, chain and file hashes, externally pinned trial anchors and paired intent/outcome receipts. Tests cover modification, truncation and omission of rejected proposals. |
| Predictability attribution | Scorer-side graph evaluates direct, inherited, redundant and oracle-regime structures. Unsupported relationships receive an unresolved classification. [Attribution graph](PREDICTABILITY_ATTRIBUTION_GRAPH.md) |
| Preregistered campaign and M6 handoff | [Pilot protocol](M5_PILOT_PROTOCOL.md), [frozen registration](../campaigns/m5_recovery_v1/prereg.toml) and [M6 and execution handoff](../coordination/CODEX_M5_HANDOFF.md). |

## Executed validation

The final code commit `3fa2b05` ran in an isolated, approved WSL2 environment with
one BLAS thread. [Final command logs](../results/codex_m5/20261205T221142Z)

| Command | Observed result |
|---|---|
| `python -m ruff check src tests` | `All checks passed!` |
| `python -m ruff format --check src tests` | `86 files already formatted` |
| `python -m pytest` | `249 passed in 26.67s` |
| `timeout 90s python scripts/m5_mutations.py` | `M5 MUTANTS DETECTED: 12/12` |
| `timeout 155s python scripts/m5_pilot.py` | `M5 PILOT RECORDED` |

The [initial run](../experiments/codex_m5/20261205T221000051047Z_m5_recovery_v1/manifest.json)
at `4d646ac` preceded a review finding that a sliced prefix could share storage
with its synthetic assessment suffix. `3fa2b05` gives the prefix owned buffers and
defers the generator specification in each trial ledger until selection is frozen.
The new regression and mutation check storage isolation. The unchanged registration
was replayed as [a separate run](../experiments/codex_m5/20261205T221251135091Z_m5_recovery_v1/manifest.json).
All 96 scientific trial records matched after excluding timing and provenance, and
all 7,680 chain events were verified in each run. [Replay comparison](../results/codex_m5/20261205T221142Z/replay_comparison.txt)

## Synthetic findings and unresolved outcomes

- **Direct prediction.** The registered screen recovered the planted mechanism
  in 63 of 64 searches in B–E. It recovered all searches in B, C and D and 15 of 16
  in E. Each algorithm started with the observable terminals, including the true
  primary predictor. This measures prioritization of an offered mechanism on these
  paths. Independent discovery of a hidden symbolic structure remains unvalidated.
- **Pure null.** Six of 48 selected candidates crossed the descriptive marginal
  IC cutoff in A. All were known nulls by design. The selected candidates and the
  unselected trial family remain in the ledgers for M6. The two seeds and shared
  algorithms do not provide an independent false-discovery-rate estimate.
- **Correlated and duplicate inputs.** The graph labelled 25 selected expressions
  as redundant. A correlated proxy and an exact copy can each look predictive
  marginally. The named conditional redundancy is relative to observing the
  primary signal. Empirical numerical similarity did not change canonical identity.
- **Regime mechanism.** No search in F passed the observable regime-proxy screen.
  The graph recorded the state-specific coefficient on the scorer-only information
  set. It abstained on F's return-only and lagged-signal anchors. Overall the graph
  agreed on 352 of 384 repeated anchor checks and abstained on the remaining 32.
  Among the 24 distinct case/anchor pairs, 22 agreed and 2 abstained. These are
  registered analytical checks with repeated procedures across arms.
- **Complexity and reliability.** The penalty reduced mean selected operators
  from 1.410 to 1.097 at the same proposal budget. The ledger retains typing and
  budget rejections, constants, duplicates, and all successful measurements.
  The campaign completed without an execution failure. [Run and effort details](M5_PERFORMANCE_REPORT.md)

## Dependencies and retained limitations

M4's dependent-null Diebold–Mariano calibration failure and inconclusive iid
calibration remain in force. The search objective uses descriptive IC and partial
IC. The M4 GARCH parameter recovery limitations, Nelson–Siegel near-flat
identifiability limits and adverse covariance-shrinkage finding remain preserved.
No real vintage or return acquisition or sealed access was executed under M5.
Formal statistical falsification, dependence-aware inference and multiplicity
control belong to M6. Execution feasibility and economic evaluation depend on
reviewed M2/M3 integration. M5 results are exploratory synthetic evidence.
