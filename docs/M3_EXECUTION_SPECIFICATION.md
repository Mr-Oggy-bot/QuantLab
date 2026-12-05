# M3 execution, accounting and timing specification (v1)

Status: **provisional, synthetic-data track** (branch `agents/claude-m3`, started from
c158af4). Final M3 acceptance requires integration with verified M2 data and is NOT
claimed. Every rule below is implemented in `src/quantlab/backtest/` and is checked by
the test named beside it. The independent reference is
`src/quantlab/evaluation/accounting_oracle.py` (exact rational arithmetic, no imports
from `quantlab.backtest`).

## 1. Clocks and information

Periods `t = 0..T-1`. Each period has up to two market events: an **open** (optional)
and a **close** (required). Within a period the order is strictly

```
OPEN(t) < CLOSE(t) < OPEN(t+1)
```

| Symbol | Meaning | Becomes known |
|---|---|---|
| `P_t` | executable close price of each instrument (unadjusted) | CLOSE(t) |
| `O_t` | executable open price (optional field) | OPEN(t) |
| `D_t` | cash dividend per share held at CLOSE(t−1) (pre-action share, as in the M2 contract), ex-date `t` | OPEN(t) |
| `k_t` | split factor, new shares per old share, effective at `t` | OPEN(t) |
| `x_t` | strategy features (signals) | CLOSE(t) |
| `r_t` | total return over `(t-1, t]`: `r_t = (k_t P_t + D_t) / P_{t-1} - 1` | CLOSE(t) |
| `F_t` | strategy information at CLOSE(t): `σ(P_u, O_u, D_u, k_u, x_u : u ≤ t)` + own portfolio state | CLOSE(t) |

Execution conditions (fees, spreads, liquidity) are **environment-side**. A strategy
never receives them, nor any generator `ground_truth` or `oracle_state`
(`test_strategy_view_is_causal_and_observable_only`).

## 2. Timing conventions

A decision is taken at CLOSE(t) with information `F_t`. Its orders fill at the
**fill event** `φ(t)`:

| Convention | Fill event | Fill price | First return earned in full |
|---|---|---|---|
| `close` with delay `d ≥ 0` | CLOSE(t+d) | `P_{t+d}` | `r_{t+d+1}` |
| `next_open` with delay `d ≥ 0` | OPEN(t+1+d) | `O_{t+1+d}` | partial `P_{t+1+d}/O_{t+1+d}-1`, then `r_{t+d+2}` |

* `close, d = 0` is the M0/M1 convention ("signal at `t` trades into `r_{t+1}`"). It is
  an **idealisation**: it assumes the close that produced `F_t` is still executable.
  M3 reports label it `instantaneous`.
* `close, d ≥ 1` is the conservative default for M3 research reports.
* `next_open` requires an open price for every period. The M1 synthetic markets have
  only close-to-close returns, so the synthetic adapter publishes `open = None` and the
  engine **rejects** `next_open` for such data instead of inventing an open
  (`test_next_open_rejected_without_open_prices`). Next-open semantics are validated on
  deterministic fixtures with explicit opens.
* Conventions are never mixed within one run: one `ExecutionConfig` fixes the fill
  event for every order.

**Causality invariant.** For every decision at `t` the strategy output is a function of
`F_t` only. Tested by perturbing all data after `t` and requiring identical decisions up
to `t` (`test_decisions_invariant_to_future_data`). The engine additionally asserts
`φ(t) ≥ CLOSE(t)` in event order.

## 3. Deterministic event queue

Events are ordered by the key `(period, phase, sequence)` with phases

| Phase | Event | Action |
|---|---|---|
| 0 | `OPEN_CORPORATE` | credit `q_{t−1}·D_t` cash to holders, then apply split `k_t` (quantities ×k, average cost ÷k, pending order quantities ×k) |
| 1 | `OPEN_FILL` | fill `next_open` orders due at OPEN(t) at `O_t` |
| 2 | `CLOSE_FILL` | fill `close` orders due at CLOSE(t) from earlier decisions (`d ≥ 1`) |
| 3 | `DECISION` | (only on rebalance periods) build view of `F_t`, ask strategy for target weights |
| 4 | `SUBMIT` | convert targets to share orders, schedule fill event |
| 5 | `SAME_CLOSE_FILL` | fill `close, d = 0` orders at `P_t` |
| 6 | `MARK` | value at `P_t`, append NAV, exposures and P&L decomposition to the report |

`sequence` is a monotone counter assigned at scheduling time, so ties are broken by
insertion order and runs are bit-for-bit deterministic (`test_engine_deterministic`).

## 4. Orders and fills

**Targets.** A strategy returns target weights `w ∈ ℝ^N`. Feasibility (long-only cash
equities, no leverage): every `w_i` finite, `w_i ≥ 0`, `Σ w_i ≤ 1 + 1e-12`. Any
violation raises `InfeasibleAllocation`; the engine never silently renormalises
(`test_infeasible_targets_rejected`). Cash weight is `1 - Σ w_i`.

**Order sizing.** At DECISION(t): `NAV_t` is the value after all earlier events of `t`
(fills at CLOSE(t), before the same-close fill). Projected holdings
`q̃ = q_t + pending` (orders submitted but not yet filled). Order
`Δq_i = w_i NAV_t / P_{t,i} − q̃_i`, then optionally rounded toward zero to a lot size.
Orders are **share quantities**; they are not re-sized for price moves before the fill.

**Fill algorithm** at fill event with mid price `m_i` (close or open), liquidity
`L_i` (max tradable notional, may be `∞`), participation cap `π`:

