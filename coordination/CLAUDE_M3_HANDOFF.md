# Claude M3 track → integration handoff

Branch `agents/claude-m3`, worktree `C:\Projects\QuantLab-Claude`, base `c158af4`.
Parallel track to Codex M2 (`agents/codex-m2`). Nothing on this branch is visible to
the M2 worktree until it is committed, and nothing has been merged or pushed.

## Status (living section — updated at each commit)

| Item | State |
|---|---|
| Baseline at c158af4 | Windows venv `1 failed, 199 passed` (arch oracle missing on Windows, known); Linux clean clone `200 passed in 24.04s` (results/m3/) |
| Execution timing spec | `docs/M3_EXECUTION_SPECIFICATION.md` (proposal) |
| Execution contract | `docs/contracts/EXECUTION_CONTRACT_V1.md` (proposal, aligned to M2 contract @ 72e98f9) |
| Implementation | in progress |
| Final M3 acceptance | **NOT CLAIMED** — requires verified M2 data integration |

## What M2 needs to read

1. `docs/contracts/EXECUTION_CONTRACT_V1.md` — the array panel the engine consumes,
   environment-side execution conditions, and the strategy view boundary.
2. Corporate actions: dividends are cash per pre-action share (holders at the previous
   close) and are applied before a same-day split. This follows the M2 contract text.
3. Prices must be raw (unadjusted). Adjusted prices plus dividends double count.
4. A bridge from M2 `PriceBar`/`TradingSession` records to `MarketPanel` is not
   written. It needs an agreed session → period map (open question in the contract).

## Files this track owns

`src/quantlab/backtest/**`, `src/quantlab/evaluation/accounting_oracle.py`,
`tests/backtest/**`, `scripts/m3_*.py`, `configs/m3_*.json`, `docs/M3_*.md`,
`docs/contracts/EXECUTION_CONTRACT_V1.md`, `docs/independent_review/M1_REVIEW.md`,
`coordination/CLAUDE_M3_HANDOFF.md`, `results/m3/**`, M3 experiment directories.

Shared files touched (expect merge attention): `PROGRESS.md`, `docs/DECISIONS.md`
(this track uses the collision-free ADR namespace `D-M3-01…`, because M2 already
uses D-047 onwards),
`docs/KNOWN_LIMITATIONS.md`, `experiments/ledger.jsonl` (append-only; both tracks
append, so merge by concatenation preserving each side's order).

## Environment notes

* Independent venvs: Windows `C:\Users\wibblebonk\.venvs\quantlab-claude-m3`, WSL
  `/home/wibblebonk/.venvs/quantlab-claude-m3`. The shared WSL oracle venv has an
  editable install pointing at the master worktree; using it from a worktree silently
  tests master code unless `PYTHONPATH` is overridden.
* **Hazard:** do not export `GIT_DIR`/`GIT_WORK_TREE` when running the test suite under
  WSL. Provenance tests `git init` temp repos and will re-initialise the shared repo.
  This happened once on 2026-12-06 (wrote `core.worktree=/mnt/...` into the shared
  `.git/config`, breaking the master checkout); repaired with owner authorisation.
  Use `scripts/m3_wsl_run.py`, which runs in a fresh clone of a commit.
