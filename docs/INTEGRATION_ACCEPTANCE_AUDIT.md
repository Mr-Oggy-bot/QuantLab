# M2–M5 integration acceptance audit

This document records the original bridge preflight. The later authorized
checkpoint and clean-clone evidence are recorded in the
[independent audit remediation](INTEGRATION_AUDIT_REMEDIATION.md).

## Gate status

| Classification | Disposition |
|---|---|
| Implemented | M2 temporal panel, typed M3 orders, M4 model and portfolio adapter, M5 fixed-cohort discovery, deterministic campaign and verification runners. |
| Locally verified | Two-parent source merge, approved WSL2 baseline, bridge regression, independent arch/statsmodels reference checks, historic M3 primary recomputation and package build and installation. |
| Provisionally integrated | Synthetic source integration under the scope in the unified contract. The preregistered end-to-end campaign remains a separate completion gate. |
| Formally accepted | Formal M2–M5 acceptance remains open. |
| Blocked | The integrated campaign, its replay and a clean-clone run of the complete bridge are **NOT EXECUTED**. Automatic approval review rejected the local preregistration commit under AGENTS.md. Real-market acceptance also needs source approval and approved partitions. |

## Source, provenance and verification

The preliminary clean clone at `013b0e7` reported `355 passed in 30.82s` for
`python -m pytest`. The sources used by the synthetic bridge were then tested as
an overlay in a disposable native Linux clone. The overlay run is working-tree
verification. The clean-clone baseline applies to the source merge.
[Source merge baseline](../results/integration/m2_m5/baseline/),
[First working-tree run and package logs](../results/integration/m2_m5/working_tree/),
[Working-tree recheck](../results/integration/m2_m5/working_tree_recheck/)

| Command | Recorded output |
|---|---|
| `python -m ruff check src tests` | `All checks passed!` |
| `python -m ruff format --check src tests` | `113 files already formatted` |
| `python -m pytest` | `367 passed in 29.30s`; process wall time `30.24s`, peak RSS `285296 KiB` |
| `python -m pytest -q tests/test_garch_market.py tests/test_m4_arch.py tests/backtest/test_metrics.py::test_newey_west_matches_statsmodels` | `17 passed in 3.79s` |
| `python scripts/m3_verify_phantom_alpha.py experiments/20261205T213529655911Z_m3_phantom_alpha_pilot_v2 configs/m3_phantom_alpha_v2.json` | All recorded primary decision lines agreed; `max \|mean diff\| vs manifest 0.0` |
| `python -m pip wheel --no-deps --wheel-dir <scratch> .` | `Successfully built quantlab` |
| Fresh venv `pip install <wheel>` | `Successfully installed ... quantlab-0.0.1 ...` |
| Fresh venv `python -I -c '<import both bridge modules>'` | `Integrated wheel imports verified` |
| Fresh venv `python -m pip check` | `No broken requirements found.` |

The evidence preflight compared historical manifest and result blobs against
the original Git checkpoints. The active root ledger keeps its original
SHA-256, and the archived M3 ledger preserves its full byte string and all
eight additional rows. The [checkpoint command output](../results/integration/m2_m5/checkpoints.txt)
records exact references, digests, manifests, and M5 trial file checks. The
historical M3 campaign recomputation read the existing backtest records without
creating new observations. The campaign is still limited by its registered
single synthetic configuration. [M3 run](../experiments/20261205T213529655911Z_m3_phantom_alpha_pilot_v2/manifest.json)

`python scripts/m2_m5_evidence.py --historical` reported `HISTORICAL EVIDENCE
CHECKED: 402 exact blobs, 3 matching M1 replays, 7 differing, 192 M5 chains` and
exited `1` for the regenerated hashes. The same seven runs differ when replayed
in approved WSL2 directly from `c158af4`. Archive integrity is verified, while
bitwise cross-environment replay of those seven receipts remains open.
[Replay output](../results/integration/m2_m5/working_tree_recheck/history.txt),
[Original checkpoint comparison](../results/integration/m2_m5/working_tree_recheck/historical_baseline.txt)

