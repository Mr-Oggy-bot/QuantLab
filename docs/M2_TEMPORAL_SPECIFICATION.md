# M2 temporal and mathematical specification

Each record has an observation instant (reference time), an availability instant
(the earliest usable time supported by the source evidence), and an ingestion
instant (when these raw bytes were collected). Event time marks the event being
observed, publication time marks dissemination, effective time marks when a fact
applies, and revision time identifies a revised vintage. Publication, event,
effective and revision clocks are explicit where known. A decision is the cutoff
for its information set. Execution is a separate instant at or after the decision.

All comparisons use aware UTC instants. Offsets supplied with an IANA time zone
must resolve to the same local wall time. A DST fold can encode two distinct
instants with different offsets. A nonexistent wall time is refused. A provider
with date-only evidence uses a documented conservative availability bound.
Historical availability may precede the collection date if vintage evidence
supports it. Treasury CSV observations use the recorded collection instant.
The ALFRED-format fixture uses the beginning of the next New York calendar day
for date-only vintages. The first row is labelled earliest archived and carries
no assertion that the archive includes the original release. For that fixture,
the revision clock is the date-bound availability proxy. Publication remains
unknown at time-of-day precision.
The fixture adapter refuses vintage histories with internal gaps or a terminal
interval that ends before the snapshot date. Otherwise the as-of view could
carry a previously archived value into an uncovered interval. Source-reported
missing values remain explicit.

An as-of view at decision \(d\) selects records with availability \(a \le d\).
Within each kind, series, dimension and reference timestamp, the eligible version
with greatest availability wins. Equal-availability versions for the same
reference observation cause a conflict. Observations must reference an event
already occurred by publication (or availability if publication is unknown).
Actions and calendars may announce future effective events. Membership uses its
latest known version and requires the state to have taken effect by the decision.
Unknown coverage, explicit missing values and unavailable observations remain
distinct. Exact-reference queries reject missing or unavailable observations.

The next-period rule from [the mathematical specification](MATHEMATICAL_SPECIFICATION.md)
requires that a selected label interval start at or after the decision and that its
realization is after its start. Training additionally requires label availability
at the training cutoff. Sealed final data is placed outside the dataset store and
the confirmation loader consumes a pre-registration receipt before opening its
hash-pinned object. The loader and receipt tests use disposable dummy bytes.

## Feature evaluation

- Lags count eligible observations. Explicit missing rows remain in the sequence
  and block an input that would use them. Market windows must be consecutive in
  interval time. Volatility is the population standard deviation of the trailing
  sample. Rolling return compounds the corresponding simple returns.
- EW mean initializes with the earliest value in its trailing window and updates
  with `mean += alpha * (value - mean)`. There is no fitted decay parameter.
- Price-based momentum compounds eligible close-to-close total returns. For each
  interval, start with one share. At each effective timestamp, add cash per
  pre-action share and apply the split multiplier. The interval return is ending
  marked wealth divided by the starting close, less one. Cash stays uninvested
  within an interval. Missing action coverage, gaps and ambiguous currency fail.
- Yield spreads subtract the shorter tenor from the longer tenor in percentage
  points at the same reference timestamp. Cross-sectional z-scores use the
  population mean and standard deviation of eligible members whose inputs share a
  reference timestamp and unit. Historical z-scores use separately reconstructed
  feature values at strictly earlier fit decisions. Missing values are rejected
  at feature evaluation. No imputation parameter is estimated.
- A witness is a dependency tree rooted at the decision. Each source contributes
  a raw hash and row locator, together with its availability and its evaluation
  cutoff. An internal node inherits the maximum input availability. Validation
  checks the local cutoff inequality and monotone evaluation cutoffs recursively.
  This witnesses the eligibility of dependencies supplied to the compiler. The
  provider's timestamp accuracy and the completeness of its records require
  independent evidence.

## Paired synthetic alignment procedure

The registered fixture starts with eight binary signals and eight balanced
next-period returns. Each macro reference has an original value available at the
decision and a revision published with the next-period return. The revised level
is deliberately set equal to that return's sign. The audit-only naive join uses
the last available vintage by reference date. The eligible join fixes the decision
cutoff before selecting the vintage. A second, unchanged series provides a ranking
reference. All inputs and labels are deterministic.

The paired experiment reports Pearson correlation, the OLS intercept and slope
with an intercept, the mean signed simple return, and an absolute-correlation
ranking. With balanced ±1 signals and returns equal to ±\(s\), the intercept is
zero and the slope and mean signed return both equal \(s\) times the mean product
of the two sign vectors. The economic calculation is gross of trading costs.

For the significance diagnostic, H0 assigns positive labels uniformly across
balanced label permutations conditional on a fixed signal. H1 is two-sided
association. The statistic is the absolute sum of signal-label products. Its
conditional reference distribution enumerates all assignments. With \(n\)
positive labels and \(n\) positive signals out of \(2n\) positions, the count of
assignments sharing \(k\) positive positions is \(\binom{n}{k}^2\), giving
absolute statistic \(|4k-2n|\). The independent count checks the implementation.
Size is enumerated under H0 and power under the registered two-point extreme
alternative. The exchangeability assumption fails for the purpose-built naive
revision. Its p-value is an apparent significance diagnostic. Serial dependence,
feature selection using labels and unbalanced labels are outside this calibration.