1. *Liquidity.* `|Δq_i| m_i ≤ π L_i`: excess is cancelled (recorded as unfilled).
2. *Sells first.* Long-only: a sale never exceeds the held quantity. Sale proceeds are
   credited before buys.
3. *Execution price.* `X_i = m_i (1 + s_i (h_i + κ_i |Δq_i| m_i / L_i))`, `s_i = sign(Δq_i)`,
   `h_i` half-spread rate, `κ_i` linear impact coefficient (0 when `L_i = ∞`). Impact uses
   the liquidity-capped requested size, i.e. it is not reduced when step 4 scales buys
   (conservative; documented limitation).
4. *Fees.* `F_i = f_i 1{Δq_i ≠ 0} + |Δq_i| m_i (c_i + v_i)`: fixed currency fee `f`,
   proportional rate `c`, volatility-dependent rate `v` (M1.8 convention:
   `v = coefficient · |r|` of the fill period, known at the fill close).
5. *Cash feasibility (no margin).* With cash `A` after sells, buys with fixed fee total
   `Φ` and variable cost `B = Σ_{buys} Δq_i (X_i + m_i(c_i+v_i))` are scaled by
   `λ = min(1, (A − Φ)/B)` (no buys if `λ ≤ 0`). When `λ < 1` it is multiplied by
   `1 − 4ε` (`ε` = float64 machine epsilon) so floating rounding cannot create negative
   cash; the oracle uses exact `λ`, and the difference is below 1e-15 relative.
   Lots are then rounded down; a buy rounded to zero pays no fixed fee. A scaled buy
   whose notional is ≤ 1e-12 × NAV at the fill (mid prices) is cancelled as
   `insufficient_cash`. Found by the oracle comparison: float cash residue of ~1e-17
   otherwise produced 1e-18-share "dust" buys that would each pay a full fixed fee.
6. Unfilled remainders are **cancelled**, never carried forward.

**Implicit cost.** `I_i = Δq_i (X_i − m_i) ≥ 0` (spread + impact). **Explicit cost** `F_i`.

## 5. Accounting state and identities

State: cash `C`, quantities `q_i ≥ 0`, average cost `a_i`, cumulative realised P&L `R`,
fees `ΣF`, dividends `ΣD`. Average-cost method:
buy `Δq` at `X`: `a ← (q a + Δq X)/(q + Δq)`; sell `Δq` at `X`: `R += |Δq|(X − a)`.
Splits: `q ← k q`, `a ← a/k`. Unrealised `U = Σ q_i (P_i − a_i)`.

Identities checked every period by `reconcile()` and by the oracle:

* **I1 valuation:** `NAV_t = C_t + Σ_i q_{t,i} P_{t,i}`.
* **I2 P&L attribution:** `NAV_t − NAV_{t−1} = Σ_i q_{t−1,i} P_{t−1,i} r_{t,i}
  + Σ_{fills at t} Δq_i (P_{t,i} − X_i) − Σ_{fills at t} F_i`.
  Holding P&L uses start-of-period quantities; for close fills at `t` the trading term is
  `−I_i` exactly.
* **I3 trade-log replay:** `q_T` equals the replay of the trade log (fills and splits)
  from zero.
* **I4 cash replay:** `C_T = C_0 − Σ Δq X − Σ F + Σ dividends`.
* **I5 P&L decomposition:** `NAV_t = NAV_0 + R_t + U_t − ΣF_t + ΣD_t`.
* **I6 constraints:** `C_t ≥ 0`, `q_{t,i} ≥ 0`, gross exposure `Σ q P / NAV ≤ 1 + 1e-12`
  after fills (price moves alone cannot create leverage without margin).

Floating point: float64 throughout the engine. Identities are checked to a relative
tolerance `1e-12 × max(1, |NAV_0|)` per step; disagreement with the oracle on randomised
portfolios with `NAV_0 = 1` must be ≤ 1e-12 absolute (ACCEPTANCE_CRITERIA §M3).

## 6. Reporting

Per period: NAV, cash, positions, gross/net exposure (`Σ|qP|/NAV`, `ΣqP/NAV`; equal
for long-only), holding P&L, trading P&L, fees, implicit costs, dividends, traded
notional and turnover `Σ|Δq| m / NAV_{pre}`. Trade log: decision period, fill period,
fill event, asset, requested/filled quantity, mid, execution price, fee, implicit
cost, cancellation reason. Performance metrics: `docs/M3_PERFORMANCE_METRICS.md`.

## 7. Synthetic data mapping (M1 adapter)

M1 `returns[t,i]` are simple excess returns over `(t−1,t]`. The adapter builds a
total-return price `P_t = P_{−1} Π_{u≤t} (1 + r_u)` with `P_{−1} = 100`, no dividends
or splits, `open = None`, and treats **cash as earning exactly zero** (consistent with
excess returns; a risk-free accrual is not modelled). It rejects `r ≤ −1`. Features are
`market.signals` only. Execution conditions come from configuration constants, or
for `cost_liquidity@1.0.0` from its quote arrays (full spread/2 → half-spread,
proportional, fixed, volatility rate). These are *ex-post execution inputs*, not
research features (D-042). No liquidity volume exists in M1; any finite `L` is an
explicit configuration assumption, not an empirical estimate.

## 8. Out of scope (v1)

Short selling, margin, leverage, derivatives, borrow costs, financing, risk-free
accrual on cash, intraperiod order books, partial-fill carry-over, limit orders,
taxes, multiple currencies, empirical impact calibration.
