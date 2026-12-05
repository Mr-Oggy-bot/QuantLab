# Independent integration audit remediation

Independent audit `c8fa3bc` reviewed the source merge `013b0e7`. The original
suite reproduced `4 failed, 72 passed in 2.30s` when run with `--runxfail`.
The recorded command and four assertion failures are preserved.
[Original-checkpoint reproduction](../results/integration/m2_m5/audit-original-013b0e7.txt)

The separate prior working-tree bridge partially covered the feasibility and
ledger findings. Its discovery cohort still scored a single instrument and
declared a next-open fill against a close-to-close label. This remediation
applies to the working tree and the owner-authorized new analysis checkpoint.
The original audit branch and experimental history remain intact.

| Finding | Counterexample and cause | Correction and verification | Remaining scope |
|---|---|---|---|
| AUD-M5-01 | Swapping a predictive asset into column zero changed IC. Scoring ignored all other assets. | Equal-asset time-series estimand with distinct cross-sectional and pooled summaries. Original permutation assertion, independent Pearson oracle and opposed-sign/constant examples. | No pooled independence assumption or panel significance. |
| AUD-M5-02 | The historical planted terminal was already offered and the volatility gate was named for `signal0`. | Anonymous feature ordering and generic interaction and conditional forms. Original inverse-relabel assertion and new grammar-vs-terminal challenge. | Generic search can miss an eligible mechanism. |
| AUD-M5-03 | An otherwise identical masked expression omitted leading observations. | Candidate-independent cohort, explicit warmup, per-asset missingness, and abstention for holes. Independent masked counterexample. | The policy can discard incomplete expressions. |
| AUD-M5-04 | Repeated sign or scale variants inflated reported family counts. | New benchmark retains raw trials and reports distinct seed/structural family counts. Historical counts preserved. | Alias counts carry no estimate of an effective independent hypothesis count. |
| AUD-M5-05 | All six historical null threshold crossings reversed sign. Absolute assessment discarded orientation. | Frozen discovery sign; independent assessment labels both directions, reversals and inconclusive scores. Reversal mutation and signed analytic tests. | Threshold outcomes are descriptive. |
| AUD-X-01 | Horizon-one predictive return was already over at the delayed fill. | Explicit close-to-close interval contract, label start/end, submission clock and rejection of mismatched or unsupported openings. Independent horizon and delayed-fill example. | Same-close economics is idealized; open-to-close labels are outside the adapter. |
| AUD-X-02 | M4 and M3 accepted different solver residuals. | Retain the earlier audited single-coordinate feasibility repair and hard cash/box checks. Boundary and silent-normalization mutant remain active. | Long-only, unleveraged contract. |
| AUD-X-03 | A descriptive IC ignored turnover, fees, and partly realized intervals. | Classify marginal and incremental statistical scores separately. Paired M3 accounting for delayed-fill gross and net outcomes with declared costs. | Synthetic cash benchmark and declared fill assumptions. |
| AUD-M2-01 | A window silently ended at the previous close when the latest observation was late. | Exact market reference by default, source-specific carry windows when declared, and witnessed reference/availability checks. Original stale rejection plus explicit carry test. | No universal macro freshness bound. |
| AUD-M3-01 | An exact decimal 29-lot decision floored to 28 under binary sizing. | Rational sizing on the declared decimal grid for lot orders. Original grid assertion and adjacent input tests. | Fractional orders retain floating arithmetic; venue lot precision remains an input contract. |
| AUD-M4-01 | A vacuous validation call used a label's own availability as cutoff. | Remove the redundant call. The actual fit-cutoff filter remains and matches the original independent training-pair oracle. | Calibration limitations carry forward. |
| AUD-M4-02 | Values-only momentum could be joined one or more periods early. | Add an indexed entry point and retain the original values wrapper. | Existing callers must adopt indexed joins when matching returns. |
| AUD-INT-01 | Future M3 events were routed to the shared root despite a separate historical snapshot. | Publish a per-run chain with its own manifest anchor. The read-only provenance index verifies all original sources and M5 chains. | Original ledgers keep their historical schemas. |
| AUD-INT-02 | Source merge lacked integrated adapters. | Earlier working-tree bridges now enter the pinned remediation source, with independent and cross-component regressions. | Formal acceptance and real-market scope remain open. |

The maintained audit tests were imported from `c8fa3bc`. The original four xfail
assertions were retained and their marks removed. The older characterization
checks now exercise explicit carry, the decimal lot grid, the defined asset
estimand and generic gates, and candidate completeness. The original
characterizations remain available at `c8fa3bc`. The first focused remediation
run returned `2 failed, 145 passed in 28.06s`: two additional project tests
expected the earlier mixed-reference diagnostics. The revised tests exercise both
the freshness and mixed-reference rejection branches.

The repeated focused run returned `147 passed in 14.99s`. `python
scripts/audit_remediation_mutations.py` returned `AUDIT REMEDIATION MUTANTS
DETECTED: 8/8`. [Focused run logs](../results/integration/m2_m5/remediation/preflight/)

Formal M2–M5 acceptance remains open. Re-audit the pinned checkpoint using
[the handoff](../coordination/CODEX_REMEDIATION_HANDOFF.md).
