# M0 remediation report ? 2026-12-05

M0 remediation gate met locally. M1 has not begun at this gate.
Baseline commit: 9952baa93189026833c3ce5945c1b551164fc112.
Active location: C:/Projects/QuantLab. Original retained unchanged after baseline.
Relocation: `RELOCATION VERIFIED: 229 files; original retained`; inventory in
results/m0_remediation/relocation_integrity.json includes every copied file.
Historical manifests remain byte-identical and historical ledger bytes remain
an exact prefix. No generator output or GENERATOR_VERSION changed.

Commands below used the prescribed venv python.exe unless stated otherwise:

| Command | Observed result | Record |
|---|---|---|
| python -m ruff check src tests | All checks passed! | results/m0_remediation/checks.json |
| python -m ruff format --check src tests | 27 files already formatted | same |
| python -m pytest -q -p no:cacheprovider | 87 passed in 99.39s (0:01:39) | same; summary transcribed from live session |
| python scripts/mutation_check.py | ALL MUTANTS DETECTED | results/m0_remediation/mutations.txt |
| python -m pip check | No broken requirements found. | recorded terminal output |
| clean venv + pip install project + python -I verification | CLEAN INSTALL VERIFIED; HISTORICAL RETURNS HASH MATCH | results/m0_remediation/clean_install.json |
| run_from_file and verify_run for each historical config | ALL HISTORICAL OUTPUT HASHES MATCH | results/m0_remediation/smoke_comparison.json |

New smoke run identities and old/new comparisons are in smoke_comparison.json;
new immutable manifests contain configuration, identity, seed, git hash and dirty
state, per-file source digests, full distribution versions, Python/OS/architecture,
RNG implementation, dataset/configuration digests and wall/CPU durations.
These runs are exploratory, as the remediation source was uncommitted at execution;
this report's commit retains that source. Official execution rejects dirty Git.
No prior manifest was amended to improve its provenance retrospectively.

MIT adopted for original code. Third-party metadata is recorded separately and
not treated as verified terms. Yahoo/yfinance excluded. VS Code local settings
select the prescribed venv. Statistical, incremental, gross and net economic edge
are separately defined in D-017; pilot/final budget limits recorded there.

Failures and limits: initial venv launch failed (missing base CPython); restored
signed official Python 3.12.10, installer exit 0. First editable install without
build isolation failed (setuptools absent); declared isolated build succeeded.
Initial lint found import/line formatting issues; formatter corrected them before
checks above. Package build emits a licence-table deprecation warning; build
succeeded. No tolerance changed. Historical survived-null-mutant finding remains
in PROGRESS.md. CI, cross-machine reproducibility and human independent review:
NOT EXECUTED. Peak memory for this M0 rerun was not measured; wall suite time is
recorded above. No statistical campaign or real-market economic claim is made.
