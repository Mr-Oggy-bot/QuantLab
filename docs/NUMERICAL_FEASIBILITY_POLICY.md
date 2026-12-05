# Numerical and financial feasibility of integrated allocations

The supported execution contract is long-only and unleveraged. An allocation
declares an ordered stable instrument roster, lower and upper position weights,
a cash weight and a risky budget `1 - cash`. Bounds and cash are fractions of
decision NAV. M3 applies costs at execution and can leave realized weights away
from the requested target. The feasibility check applies to the requested
allocation and does not replace the fill-time cash constraint.

| Quantity | Policy |
|---|---|
| Representational error | Sum with `math.fsum`. A scale of `8 * binary64 epsilon` bounds roundoff for this unit budget, including subtraction from one and the final validation. |
| M4 solver residual | The existing symmetric budget residual limit is `1e-9`. A target whose residual exceeds that limit is materially infeasible for the adapter. This limit leaves M3's legacy tolerance intact. |
| Repair | Only an aggregate budget residual may be repaired. Adjust one coordinate with sufficient box slack, using stable instrument ID to break ties. Round toward feasibility and verify the risky sum and cash. |
| Hard constraints | Enforce every per-position bound, positive/finite numeric requirements for declarations, a nonnegative cash weight, a risky weight sum at most one, and exact instrument-set equality. A bound breach, leverage request or repair without sufficient slack is rejected. |

The policy records original and submitted ordered weights, signed residual, repair
magnitude, reason, declared bounds and cash, and post-repair validation. It
neither infers leverage from a solver success code nor rescales all weights.
Controlled numerical repairs do not re-establish optimizer optimality. An
allocation that needs another constraint class or a new economic tolerance
requires a separate contract and verification.