## Mutation evidence

| Command | Recorded result |
|---|---|
| `python scripts/mutation_check.py` | `ALL MUTANTS DETECTED` (38 detected rows) |
| `python scripts/m2_mutations.py` | `M2 MUTANTS DETECTED: 11/11` |
| `python scripts/m3_mutation_check.py` | `ALL MUTANTS DETECTED` (12 detected rows) |
| `python scripts/m4_mutations.py` | `M4 MUTANTS DETECTED: 11/11` |
| `python scripts/m5_mutations.py` | `M5 MUTANTS DETECTED: 12/12` |
| `python scripts/m2_m5_mutations.py` | `INTEGRATION MUTANTS DETECTED: 12/12`; `17.19s` wall time |

The first M5 mutation invocation halted at a renamed edit site. The original
mutation site was restored and the unchanged suite reran. The first integration
mutation invocation reported `11/12`; the test checked the delayed purchase but
missed the subsequent unintended sale. The strengthened test checks both the
fill and the later position. The same mutation then failed that test.
[First-run logs](../results/integration/m2_m5/working_tree/),
[M5 rerun](../results/integration/m2_m5/working_tree_recheck/mutations_m5.txt),
[Integration rerun and expected failures](../results/integration/m2_m5/working_tree_recheck/mutations_integration.txt)

## M3 failure-mode review

The IDs come from the [independent integration review](independent_review/M2_M3_M4_M5_INTEGRATION_REVIEW.md#b-failure-modes-not-covered-by-the-12-m3-mutants-candidate-new-mutantstests).

| ID | Disposition |
|---|---|
| F1 | Integrated check combines a pending buy, a split and the cash constraint. |
| F2 | Integrated check verifies no duplicate order when the target is already covered by pending quantities. |
| F3 | Integrated check verifies a buy is refused when tradability is false on the fill day. The fixed-roster temporal adapter does not model halt feeds. |
| F4 | Integrated check verifies the beyond-horizon order and its disposition are retained. |
| F5 | Integrated check verifies a fee exceeding available cash does not create a purchase. Existing M3 hand check covers a sale whose fee exceeds cash. |
| F6 | Nonzero cash accrual and financing are outside the supported contract. |
| F7 | Terminal delisting valuation and surviving-universe reconstruction are unsupported. |
| F8 | Existing lot/participation check covers a coarse fixture. Adjacent binary64 values at exact lot boundaries remain uncovered. |
| F9 | Integrated cases verify short-path return reconstruction. A long-horizon cumulative price-index error bound remains uncovered. |
| F10 | Integrated checks exercise overlapping delayed decisions, requested zero exposure, explicit liquidation and cancellation. A single fixed schedule cannot put two distinct decision batches at the same fill event. |
| F11 | Split and dividend reconciliation is covered on active sessions. Dividend credit on a halted session remains uncovered. |
| F12 | Current metric APIs require an annualization argument. No dedicated omission mutant in the integrated suite. |
| F13 | Existing Sortino hand example verifies the downside denominator. No additional mutant. |
| F14 | Existing Newey–West calculation has an independent double-sum check plus the statsmodels reference. No new bandwidth mutant. |
| F15 | Existing purging and embargo property checks remain active. No additional embargo mutant. |
| F16 | The typed strategy view carries a frozen period and instrument tuple and omits portfolio state. The legacy view retains its original contract. |
| F17 | The integrated permutation case is registered. Legacy Phantom Alpha variant-order independence remains uncovered. |
| F18 | Source inventory excludes experiment writers' outputs by design. Historical evidence is checked separately using frozen checkpoint blobs and ledgers. |

See the [blocker register](INTEGRATION_BLOCKER_REGISTER.md) for formal prerequisites
and [known limitations](KNOWN_LIMITATIONS.md) for preserved negative results.
