# M2 local performance report

Executed `timeout 1800s python scripts/m2_performance.py` at `72e98f9` in the
approved WSL2 Python 3.12 oracle environment with one BLAS thread. The benchmark
generated 10,000 deterministic macro rows, published and reloaded one local
dataset version, and verified 1,000 exact-reference lookups against fixture
values. Result `M2 PERFORMANCE LOOKUPS VERIFIED`.
[Full timing and integrity receipt](../results/codex_m2/20261205T205713Z/performance.txt).

| Measure | Observed |
|---|---:|
| Fixture construction | 0.753 s |
| Raw receipt and version publication | 1.611 s |
| Verified read and index construction | 1.633 s |
| Exact-reference lookups | 0.126 s |
| Peak Python-traced allocation | 85,842,209 bytes |
| Serialized dataset | 4,606,097 bytes |

The allocation is Python-traced memory, and the timings include tracing overhead.
This is one local synthetic run. The version is loaded into memory and individual
queries scan the relevant eligible series prefix. The filesystem supports
exclusive hard-link publication in the executed configuration. DuckDB and Parquet
were evaluated against the bounded workload and dependency requirements in D-048.
Comparative throughput for those storage engines is **NOT EXECUTED**.
