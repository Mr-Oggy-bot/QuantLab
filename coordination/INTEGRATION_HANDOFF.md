# M2–M5 integration handoff

The source merge is on `integration/m2-m5` at `013b0e7`. Its parents are the M5
and M3 checkpoints. M2 and M4 are already in the M5 ancestry. The checkpoint
receipt records all original refs and the root and M3 ledger digests. M3 rows
that diverged from the root are available in
`experiments/claude_m3/ledger-at-8e5a451.jsonl` under their original run IDs.

| Task | Entry point |
|---|---|
| Build the fixed-calendar execution panel | `quantlab.integration.market.panel_from_temporal` with a pinned M2 synthetic version and stable roster |
| Build a causal discovery sample or prediction prefix | `quantlab.integration.strategy.TemporalInputs.through` |
| Rank alternatives and retain all attempts | `quantlab.discovery.search.discover(..., fixed_cohort=True)` and an exclusive `Ledger` |
| Fit and execute the selected expression | `quantlab.integration.strategy.ExpressionStrategy` and `BacktestEngine.run_intents` |
| Verify frozen history and replay receipts | `python scripts/m2_m5_evidence.py --historical --runs <run> <replay>` from a clone with Git history |
| Reproduce mutations | `python scripts/m2_m5_mutations.py` in the approved WSL2 environment |

Use [the financial contract](../docs/UNIFIED_FINANCIAL_CONTRACT.md) for action,
clock and instruction semantics. Use [the feasibility policy](../docs/NUMERICAL_FEASIBILITY_POLICY.md)
for cash and solver repairs. Reproduction of the registered campaign requires
the pinned analysis commit listed in its registration and a clean WSL2 clone
with `PYTHONPATH` pointing to that clone's `src`. Run
`python scripts/m2_m5_campaign.py <new-evidence-directory>` against the pinned
registration. Each invocation creates an exclusive new run directory.

The [acceptance audit](../docs/INTEGRATION_ACCEPTANCE_AUDIT.md) describes actual
execution evidence. The [blocker register](../docs/INTEGRATION_BLOCKER_REGISTER.md)
records external prerequisites. Statistical discovery calibration, sealed
evaluation, original-branch changes, and master promotion are outside this
handoff.
