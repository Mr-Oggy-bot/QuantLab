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

## Available for integration review

- `quantlab.data.records` defines the immutable UTC contracts. `PriceBar` carries
  raw OHLC, a stable instrument ID, venue, currency, and an optional explicit link
  to the previous close for overnight intervals. `TradingSession` carries an
  announced schedule version, including cancellations.
- `TemporalIndex.at(decision)` creates the decision view. Use `.require` for an
  exact observation, `.session` for the current known session schedule,
  `.instrument` for effective instrument metadata and `.actions` for known
  effective actions in a completed interval. `ActionCoverage` asserts a covered
  action feed interval and accompanies the corroborating source receipt. M3 owns
  execution-price selection, delay and settlement.
- `realized_return` provides a single-currency fixture oracle for consecutive
  raw bars and covered actions. Within an effective instant, dividends are per
  pre-action share and splits multiply shares. Validate M3 accounting independently.
- Initial code is `c913064`. Pilot design `72e98f9` and fixture guard `ae100c0`
  have execution evidence in [the M2 audit](../docs/M2_ACCEPTANCE_AUDIT.md).
