# AGENTS.md — Rules for coding agents working on QuantLab

This repository produces **research evidence**, not features. These rules bind every
automated agent (and every human). If a task asks you to break one, stop and ask the human
owner instead.

## 1. Never fabricate
* Never invent data, results, statistics, citations or test outcomes.
* **Never report a test as passing unless you ran it in this session and saw the output.**
  Quote the command and the result line. If you could not run it, say "NOT EXECUTED".
* Every number in a report or dossier must trace to a manifest `run_id` or a recorded
  command output.
* Literature references are unverified until checked against the primary source.

## 2. Protect the evidence
* Never delete, edit or overwrite anything in `experiments/*/manifest.json`,
  `experiments/ledger.jsonl`, or any future ledger or evidence store. Corrections are new
  runs.
* Never delete negative, null or failed results, including from docs or PROGRESS.md.
* Never change a generator's output for a given (config, seed) without bumping
  `GENERATOR_VERSION` and adding an ADR to `docs/DECISIONS.md`. The golden-hash test will
  catch you; do not "fix" it by pasting the new hash without that record.

## 3. Holdout and partition discipline
* Discovery and search code must never read the `sealed_final` partition. Do not add code
  paths, flags or "debug" switches that bypass the sealing mechanism.
* Do not look at sealed data "just to check". Each access is a recorded, one-shot event with
  a pre-registration.
* Inference code must never receive a generator's `ground_truth`. Only campaign scorers may.

## 4. Thresholds, tolerances and pre-registration
* Do not loosen a statistical tolerance, test threshold or decision criterion to make a test
  or result pass. If a tolerance is wrong, write the derivation in a code comment, add an
  ADR and get human review.
* Thresholds used for a campaign or confirmation are fixed in a pre-registration *before*
  the run. Changes afterwards create a new **exploratory** experiment; the original stands.
* Every evaluated hypothesis goes in the search ledger, failures included.

## 5. Time and leakage
* Use the timing convention in `docs/MATHEMATICAL_SPECIFICATION.md §1`: signals at `t`
  trade into `r_{t+1}`. Use `SyntheticMarket.predictive_pairs` or an equivalent
  availability-time join, never manual index arithmetic.
* Real data is joined on **availability time**, never observation time. Revised macro data is
  labelled as such.
* Do not claim point-in-time equity universes unless the data supports it.

## 6. Statistical honesty
* Do not add a statistical method for its name. Every procedure needs documented H0/H1,
  assumptions, test statistic, reference distribution and failure modes, plus size *and*
  power checks on synthetic DGPs.
* "Failed to reject" ≠ "true". "Unknowable" requires a named model class, the observations
  and an identifiability criterion.
* Never write that a strategy "works", "is proven" or "will remain profitable".

## 7. Engineering
* Environment: Python 3.12 venv at `C:\Users\wibblebonk\.venvs\quantlab` (outside OneDrive).
* Run before claiming completion: `python -m ruff check src tests`,
  `python -m ruff format --check src tests`, `python -m pytest`.
* Add dependencies only when a milestone needs them. Record each in `docs/DECISIONS.md`.
* Keep the platform runnable on 16 GB RAM. Respect the memory guard in `config.py`.
* Do not commit or push unless the human asks. Never commit data arrays, secrets or `sealed/`.
* New stochastic code requires determinism tests, calibration tests against an independent
  oracle, and evidence that the tests can fail (mutation or power check).

## 8. Milestones
* Do not start milestone N+1 until milestone N's gate in `docs/ACCEPTANCE_CRITERIA.md` is
  met with execution evidence recorded in `PROGRESS.md`.
* Update `PROGRESS.md`, `docs/KNOWN_LIMITATIONS.md` and `docs/DECISIONS.md` at the end of
  each work session.
