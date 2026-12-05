# Unified financial contract for synthetic integration

The supported execution scope is a fixed, ex-ante roster of active instruments on
one venue, one currency and one pinned synthetic calendar. Dataset receipts bind
the records, calendar version and raw parents. Each session has a stable ID and
an open and close instant in UTC. Contiguous ordinal periods follow that ordered
session sequence. Weekends and holidays have no rows. A missing scheduled bar,
unknown action interval, unsupported cancellation, universe change or changed
venue/currency invalidates the panel.

## Clocks and returns

| Clock | Binding |
|---|---|
| Economic event | Session open or close for marks, effective open for supported corporate actions, observation instant for signals |
| Availability | Earliest admissible time for the data version in the strategy information set, recorded separately from its event |
| Decision | Session close. Features must be eligible at their historical decision, with observation and vintage provenance |
| Execution | The configured subsequent open or close. Close with zero delay is an idealized same-close assumption |
| Label | Close-to-close interval from the feature decision to the next registered close. Realization and label availability are distinct |
| Fit | Cutoff, eligible training origin identities, latest availability, model and fit identity, and forecast origin and horizon |

Raw first-release OHLC is the source for reconstructing economic event marks. A
delayed close stays in its original session. Reconstructed marks and mark-based
portfolio state are internal to execution. Integrated strategies receive a
decision period and stable instrument IDs and acquire their signals through an
availability-filtered M2 view. Historical features use the vintage that was
eligible at each feature decision. Later revisions can enter a new eligible
decision without rewriting any earlier input. A raw mark models venue access at
the declared event. It supplies no evidence that the dataset subscriber could
have submitted an order at that price. The M3 sizing rule still uses the
venue-side decision close and NAV, even when the strategy's data feed is delayed.
Modeled execution costs, sizing, fills and trades remain execution-side facts.

For consecutive closes `P_prev` and `P`, the supported per-share return is
`(split * P + dividend) / P_prev - 1`. Cash dividends are per pre-action share
and accrue at the ex-date open, before a co-timed split. The panel requires
coverage for the preceding-close interval and open-only actions. The accounts
use raw marks and explicit actions, and cash earns zero. Synthetic M1 excess
returns can be interpreted as simple returns only in the explicitly declared
zero-cash-rate construction. M2 `realized_return` supplies the accounting
comparison from independent records. A bound of `16 * eps * (1 + abs(r))` covers
the supported single split and single dividend and the binary64 operations
leading to the return. The unit term covers cancellation near zero. Nonfinite
values and unsupported arithmetic ranges are rejected.

## Decision instructions

| Instruction | Effect |
|---|---|
| No new order, with optional abstention reason | Existing pending orders stay scheduled |
| Explicit target allocation | An ID-bound long-only allocation is checked against declared cash, budget and box; M3 sizes relative to projected positions |
| Explicit liquidation | Cancel outstanding orders, then order zero exposure against currently held positions |
| Zero target exposure | Size towards a zero target relative to projected positions under normal scheduling |
| Cancel pending | Cancel outstanding unfilled orders; keep current holdings |

Decisions operate after fills that already occurred at that close. A liquidation
request is subject to execution eligibility, lot size, participation and timing.
Cancellation receipts identify the original order and cancellation period.
Abstention is portfolio-wide. Liquidation and zero exposure are distinct
instructions even where their filled outcomes coincide. Competing candidate
signals have to resolve to one instruction per decision. Discovery scores and
statistical associations provide no execution eligibility or economic claim.

## Discovery and fitting

The integrated entry points admit M2 synthetic dataset versions and M1's
observable-only export. Sealed confirmation remains a separate acquisition
mechanism. Search records retain each proposal and paired outcome, and use a
fixed comparison cohort of published labels and controls. A candidate missing
an input on that cohort abstains with its effective sample and missingness.
Return controls use the last published return as of each decision, with the
reference timestamp retained. First-release training labels enter only after
their own publication cutoff. The strategy verifies that discovery used exactly
the eligible fit-cutoff cohort, then freezes selection and model coefficients.
Descriptions of fit and strategy returns retain separate information-set and
accounting provenance. Purged cross-validation, real-data source approval,
broader corporate-action rules, mandatory halts, financing, delisting value, FX
and statistical discovery error control are outside this integration scope.

## Forecast interval and economic claim

An M5 endpoint at horizon `h` labels the single close-to-close increment from
`t+h-1` to `t+h`. A close-execution delay `d` binds only to `h = d + 1`.
Opening fills fall on different intervals and are refused for these labels.
Receipts retain the forecast clock, maximum eligible feature availability,
submission, scheduled execution and both label endpoints. An order with no
complete holding interval in the pinned calendar abstains. An idealized
same-close simulation has no executable economic classification. Delayed-close
evaluation records paired gross and net synthetic returns versus zero-yield
cash, with actual accounts and declared fees, spreads and fill constraints.
