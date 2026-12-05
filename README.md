# QuantLab — Adversarial Quantitative Research Laboratory

A local research platform for discovering investment hypotheses and then trying to falsify
them, measuring their failure boundaries, and deciding whether the evidence can support a
conclusion at all.

**Current milestone: M0.** Contents: deterministic synthetic null and planted-signal markets
with exact ground truth, plus a reproducible config/manifest/verify system. **No research
claims have been made.** See `docs/RESEARCH_CHARTER.md` and `PROGRESS.md`.

## Supported platforms

* Primary: Windows 11, Python 3.12 (tested: 3.12.10).
* Secondary: Linux / WSL2. CI is defined but **not yet executed**.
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
