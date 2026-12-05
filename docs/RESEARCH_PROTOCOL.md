# Research Protocol

This protocol binds every human and agent contributor (see AGENTS.md). If it conflicts with
convenience, the protocol wins. Any change to it is recorded in DECISIONS.md and takes
effect prospectively only.

## 1. Data partitions

| Partition | Purpose | Access rule |
|---|---|---|
| `synthetic_ground_truth` | Validating generators, tests and the pipeline itself (C1–C5) | Unrestricted. Every run is still manifested. |
| `discovery` | Automated hypothesis generation (M5) | The search engine may read it freely. Every evaluation is ledgered. |
| `development` (validation) | Model selection, falsification battery, threshold calibration | Read only through the experiment runner (ledgered). |
| `sealed_final` | One-shot confirmation of pre-registered hypotheses | Unreachable from discovery code. Opened once per pre-registered hypothesis set. Every access is ledgered. |

M0 permits only `synthetic_ground_truth`, and the config schema enforces this.

**Sealing mechanism (to implement in M2, design fixed now).**
1. Partition boundaries are dates fixed in a versioned file **before any real data is
   inspected**. Defaults are proposed in M2 and approved by a human.
2. Sealed rows are stored separately (`sealed/`, git-ignored). Their SHA-256 is committed to
   the repository.
3. Loading sealed data requires a pre-registration record. The record holds the hypothesis
   ids, the exact evaluation config hash and the decision thresholds. It must already exist
   in the ledger before the load.
4. The loader appends an access event. A second access for the same hypothesis set is
   refused unless it is filed as a *new exploratory experiment* that cannot confirm anything.

## 2. Chronology and execution timing

* Every feature declares its availability lag: observation time → publication time →
  availability time. Features are joined on **availability** time only.
* Decisions at the close of `t` earn `t+1` or later (MATHEMATICAL_SPECIFICATION.md §1).
  Execution delays are explicit parameters (M3).
* Evaluation is walk-forward or expanding-window. Random K-fold on time series is forbidden
  unless combined with purging and embargo **and** justified.

## 3. Overlapping labels, purging and embargo

Training sample `j` has label interval `[t_j, t_j + h]`. Any training sample whose label
interval intersects a test-sample interval is purged. An embargo of `e` periods after each
test block removes serial-dependence leakage. `e` must be at least the dependence horizon
estimated on development data, and at least `h`. Purging and embargo are implemented and
property-tested in M3/M6 before any cross-validated result is reported.

## 4. Real-data hazards

* **Revised macro data.** Use first-release/vintage series (e.g. ALFRED vintages) when the
  question involves macro conditioning. A latest-vintage series may only be used if the
  analysis is labelled *as-revised (not point-in-time)*.
* **Survivorship.** Free sources do not provide point-in-time equity universes. QuantLab
  will **not** claim survivorship-free equity cross-sections unless a source supports it.
  Default real-data universes are fixed ETF lists chosen *ex ante* with recorded rationale,
  plus Treasury/macro series. Known residual survivorship is stated in each dossier.
* **Corporate actions.** Adjusted prices are recomputed or verified against raw prices plus
  split/dividend records where available. The adjustment method is recorded per snapshot.

## 5. Pre-registration and thresholds

Before any campaign or real-data confirmation run, a pre-registration file under
`campaigns/<id>/prereg.toml` fixes:
* hypotheses (H0/H1 at the system level for campaigns, at the strategy level for
  confirmations);
* metrics, estimators and their uncertainty quantification;
* decision thresholds and failure criteria;
* DGP families, sample sizes, replication counts and seeds;
* the analysis code commit.

Its SHA-256 goes in the ledger before execution. **A threshold changed after any outcome was
seen creates a new, explicitly exploratory experiment.** The original result stays in the
record.

## 6. Multiple testing and search accounting

* Every evaluated hypothesis, of whatever outcome, is appended to the search ledger with its
  expression, data partition and statistics (M5).
* The trial count and the correlation structure of trials used by any correction (Bonferroni,
  BH, Romano–Wolf, DSR, SPA) are derived **from the ledger**, never self-reported.
* Selection performed by a human (choosing which results to look at) counts as search.
  Ad-hoc notebook evaluations on development data must run through the ledgered runner.

## 7. Independent oracles

Critical computations get a second, independent implementation or a closed-form check:
* backtest accounting vs a deliberately naive reference loop (M3);
* bond analytics vs closed forms / published examples (M4);
* GARCH vs `arch` (M4);
* statistical tests vs `scipy`/`statsmodels` and synthetic size/power runs (M6).

## 8. Recording and retention

* Manifests are never edited or deleted. Corrections are new runs with a `supersedes` note
  (field to be added with manifest schema v2).
* Negative and null results are reported in dossiers and in PROGRESS.md.
* Every reported number must trace to a manifest `run_id`.

## 9. Reporting language

Allowed: "under DGP family D, the empirical type-I error was x (95% CI …)"; "conditionally
supported on V under assumptions A".
Forbidden: "the strategy works", "proven alpha", "will remain profitable", or "unknowable"
without naming the model class, the observations and the criterion.
