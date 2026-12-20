# Contributing to QuantLab

Start with the [quickstart](README.md#quickstart). A useful first contribution
is an independent replay of the planted and null examples on a clean machine.

## Report a reproduction problem

[Open an issue](https://github.com/Mr-Oggy-bot/QuantLab/issues/new) with
the commit (`git rev-parse HEAD`), OS, Python version, package versions,
configuration, exact commands, expected outcome and first failing check.
Include warnings even if verification succeeded. Redact personal paths,
credentials and private data. Keep raw arrays and sealed material local.

## Test a change

Use the activated Python 3.12 environment from the quickstart. For the
independent reference checks use a fresh Linux / WSL2 environment.

```sh
python -m pip install -r requirements-linux-oracle.txt
python -m pip install --no-deps -e .
python -m pytest -q -s tests/test_quickstart.py
python -m ruff check src tests
python -m ruff format --check src tests
python -m pytest
```

For just the quickstart test, `python -m pip install -e ".[dev]"` is sufficient
for the package and test runner. The full reference suite needs the oracle
dependencies above. Record unavailable checks as **NOT EXECUTED**.

## Submit a focused pull request

1. Read [AGENTS.md](AGENTS.md) and the [research protocol](docs/RESEARCH_PROTOCOL.md).
2. Branch from the current default branch. Include a regression test for a fix.
3. Preserve old manifests, ledgers, failed results and thresholds. Keep oracle
   truth out of inference and leave sealed partitions untouched.
4. Document any change to assumptions or reproducibility. Generator changes
   affecting output need a version bump and a decision record.
5. Update the progress, decisions and limitations logs. Include exact commands,
   observed results and limitations in the PR. Link the relevant issue.

A reproducible failure is a useful contribution. Please retain it even if
the proposed fix is still under discussion.
