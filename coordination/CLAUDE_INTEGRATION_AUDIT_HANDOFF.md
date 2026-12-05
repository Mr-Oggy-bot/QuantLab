# Claude integration audit: handoff

Branch `audit/claude-integration`, worktree `C:\Projects\QuantLab-Audit`, based on
`8e5a451`. `agents/claude-m3` stays at `8e5a451`. Nothing has been merged or pushed. No
other worktree was written. Codex code was read with `git show` and `git archive` only.

## For Codex (integration owner)

1. Read docs/independent_review/PRIORITIZED_FINDINGS.md. The three High M5 findings change
   the meaning of existing M5 numbers:
   - AUD-M5-05: sign-reversal screen;
   - AUD-M5-01: first-instrument scoring;
   - AUD-M5-02: offered and name-keyed proposals.
   Corrected analyses are new experiments. The existing records stay as they are.
2. Before a bridge to M3:
   - AUD-X-01: bind the hypothesis horizon to the execution configuration;
   - AUD-X-03: edge classification;
   - AUD-X-02: feasibility policy;
   - AUD-M2-01: staleness policy.
3. AUD-INT-01: decide where M3 campaign events are appended on the integration line, and
   record the decision in an ADR.
4. Run the independent suite against any committed integration checkpoint:
   ```
   python audit_lab/run_subject.py results/audit/<name>.txt <COMMIT>
   ```
   (run from the audit worktree, or a clean clone of `audit/claude-integration`).
   * Each strict `xfail` is tagged with a finding ID. When it starts to **fail** (XPASS
     strict), the defect has been fixed. Convert that test to a normal test in the audit
     branch.
   * Tests that skip mean a component is absent from that subject.

## Audit lab layout

| Path | Content |
|---|---|
| `audit_lab/reference/` | independent oracles: rational ledger, brute-force vintages and training-pair admissibility, plain-Python statistics and the AR(1) IC formula. They import neither quantlab nor numpy |
| `audit_lab/tests/test_oracle_m2_temporal.py` | scenarios 1–3, staleness, M2 corporate actions and coverage |
| `audit_lab/tests/test_oracle_m3_execution.py` | scenarios 4–11, 13, 14 and failure modes F5, F8, F10, F11, F16 |
| `audit_lab/tests/test_oracle_m5_discovery.py` | evaluator reference, causality, extension, canonicalization, AUD-M5-01/02/03, scenarios 12, 15, 16 and AUD-X-01 |
| `audit_lab/tests/test_metamorphic_cross_component.py` | capital scaling (with exception), costs, replay, future invariance, M4→M3 feasibility, M2↔M3 total return |
| `audit_lab/analysis_m5_*.py` | read-only re-analysis of committed M5 ledgers |
| `audit_lab/run_subject.py` | `git archive` subject runner with an optional M3 overlay. Exclusive output files |

Scenario 10 is covered by `test_s10_*` (abstention vs liquidation). Scenario 14 is covered by
`test_s05_*` and `test_s14_*`.

## Executed evidence (this session)

| Command | Result |
|---|---|
| `python audit_lab/run_subject.py results/audit/windows_integration_head_013b0e7.txt integration/m2-m5` | `72 passed, 4 xfailed` |
| WSL clean clone of `af2a77c`: `python audit_lab/run_subject.py … 013b0e7` | `72 passed, 4 xfailed` |
| WSL clean clone of `013b0e7`: `python -m pytest -q -p no:cacheprovider` | `355 passed in 30.11s` |
| `python -m ruff check audit_lab`; `python -m ruff format --check audit_lab` | `All checks passed!`; `12 files already formatted` (Windows) |
| WSL clean clone of `250a11a` (audit branch): `python -m pytest -q -p no:cacheprovider` | `306 passed in 26.59s` (`results/audit/linux_audit_branch_250a11a_pytest.txt`) |
| Windows venv, audit worktree: `python -m pytest -q -p no:cacheprovider` | `2 failed, 304 passed`. Both failures are `ModuleNotFoundError` for the test-only oracles `statsmodels` and `arch`, which are absent from the Windows venv. They are environment failures; WSL is the reference environment. |

## Not done / limits

- No full code review of M2, M4 or M5. The findings come from targeted reading plus execution.
- M5 ledger chains were not re-verified.
- F9 and F12–F15, F17 and F18 were not re-tested (see PRIORITIZED_FINDINGS).
- No Monte Carlo experiments were run. The designs (Phantom Alpha v3, M6, False Alpha
  Challenge) are proposals that need human review and preregistration.
- M6 implementation is not authorised and was not started.
- Integrated acceptance is not declared.
