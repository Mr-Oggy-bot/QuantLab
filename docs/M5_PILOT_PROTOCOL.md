# M5 synthetic recovery pilot preregistration

The [fixed configuration](../campaigns/m5_recovery_v1/prereg.toml) pins the
six designs, seed rule, identical attempt and work quotas, assessment size and
screen thresholds. The registered repetition count is intentionally small.
No threshold is estimated from the synthetic assessment suffix.

| Case | Ground truth and information boundary |
|---|---|
| A | M1 iid null. All functions of the eligible observable prefix have zero population mean edge. |
| B | M1 planted current signal, independent junk, zero signal persistence. |
| C | B with a contemporaneous correlated proxy constructed from the current signal and independent observed noise. The proxy has marginal information and loses incremental information given the current primary signal. |
| D | B with an exact observable copy of the primary signal. Canonicalization preserves distinct input identities. Attribution records why the copy is redundant. |
| E | Persistent M1 planted signal. Both lagged signals and current returns inherit marginal information. Conditioning on the current planted signal removes that inherited edge. |
| F | Symmetrically stationary two-state M1 market with opposite slopes, distinct variances and an independent new signal. The next-state-specific slope is known to the scorer. An observable return-volatility predicate is a proxy and does not reveal actual state. |

Seeds are `seed_root + 100 * case_index + replication_index`, with zero-based
indices. Each algorithm and penalty arm sees the same discovery prefix for a
seed. Source inputs are M1 observations with deterministic proxy rows in C and
D. Assessment evaluates the selected expressions on the full synthetic input
grid from the last discovery decision, so the first assessment label ends one
step after the discovery cutoff. The label intervals are disjoint. History before
the cutoff can warm up causal assessment features. This suffix is synthetic
research data and does not use the sealed-final workflow.

Score at the first registered instrument. Marginal IC and partial IC controlling
for the current observed return use common finite rows. Both are descriptive.
Rank by coverage times `abs(IC) + 0.5*abs(partial IC)` less the registered
complexity penalty. An undefined partial IC contributes zero to the objective
and remains undefined in the receipt. Report input count and centered empirical
rank of contemporaneous inputs as distinct measures.

For B–E, count a path as recovered when a selected direct current-signal expression
passes both assessment screens. For F, separately screen a selected `where` using
an observable return-derived predicate and a primary signal branch. Its screen
cannot establish recovery of the oracle regime-conditioned mechanism. Report
known-null candidates passing the marginal screen as false exploratory leads.
Leave unsupported claims unresolved. Compare graph labels with the independent
registered inputs in the anchor table. F's return-only and lag-only nulls follow
from independence of the new signal from prior returns and lagged signals. Graph
abstention on those inputs contributes to incomplete coverage.

Assessments do not return to the search engine. Every tested or abandoned
candidate receives a ledger entry. Report selection, redundancy, cost and recovery
for both penalty arms. A smaller selected expression is a cost measurement and
does not confer truth. No p-value, Diebold–Mariano gate or multiplicity-adjusted
discovery threshold is used. Live or sealed datasets are outside the protocol.
