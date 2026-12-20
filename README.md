# QuantLab

Can a search procedure distinguish a planted signal from a lucky result?
QuantLab lets you run that experiment on synthetic markets where the answer
is known. It records the data available at each decision, the hypotheses a
search tried and the inputs needed to replay a run.

[Quickstart](#quickstart) · [Contribute](CONTRIBUTING.md) · [Evidence](PROGRESS.md) · [Limitations](docs/KNOWN_LIMITATIONS.md) · [MIT](LICENSE)

## Research status

The repository includes the M2–M5 integration and an **M6 candidate** for
testing families of hypotheses. Formal M6 acceptance is pending. Production
size and power calibration and confirmatory trials remain open. See the
[calibration handoff](coordination/CODEX_M6_CALIBRATION_READY.md) and
[recorded checks, including failures](PROGRESS.md#clean-checkpoint-verification).

| Question | Where to start |
|---|---|
| Can a run be reproduced from its manifest? | Run the quickstart below. |
| What could the model have known at trade time? | [Integration audit](docs/INTEGRATION_AUDIT_REMEDIATION.md) |
| Was the planted predictor supplied to the search? | [Discovery challenge](docs/M5_DISCOVERY_CHALLENGE_SPECIFICATION.md) |
| Which conclusions does the evidence support? | [Scope of scientific claims](docs/UPDATED_SCIENTIFIC_CLAIMS.md) |

Synthetic experiments establish no real-market profitability or novelty.

## Quickstart

Use Git and **Python 3.12** on Windows or Linux / WSL2. A CPU is sufficient.
Run these commands from a terminal. Keep the checkout outside synced folders.

```sh
git clone https://github.com/Mr-Oggy-bot/QuantLab.git
cd QuantLab
```

**Windows PowerShell**

```powershell
py -3.12 -m venv "$HOME\.venvs\quantlab"
& "$HOME\.venvs\quantlab\Scripts\Activate.ps1"
```

**Linux / WSL2**

```sh
python3.12 -m venv ~/.venvs/quantlab
source ~/.venvs/quantlab/bin/activate
```

**Both platforms** — install the package and run the synthetic example.

```sh
python -m pip install -e .
python -m quantlab run configs/m0_planted_signal_smoke.toml --no-data
```

The configuration plants a weak signal at index 0 among 49 decoys. The
[configuration](configs/m0_planted_signal_smoke.toml) specifies a population
correlation of 0.03. Sample correlations will vary across seeds.

Copy the path printed after `manifest:` into the next command, replacing
the entire quoted example path.

```sh
python -m quantlab verify "experiments/RUN_ID/manifest.json"
```

Look for `VERIFIED` and inspect any warnings. Verification regenerates the
market and compares recorded hashes. It says nothing about whether the
search found the signal. For a control, repeat with
[`configs/m0_null_market_smoke.toml`](configs/m0_null_market_smoke.toml),
where no signal has predictive power.

The demo skips array storage. Each run still adds a manifest and a ledger
entry under `experiments/`. Keep both intact. Runs are exploratory by default.
Official runs require a clean committed checkout and additional provenance checks.

For a single-command demo in an isolated test directory, install the
[development dependencies](CONTRIBUTING.md) and run
`python -m pytest -q -s tests/test_quickstart.py`.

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

## Historical validation

The [M1 audit](docs/M1_FINAL_AUDIT.md) records the original generator
checks, failed calibrations and remaining limitations. Independent human
review and remote CI were outstanding at that checkpoint. Windows
Application Control blocked native pandas imports in the original environment.
Use the documented Linux oracle environment for those checks. Keep security
policy intact. The historical `requirements-lock.txt` records installed
versions and may be platform-specific.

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

Historical M1 suite recorded in the audit: 200 passed in 80.77s. Full campaign commands, environment,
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
