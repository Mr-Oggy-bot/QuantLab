# M5 constrained mathematical hypothesis discovery

The owner authorized a provisional M5 track from `0986e77` while M2, M3 and formal
M4 acceptance remain open. Search consumes observable synthetic input. Evaluation
may score frozen expressions against the synthetic truth registry. No search
input includes a generator, latent state, a holdout accessor, or a filesystem path
encoded in an expression. Statistical falsification and multiple-testing correction
remain M6 work. Economic eligibility requires an accepted M3 execution contract.

## Language and information set

An expression is a finite tree of registered operations with typed literal fields.
An input has a semantic dimension (score, return, price with currency, yield in
percentage points, or Boolean) and axis (instrument panel, shared series, or
scalar constant). A hypothesis also fixes a positive horizon in decision steps.
For horizon `h`, the label is the single-period return ending at decision `t+h`.
`h=1` is QuantLab's standard next-period predictive alignment. Model discovery
receives only a chronological prefix whose labels have also become available.
Prefix arrays own their data and have no backing view into the assessment suffix.

Calendar decisions use the M2 eligibility rule before exposing source cells.
Instrument-panel fields require the same exact reference instant across their
registered instruments. A shared macro or yield series can use the latest
eligible reference observation. A missing cell is masked. Time operations use
the registered decision grid and cross-sectional transforms require a complete
same-origin panel to avoid a silently changing comparison set. Instrument IDs,
source availability policy, dataset hash and horizon form the information-set
receipt. A Boolean mask has its own validity flag so a missing test cannot be
treated as false. Arithmetic overflow, zero denominators and zero dispersion
produce invalid cells. The scorer records their impact on coverage and can abstain.

| Operator | Types and mathematical semantics | Dependency and domain |
|---|---|---|
| `input`, `constant` | Named typed observable or finite scalar score | Input uses the verified decision cell. Constants use no data. |
| `add`, `sub`, `neg` | Same semantic dimension and additive arithmetic | Pointwise. Currency codes must match for prices. |
| `mul`, `div` | A score can scale a numeric field. Identical numeric dimensions can be divided to yield a score. | Pointwise. Denominator must be nonzero. |
| `lag` | Preserve type and shift by a positive number of decision steps | Reads past origins only. Masks warm-up cells. |
| `mean`, `volatility` | Trailing mean; trailing population standard deviation of returns | Complete trailing window, at least two steps for standard deviation. |
| `ewmean` | Trailing window with weights proportional to `(1-alpha)^j`, `j=0` at the most recent row | Fixed finite window, `0 < alpha <= 1`. |
| `momentum` | Compounded simple total return or arithmetic excess-return sum over a trailing window | Total-return inputs must be at least −1. |
| `rank` | Fractional cross-sectional midrank within the same registered panel | Numeric instrument panel, at least two instruments and nonconstant scores. |
| `risk_adjust` | Divide a return signal by a positive return-risk estimate, giving a score | Both inputs are eligible by the origin. |
| `spread` | Long-tenor yield minus short-tenor yield | Matching yield units. Intended for paired yields at the same eligible reference observation. |
| `gt`, `where` | Typed comparison and typed selection | Matching comparison units and branch units. The condition must be observed and both branch expressions must be legal. Runtime validity follows the selected branch. |

Regime hypotheses use observed threshold predicates and `where`. Oracle regime
state is reserved for evaluation. Economically interpretable factors use declared
units and explicit score coefficients. The grammar permits arithmetic over
named inputs and registered functions only.

## Canonical identity and complexity

Canonicalization orders commutative binary arguments, folds finite scalar
arithmetic where defined, and cancels double negation. It preserves floating
point evaluation grouping, missingness, reference-time and validity rules.
Algebraic identities that can hide unavailable inputs, division by zero or
rounding changes are excluded. Correlation and sampled numerical equivalence
are recorded as evidence, without collapsing the expressions into one identity.
The key also binds the language version, input types and horizon. Per-tree depth,
operator count, distinct input count, maximum trailing lookback and deterministic
work are explicit. The centered rank of contemporaneous observable inputs is
reported as an empirical linear dimension. Penalized
ranking adds coverage and work to an exploratory predictive objective.

## Search and attribution

Use random generation, bounded exhaustive enumeration over the declared finite
grammar, beam search, and evolutionary search with a common grammar and budgets.
All methods begin with the observable terminals and one return-volatility gate
when its inputs are present. Enumeration traverses the finite terminal-attachment
grammar in breadth-first order until its budget. Evolution also recombines two
scored parents. Beam and evolutionary parent selection use discovery scores only.
Record raw proposals, canonical duplicates, failed or over-budget candidates,
and all evaluated scores. An attempt cap bounds proposal generation. A work cap
uses weighted cell operations, including window length. It lets the algorithms
use the same quota without presuming identical measured CPU time. Rank by
absolute marginal and incremental IC on common eligible observations, adjusted
by declared penalties. Ranking scores carry no nominal statistical significance.

The ledger records the intent before each evaluation and subsequently records
its outcome. Hash-chained receipts are pinned by a manifest with event count and
final digest. The complete family includes numerical failures and duplicates.
A frozen synthetic assessment suffix is evaluated only after search. There is no
sealed data adapter in the discovery package.

The attribution prototype uses typed graph nodes for expressions, information
sets and mechanisms. Registry-supported edges distinguish direct and inherited
prediction, conditional redundancy and incremental information. Correlated proxy
and exact-copy controls demonstrate why marginal association alone is insufficient.
Regime truth is scoped to the named DGP and observed or scorer-only information
set. Unrecognized or unidentifiable expressions get explicit abstentions. Neither
a graph edge nor a large selected IC is an established causal relationship.

## Prospective independent-audit remediation

The sections above describe the frozen M5 recovery pilot. New searches use a
name-neutral grammar and a fixed comparison cohort across instruments. Their
primary estimand is the equal-instrument mean of within-instrument time-series
IC. Cross-sectional and pooled Pearson IC are separate descriptive outputs.
Assessment freezes direction on discovery data and reports an opposing sign
separately. Discovery has statistical and incremental statistical outputs.
Gross and net synthetic outcomes require interval-matched M3 accounting.
The [challenge specification](M5_DISCOVERY_CHALLENGE_SPECIFICATION.md) defines
the prospective estimator, missingness, warmup and benchmark commitments.
