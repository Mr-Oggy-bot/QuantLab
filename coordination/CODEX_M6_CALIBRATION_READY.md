# QuantLab M6 calibration handoff

The original production candidate is `2db14394016367fbb529188a8b1205baaa4b77cc`.
Use `ffeeae8403f1b52ec781c3558501ca663ecaf5cc` for the production engine and
public API in independent calibration. The independent reference and exploratory report are at
`edd3681` on `agents/claude-m6-calibration`. The blocker remediation adds a
versioned public API, label lineage and portable runtime provenance. Formal
M6 acceptance remains withheld.

## Integrate the production engine

Import the API from `quantlab.falsification.calibration`. The adapter can
construct a `CalibrationFamily` from an independent, already frozen family or
use `CalibrationFamily.from_frozen` with production selection metadata. Bind
the regular assessment grid and paired, already oriented differences to that
family's identity. Family columns must preserve frozen order. Keep the
simulation truth with the scorer. Use `assess_family` for the production
expression and label path, which checks discovery, validation and assessment
lineage and generates its own resampling indices.

```python
import numpy as np
from quantlab.falsification.calibration import (
    Adjustment, BootstrapPlan, CalibrationCandidate, CalibrationFamily,
    Dependence, EvaluationObservations, Resampling, TestPlan, evaluate_calibration,
)

family = CalibrationFamily(
    (CalibrationCandidate("signal-a", 1),),
    "engineering-grid", "zero paired difference", "mean paired difference",
)
origins = tuple(range(24))
values = np.sin(np.arange(24) / 2)[:, None]
evaluation = EvaluationObservations(family.identity, origins, values)
plan = TestPlan(
    Adjustment.ROMANO_WOLF, Dependence.STATIONARY_WEAK, 0.05,
    "engineering fixture; fixed selection", family.estimand,
    bootstrap=BootstrapPlan(Resampling.STATIONARY, 19, 79, 5, 2),
)
result = evaluate_calibration(family, evaluation, plan, seed_roots=(18,))
```

For an identical-draw comparison supply the laboratory's `(B, n)` joint
integer `indices` and `retain_bootstrap=True`. Pass the index design's method
and length in `BootstrapPlan`. The moving-block centring rule is specific to
the noncircular production plan. The numerical test reports the supplied
index digest and source, raw statistics, standard errors, p-values and
family decisions. `.reject_at_alpha` is a calibration threshold outcome.
It returns `None` for untested candidates. A production numerical failure
abstains for all frozen members. Retain abstentions in the simulation results.
The simultaneous lower bound is `None` if the requested alpha falls below
the finite-draw resolution. Score-level callers own the source and chronology
of externally prepared differences.

The independent arithmetic comparison uses Claude's existing oracle on fixed
matrices. It compares per-draw HAC using the oracle's independently evaluated
standard errors. It also compares the separately named per-draw iid diagnostic.
The reference lab's shared empirical bootstrap SE is a different configuration
from the production Bartlett HAC denominator and the fixed-observed HAC
diagnostic. Use separate exploratory arms and receipts for these choices.
[Public API contract](CODEX_M6_STATISTICAL_CONTRACT.md#public-calibration-api-v1)
[Studentisation analysis](../docs/M6_STATISTICAL_SPECIFICATION.md#studentisation-investigation)

## Prerequisites and independent acceptance

PRQ-01 now checks assessment labels against source lineage and against a
predictor-independent fingerprint on unplanned ordinal views. Chronological
views may carry a declared pre-assessment feature context. The context cannot
contribute prediction origins or label endpoints to the assessment cohort.
Calibration designs must still account for dependence transmitted through
historical features. Use lineage-backed inputs when available. Identical
numeric labels can make legacy unanchored ordinal paths indistinguishable.

Registered provenance distinguishes verified interpreter infrastructure,
project inputs and installed distribution files. It records approved startup
hooks and rejects untracked project and external executable files. Registered
execution requires an approved interpreter and tracked inputs. Use the
manifest-bearing registered smoke in the verification directory to confirm
the environment before a future campaign. [Clean WSL2 verification](../results/m6/blocker_clean_recheck/)
[Clean Windows smoke](../results/m6/blocker_windows_final/)

The unchanged `72db8ac` audit records `12 failed, 122 passed, 13 xfailed`
against the new input contract. The failures comprise obsolete observations of
the RA-01 and RA-03 defects, strict XPASS for their corrected behavior, and
M5-05 fixtures that pass one undivided view into both phases. Running the
original M5-05 assertions with typed partition fixtures returned `9 passed,
28 deselected, 1 xfailed`. The expected failure is the old claim that a reversed
assessment keeps a high discovery objective. The `edd3681` prerequisite suite
run with `--runxfail` passed every test. [Original audit output](../results/m6/blocker_clean_recheck/claude_original.txt)
[M5-05 fixture adapter results](../results/m6/blocker_clean_recheck/claude_m5_direction_full.txt)

Independent empirical size, strong control under mixed nulls, and power for
the actual production estimator remain open. Confirmatory settings remain
proposed. The exploratory lab outcomes and the seven historical Linux
replay mismatches remain in the evidence record.
