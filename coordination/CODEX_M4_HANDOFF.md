# Codex M4 handoff

`agents/codex-m4` starts at M2 checkpoint `e5f7866`. The proposed mathematical
contracts are in [M4 research specification](../docs/M4_RESEARCH_SPECIFICATION.md).
M2 continues to own observable market data and availability. M3 owns the
execution clock, eligibility, fills, costs, cash and accounting.

| Proposed M4 output | Integration information |
|---|---|
| Signal score | Stable instrument ID and decision timestamp, score units, horizon, model/fit identity and availability witness. An unavailable score is explicit. |
| Risk forecast | Origin, target interval and units, variance or covariance in declared asset order, and fit cutoff. The forecast is an input to a target allocator. |
| Target portfolio | As-of decision, ordered instrument IDs and weights, budget and constraint residuals, residual cash and optimizer status. M3 decides how to handle unavailable quotes or partial fills. |
| Hypothetical cash-flow valuation | Currency, valuation time, explicit schedule and compounding convention, price and sensitivities. Any integration with traded instruments requires approved instrument and settlement data. |

Review instrument ordering, execution eligibility, universe omissions, cash
treatment, handling of abstentions and schedule identity before wiring these
interfaces together. Use M2 `TemporalView` for admissible observations and M1
`Observations` for synthetic array inputs. Model outputs do not include orders
or P&L. The M3 execution comparison and formal M4 acceptance require their
separate evidence.

## Committed M3 interface review

The committed M3 contract and implementation were inspected at `a272307` using
Git objects. `Strategy.target_weights(view)` returns a numeric vector or `None`.
`validate_target_weights` requires finite nonnegative entries, exact asset shape
and gross exposure at most one within its tolerance. A compatible bridge must
bind the M4 weight vector to `MarketPanel.instrument_ids`, use `max_gross=1` for
volatility targeting, enforce M3's stricter feasibility rules and map a verified
abstention to `None`. Leveraged research targets require a separate execution
contract proposal. The research function keeps residual cash explicit, while the
M3 vector implies it from the weight sum.

M3 uses integer periods and a strategy view capped at each close. M2 and the
calendar regression use UTC decision instants and availability witnesses. Bind
the session-to-period mapping before translating witness metadata to the M3 panel.
The adapter should emit raw executable marks and pre-split cash dividends exactly
once under the M3 contract. Causal predictors may consume an independently
reconstructed observable total-return series. Actual execution compatibility
tests and accounting comparisons remain pending the separate review and gate.
