# Execution contract v1 (M3 ⇄ M2 integration proposal)

Owner: M3 track (`agents/claude-m3`). Consumer of M2 point-in-time data.
Status: **proposal**, committed early for the M2 track to review. Nothing here asks M2
to change its storage design; it states what the execution engine needs at its input
boundary. Timing semantics: `docs/M3_EXECUTION_SPECIFICATION.md`.

Python reference: `quantlab.backtest.contracts` (`MarketPanel`, `ExecutionConditions`,
`ExecutionConfig`, `StrategyView`, `BacktestResult`).

## 1. Input: `MarketPanel` (observable data)

One immutable panel per backtest. Row `t` contains **only facts whose availability
time is ≤ the event they are attached to** (open facts ≤ OPEN(t), close facts ≤ CLOSE(t)).
Producing the rows by an availability-time as-of join is the M2 responsibility; the
engine validates shape, finiteness and monotone time, and cannot detect a mis-joined
value whose timestamp is correct (see §5).

| Field | Shape / dtype | Required | Meaning |
|---|---|---|---|
| `period_index` | `(T,)` int64, strictly increasing | yes | engine clock |
| `close_time` | `(T,)` datetime64[ns] or int64 | yes | availability time of the close row |
| `instrument_ids` | `(N,)` str | yes | stable identifiers (no reuse) |
| `close` | `(T,N)` float64 > 0 | yes | **unadjusted** executable close |
| `open` | `(T,N)` float64 > 0 or `None` | no | executable open; `None` forbids `next_open` |
| `dividend` | `(T,N)` float64 ≥ 0 | yes (zeros allowed) | cash per pre-action share (held at CLOSE(t−1)), ex-date `t`; applied before a same-day split |
| `split_factor` | `(T,N)` float64 > 0 | yes (ones allowed) | new shares per old share at `t` |
| `tradable` | `(T,N)` bool | yes | false ⇒ orders cancelled at that fill event |
| `features` | `(T,N,K)` float64 | yes (K may be 0) | strategy-visible signals, available at CLOSE(t) |
| `feature_names` | `(K,)` str | yes | provenance labels |
| `provenance` | mapping str→str | yes | snapshot hashes, source ids, vintage policy |

Rules:
1. Prices are **not** dividend- or split-adjusted. Supplying adjusted prices **and**
   dividends double counts income (mutation `m3_double_counted_dividend`).
2. Revised data must be labelled in `provenance` (`"vintage_policy": "first_release" |
   "as_revised"`).
3. Missing prices are not forward-filled by the engine. M2 must either supply a value
   with `tradable = False` and a documented fill rule, or drop the instrument.
4. No survivorship-free claim is implied by a panel; universe provenance belongs to M2.

## 2. Input: `ExecutionConditions` (environment-side, never strategy-visible)

Arrays `(T,N)` float64, finite, ≥ 0: `fixed_fee` (currency per nonzero order),
`proportional_rate`, `half_spread_rate`, `volatility_rate`, `impact_coefficient`,
`liquidity_notional` (`+inf` allowed = unlimited). Indexed by the **fill** period.
Values are synthetic assumptions unless their provenance says otherwise; they are not
real-market impact estimates.

## 3. Input: `ExecutionConfig`

`timing ∈ {"close","next_open"}`, `delay ≥ 0`, `rebalance_every ≥ 1`,
`initial_cash > 0`, `lot_size ≥ 0` (0 = fractional), `participation_cap ∈ (0,1]`,
`long_only = True` (v1 supports nothing else).

## 4. Strategy interface

```python
class Strategy(Protocol):
    name: str
    def target_weights(self, view: StrategyView) -> np.ndarray: ...  # shape (N,)
```

`StrategyView` contains read-only copies: `t`, `close[:t+1]`, `open[:t+1]` (or
`None`), `dividend[:t+1]`, `split_factor[:t+1]`, `total_returns[:t+1]`,
`features[:t+1]`, `tradable[:t+1]`, and the portfolio snapshot after events up to the
decision (cash, quantities, NAV). It never contains execution conditions, generator
ground truth or oracle state.

## 5. Output: `BacktestResult`

* `nav (T,)`, `cash (T,)`, `positions (T,N)`, `gross_exposure`, `net_exposure`,
  `holding_pnl`, `trading_pnl`, `fees`, `implicit_costs`, `dividends_received`,
  `traded_notional`, `turnover` — all `(T,)` unless stated, recorded at MARK(t).
* `trades`: list of `TradeRecord(decision_period, fill_period, fill_event, asset,
  requested_qty, filled_qty, mid, exec_price, fee, implicit_cost, reason)`.
* `realized_pnl`, `unrealized_pnl` `(T,)`; `config`, `panel_provenance`,
  `engine_version`.
* `reconcile(result, panel)` returns the maximum violation of identities I1–I6.

## 6. Responsibilities and open questions for M2

| Item | Owner |
|---|---|
| Availability-time as-of join, vintages, sealed partitions | M2 |
| Rejecting panels whose `close_time` is not monotone | M3 engine |
| Corporate-action records (raw dividends/splits) and their availability | M2 supplies, M3 applies |
| Distinguishing raw vs adjusted prices | M2 labels, M3 requires raw |
| Cost/liquidity parameters for real instruments | **unresolved**; no empirical source approved |

Alignment with `MARKET_DATA_CONTRACT_V1` (read-only from `agents/codex-m2` @ 72e98f9):
M2 publishes UTC-instant `PriceBar`/`TradingSession`/`CorporateAction` records. A bridge
to this array panel needs an explicit session → `period_index` map; it uses
`previous_close` links to establish adjacency (a missing link ⇒ no return for that
period, never a forward fill); it may derive `liquidity_notional` from bar volume only
under a documented participation assumption.

Open: (a) calendar → `period_index` mapping for non-trading days; (b) delisting returns;
(c) how sealed-partition access tokens propagate into a backtest manifest. M3 will not
read any real or sealed data before M2's gate and partition approval.
