# M2 acceptance audit

**The local implementation and synthetic checks are complete. The M2 milestone
gate remains open.** The branch starts from `c158af4`. The implementation is in
`c913064`, the preregistered pilot and validation tools are in `72e98f9`, and
`ae100c0` refuses gapped or truncated ALFRED-format fixture histories.

| Acceptance criterion | Status and evidence |
|---|---|
| Source terms verified for acquisition and use | The [source register](LICENSING.md) records primary terms and scope. Live acquisition **NOT EXECUTED**. |
| Raw snapshots hashed and reproducible | The [campaign manifest](../experiments/codex_m2/20261205T205712505913Z_m2_alignment_v1/manifest.json) pins raw and transformed fixture receipts. Integration tests exercise deterministic ordering, concurrent publication, duplicate writes, missing policy and hash mismatch. |
| Availability timestamps on data fields | [Temporal specification](M2_TEMPORAL_SPECIFICATION.md) and immutable record clocks cover the implemented contracts. Derived feature values carry verified dependency receipts. |
| Demonstrate actual ALFRED series vintages | **NOT EXECUTED.** The fixture demonstrates vintage handling and cutoff behavior. The reviewed FRED API terms restrict the persistent storage used by the Observatory. A permitted acquisition path is required. [FRED Services terms](https://fred.stlouisfed.org/legal/terms/) |
| Detect availability shifted forward by one period | `publication_advanced_one_period` made the targeted test fail. [Mutation output](../results/codex_m2/20261205T205931Z/mutations.txt). |
| Data-quality and missingness reports | Dataset manifests include missing values, configurable interval irregularities and bounds, and macro unit changes. The fixture integration test exercises missingness and explicit rejection. |
| Human-approved, committed real-return partitions | **Open.** [Proposed boundaries](M2_PARTITION_PROPOSAL.md) remain pending approval and a frozen source scope. Real-return inspection and actual sealed access **NOT EXECUTED**. The confirmation receipt tests used dummy bytes. |
| M3 integration review | **NOT EXECUTED.** [Market data contract v1](contracts/MARKET_DATA_CONTRACT_V1.md) and [integration handoff](../coordination/CODEX_M2_HANDOFF.md) are proposed. |

## Executed checks

Final code checks ran in a native Linux checkout of `ae100c0` with approved WSL2
Python 3.12 and one BLAS thread. Complete command outputs are retained in
[the final validation directory](../results/codex_m2/20261205T205931Z).

| Command | Observed result |
|---|---|
| `python -m ruff check src tests` | `All checks passed!` |
| `python -m ruff format --check src tests` | `72 files already formatted` |
| `python -m pytest` | `218 passed in 25.24s` |
| `timeout 1800s python scripts/m2_mutations.py` | `M2 MUTANTS DETECTED: 11/11` |
| `git diff --exit-code c158af4 HEAD -- experiments results` | Exit `0` at the final code commit before adding M2 evidence |
| `python -m pip install --disable-pip-version-check --index-url https://pypi.org/simple --timeout 10 --retries 0 <isolated-checkout>` | `Successfully built quantlab` and the package installed into the fresh environment |
| `python -I -c 'import quantlab.data.features, quantlab.data.providers, quantlab.data.storage; print("M2 installed imports verified")'` | `M2 installed imports verified` |
| `python -m pip check` | `No broken requirements found.` |

The Windows linked-worktree pointer initially produced `1 failed, 199 passed in
43.56s` from `python -m pytest` under WSL. The same baseline commit in a native
Linux checkout returned `200 passed in 22.52s`. The Windows venv itself reported
a missing base Python executable. The first package wheel check, `python -m pip
wheel --no-deps --no-build-isolation --wheel-dir <wheel-dir> .`, exited `2` because
that oracle venv lacked `setuptools`. The clean build and install above used
pip's normal build isolation in a disposable environment.
[Retained first build failure](../results/codex_m2/20261205T205713Z/build.txt).

The [point-in-time pilot report](M2_POINT_IN_TIME_VALIDATION.md) describes the
controlled ranking reversal, exact null calibration and extreme-alternative
power. The [performance report](M2_PERFORMANCE_REPORT.md) records a bounded local
synthetic storage run. The mutation inventory covers eleven specific defects.
Source completeness, timestamp truth and wider leakage threats remain open.
External audit, remote CI and real-market validation are **NOT EXECUTED**.
