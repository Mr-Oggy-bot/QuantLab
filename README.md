# QuantLab — Adversarial Quantitative Research Laboratory

A local research platform for discovering investment hypotheses and then trying to falsify
them, measuring their failure boundaries, and deciding whether the evidence can support a
conclusion at all.

**Current milestone: M1 completed locally.** M0 remediation and all eight generator
subgates have evidence, with versioned truth contracts and observable/oracle separation.
See [final audit](docs/M1_FINAL_AUDIT.md) for checks, commits, failed calibrations and
remaining limitations. M2 is not started. No real-market profitability or novelty
claim has been made. Independent human review and remote CI remain unexecuted.

## Supported platforms

* Primary: Windows 11, Python 3.12 (tested: 3.12.10).
* Linux / WSL2: independently executed statistical validation; remote CI is defined but **not yet executed**.
* CPU only. 16 GB RAM is sufficient (configs above ~2 GB of signal data are refused).

## Setup

```powershell
py -3.12 -m venv C:\Users\<you>\.venvs\quantlab        # keep venvs out of OneDrive
C:\Users\<you>\.venvs\quantlab\Scripts\python.exe -m pip install -e ".[dev]"
```

Runtime dependencies: `numpy>=2.0`, `scipy>=1.13`, `pydantic>=2.7`.
Dev: `pytest`, `hypothesis`, `ruff`. Exact versions tested are in `PROGRESS.md`.

## Use

```powershell
python -m pytest                                   # full suite (~2-3 min)
python -m quantlab run configs/m0_planted_signal_smoke.toml
python -m quantlab verify experiments/<run_id>/manifest.json
```

`run` writes `experiments/<run_id>/manifest.json` (never overwritten) and appends to
`experiments/ledger.jsonl`. `verify` regenerates the run from the manifest alone and checks
every content hash.

## Documents

| File | Purpose |
|---|---|
| `AGENTS.md` | Binding research-integrity rules for coding agents |
| `PROGRESS.md` | Milestone status and execution evidence |
| `docs/RESEARCH_CHARTER.md` | Research questions, claim taxonomy, novelty candidates |
| `docs/MATHEMATICAL_SPECIFICATION.md` | DGPs, null hypothesis, derivations, open questions |
| `docs/RESEARCH_PROTOCOL.md` | Partitions, sealing, pre-registration, leakage rules |
| `docs/EXPERIMENTAL_CAMPAIGNS.md` | Designs of campaigns C1–C5 |
| `docs/ACCEPTANCE_CRITERIA.md` | Milestone gates |
| `docs/PRD.md`, `docs/TECHNICAL_DESIGN.md` | Requirements and architecture |
| `docs/THREAT_MODEL.md`, `docs/KNOWN_LIMITATIONS.md` | What can go wrong / what is not yet handled |
| `docs/LITERATURE_REVIEW_PLAN.md` | Prior-art plan (references unverified) |
| `docs/DECISIONS.md` | Architecture decision log |


## Authorized remediation

Active repository: `C:/Projects/QuantLab`; original OneDrive snapshot retained.
Use `C:/Users/wibblebonk/.venvs/quantlab/Scripts/python.exe` (the ignored local
VS Code setting selects it). Original code is MIT; see LICENSE and docs/LICENSING.md.
`quantlab run CONFIG --official` requires committed, clean Git; normal runs are
labelled exploratory with source hashes. Do not edit old manifests or ledgers.
`requirements-lock.txt` records installed versions, not a portable binary lock.


## M1 statistical validation

Pinned Linux oracle environment: Python 3.12, requirements-linux-oracle.txt, then
python -m pip install --no-deps -e . .
Windows pandas native imports remain blocked
by Application Control; the authorized existing WSL2 environment runs arch.
Do not change security policy to run the oracle. In that isolated Linux environment:

```sh
python -m ruff check src tests
python -m ruff format --check src tests
python -m pytest -q -p no:cacheprovider
python scripts/m1_2_arch_pilot.py
```

Actual final suite: 200 passed in 80.77s. Full campaign commands, environment,
run IDs and limitations are in docs/M1_FINAL_AUDIT.md and the per-generator
acceptance reports; CI lists independent Linux campaign steps. Rerunning a
campaign creates new evidence, never overwrites prior runs. Generator registry
is src/quantlab/simulation/__init__.py; truth query API is evaluation/hypotheses.py.

## Integrated synthetic research

The M2–M5 integration binds feature and label availability to the execution
calendar. The approved WSL2 environment supports the independent reference
suite and clean-clone research. The original M5 recovery pilot ranked an
offered predictor. A separate challenge compares unoffered mechanisms against
a terminal baseline with frozen direction and independent assessment paths.
See [verified claims and limits](docs/UPDATED_SCIENTIFIC_CLAIMS.md),
[reproduction](docs/M5_DISCOVERY_CHALLENGE_SPECIFICATION.md), and
[the independent audit remediation](docs/INTEGRATION_AUDIT_REMEDIATION.md).
