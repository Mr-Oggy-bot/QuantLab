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
