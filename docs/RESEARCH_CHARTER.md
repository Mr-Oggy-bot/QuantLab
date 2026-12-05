# Research Charter

## 1. Primary research question

> Can an automated quantitative research system discover investment hypotheses, attempt to
> falsify them, characterise their failure boundaries, and determine whether available market
> evidence is sufficient to support its conclusions?

The objective is **not** to maximise historical Sharpe ratios. The objective is to measure
whether apparent edges are robust, statistically defensible, economically interpretable and
identifiable. The test is whether the system's verdicts are correct on problems where the
truth is known.

## 2. Decomposition into answerable research questions

Each RQ is a claim about the **research system**, testable on synthetic ground truth. Each
maps to one flagship campaign (EXPERIMENTAL_CAMPAIGNS.md).

| RQ | Question | Campaign | Truth available? |
|---|---|---|---|
| RQ1 | Under a null market, at what rate does (a) naive best-of-search selection and (b) the falsification pipeline declare a strategy "supported"? Is (b)'s rate at or below its nominal level? | C1 | Yes (synthetic) |
| RQ2 | When a signal is valid only in some regimes, does the system recover the conditional validity and locate the transition boundary? | C2 | Yes |
| RQ3 | How large a *plausible* perturbation (cost, delay, dependence) is needed to invalidate a strategy? Does the breaker find it more efficiently than grid search? | C3 | Yes (when the boundary is analytic) |
| RQ4 | When two DGPs are observationally equivalent on the available sample yet imply different future returns, does the system abstain instead of choosing one? | C4 | Yes, by construction |
| RQ5 | For a fixed compute budget, does adaptive experiment selection reach correct conclusions faster than random, exhaustive or fixed-priority scheduling? | C5 | Yes |
| RQ6 | Applied to real public data, which conclusions survive, and with what *conditional* qualifications? | M10 | No: conditional conclusions only |

RQ6 is not a "discover alpha" goal. It applies a validated instrument (RQ1–RQ5) to real data,
and its outputs are conditional statements.

## 3. Engineering deliverables vs research claims

| Category | Examples | How it is "done" |
|---|---|---|
| **Engineering deliverable** | generators, manifests, DSL parser, backtest accounting, ledger | Specification + tests + reproducible execution |
| **Validated instrument** | a statistical test whose size and power were measured on synthetic DGPs | Calibration evidence on stated DGP classes, with limits |
| **Research claim (synthetic)** | "the pipeline's empirical FDR in C1 was X ± CI under DGP family D" | Pre-registered campaign, executed, manifest-backed, independently reproduced |
| **Research claim (empirical)** | "signal S is conditionally supported on dataset V under assumptions A" | Sealed-holdout evaluation, dossier, classification |
| **Not claimable** | "strategy S will remain profitable"; "phenomenon P is unknowable" without a specified model class | — |

At M0, **only engineering deliverables exist.** QuantLab has made no research claim yet.

## 4. Conclusion taxonomy (used by every dossier, M9+)

| Verdict | Operational meaning (draft; thresholds frozen in M6 before use) |
|---|---|
| **Conditionally supported** | Survives the pre-registered falsification battery on validation data and the single sealed-holdout evaluation, under the stated conditions (costs, regime, universe). |
| **Fragile** | The estimated edge exists, but a plausible perturbation within the pre-declared constraint set removes it. |
| **Inconclusive** | The evidence cannot reject the null or the alternative at the pre-registered power. |
| **Insufficiently identifiable** | Competing DGPs within the stated model class fit the observable data equally well (per the M8 criterion), yet imply materially different decisions. |
| **Rejected** | Fails a pre-registered falsification criterion. |

Failing to reject never means "true". "Insufficiently identifiable" always names the model
class, the observations and the identifiability criterion used.

## 5. Scope

In scope: equities/ETFs, commodity and FX proxies, Treasury yields, macro indicators, all
from free sources with verified licences. Synthetic markets. CPU-first local computing on a
16 GB laptop.

Out of scope: live trading, brokerage integration, paid data, external inference APIs,
intraday microstructure, any claim of future profitability.

## 6. Research novelty candidates (unverified: see LITERATURE_REVIEW_PLAN.md)

These are *candidate* contributions. Each must survive the literature comparison before it
is described as novel anywhere.

* **NC1 Pipeline-level false-discovery calibration.** Measure the FDR, size and power of the
  *entire* automated search → selection → falsification pipeline, including adaptive search,
  on null and planted markets. Most prior work calibrates individual tests.
* **NC2 Minimal-plausible-perturbation failure maps.** Adversarial-robustness framing of
  backtests, with constraint sets declared before search.
* **NC3 Calibrated abstention.** Verdicts of "insufficiently identifiable", with
  machine-checkable witnesses on synthetic observational-equivalence problems.
* **NC4 Ledger-derived trial accounting.** The immutable search ledger supplies the trial
  count and correlation structure for multiple-testing corrections, instead of a
  researcher's self-report.
* **NC5 Falsification-driven adaptive experiment scheduling**, compared against simple
  baselines under equal compute.

## 7. Integrity commitments

Hold-out data is sealed and evaluated once. Thresholds are pre-registered. Every hypothesis,
including failed ones, is ledgered. Negative results are never deleted. No data or result is
fabricated. Unexecuted tests are never reported as passing. See RESEARCH_PROTOCOL.md and
AGENTS.md.
