# Codex M2 handoff

The proposed interface is [Market data contract v1](../docs/contracts/MARKET_DATA_CONTRACT_V1.md).
M2 owns source adapters, dataset receipts, event availability and decision views.
M3 owns execution instants, eligible fills, positions, fees and P&L. The starting
commit is `c158af4` and the M2 branch is `agents/codex-m2`.

Integration review should settle stable instrument IDs, corporate-action cash
conventions, delayed-bar handling, and the mapping from M1 synthetic period indices
to exchange sessions. M3 can implement against independent fixtures until the
review. M2 campaign evidence is isolated under `experiments/codex_m2` and
`results/codex_m2`. Real-return partitions and live acquisition are pending.
