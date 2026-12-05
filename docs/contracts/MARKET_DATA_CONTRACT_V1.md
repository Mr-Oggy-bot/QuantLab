# Market data contract v1

**Proposed for cross-agent review.** M2 supplies observable records and temporal
queries. M3 owns order timing, fills, accounting and the execution clock.

| Record | Identity and payload | Time semantics |
|---|---|---|
| Price bar | Stable instrument ID, venue, interval, currency, raw OHLC and optional volume | Interval end is the observation. Completed bars are usable from their availability instant. |
| Total return | Instrument or index ID, interval, decimal simple return, explicit adjustment basis | The return is realized at interval end. A label for a decision must start at or after that decision. |
| Corporate action | Stable action and instrument IDs, split ratio or cash per pre-action share and currency | Announcement/publication and ex-effective time are independent. Apply only eligible actions effective in the accounting interval. |
| Corporate action coverage | Instrument ID, certified start and end of the interval covered by the action feed | A return computed from raw bars requires coverage known by the decision. Coverage must come from evidence about the feed. |
| Treasury yield | Curve ID, tenor, par yield in percentage points | Source date identifies the observation. Historical files can be snapshot-only without a release archive. |
| Macro observation | Series ID, units, reference-period end, nullable value and vintage classification | Preserve every version and its independent availability. |
| Instrument metadata | Stable instrument ID, currency, venue, active status and effective time | Select the version known at the cutoff, then apply its effective-time rule. |
| Universe membership | Universe and instrument IDs, membership state and effective time | Reconstruct membership from known, effective events, including removals and delistings. |
| Exchange calendar and session | Venue, calendar version, session ID, open and close | A schedule is dated information and can be known before the scheduled session. |
| Feature availability | Evaluation key, decision, value, latest input availability and dependency receipts | The compiler emits a value only after every dependency is eligible. |
| Dataset manifest | Schema/transform versions, immutable content ID, raw parent receipts, row counts and quality | A dataset version pins reproducible inputs and policy. It carries no inference oracle state. |

The minimal proposed execution input is an immutable `PriceBar` and
`TradingSession` stream with `InstrumentMetadata` and `CorporateAction` records
for instruments that need position accounting. All timestamps are aware UTC
instants and raw prices use currency per share. Volume uses shares. A close
decision cannot earn the bar ending at that close. M3 must specify when the
order can fill and which price is available at that fill. A realized `TotalReturn`
may be used for evaluation or reconciliation, independently of order execution.
For disjoint trading sessions, `PriceBar.previous_close` explicitly links a bar
to the prior session close. A missing link cannot establish overnight adjacency.

M1 `Observations`, `SyntheticMarket.predictive_pairs` and array contracts stay
intact. M2 `TemporalView` exposes a fixed decision cutoff over calendar records.
Both interfaces enforce the same next-period convention. Any bridge requires an
explicit session mapping, source provenance and a decision/execution convention
agreed by both tracks.
