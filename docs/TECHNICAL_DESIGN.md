# Technical Design

## 1. Principles

* **Correctness before breadth.** A module exists only once it has code and tests. Empty
  scaffolding packages are not created (DECISIONS.md D-007).
* **Local and simple.** Python package, files on disk, DuckDB/Parquet when tabular data
  arrives (M2). No services, queues or clusters.
* **Evidence is immutable.** Generated arrays are read-only. Manifests are created with
  exclusive-create. Ledgers are append-only JSONL.
* **Separation of truth and inference.** Generators know the truth and record it. Inference
  code (M5+) never receives a `ground_truth` object; only campaign scorers do.

## 2. Current layout (M0, implemented)

```
pyproject.toml                    package metadata, pytest/ruff config
src/quantlab/
  __init__.py                     version
  __main__.py                     CLI: `python -m quantlab run|verify`
  reproducibility/
    config.py                     pydantic models (frozen, extra=forbid), TOML loader, canonical JSON + SHA-256
    manifest.py                   ExperimentManifest, environment + git capture, exclusive write, JSONL ledger
    runner.py                     run_experiment, describe_market (descriptive only), verify_run
  simulation/
    base.py                       RNG stream discipline, innovations, AR(1) signals, SyntheticMarket, content hashes
    null_market.py                null_market@0.1.0
    planted_signal.py             planted_signal@0.1.0
configs/                          TOML experiment configs (versioned)
experiments/                      <run_id>/manifest.json (versioned), <run_id>/data/*.npy (not versioned), ledger.jsonl
tests/{unit,integration,mathematical,property_based,leakage,statistical}/
docs/                             charter, specs, protocol, ADRs
.github/workflows/ci.yml          CI definition (not yet executed: no remote)
```

## 3. Planned layout (created when each milestone starts)

```
src/quantlab/
  data/              M2  sources, snapshots, vintages, availability, licence register, quality reports
  execution/         M3  timing, cost/slippage models, fills
  backtest/          M3  accounting engine + independent oracle implementation
  alpha/ volatility/ fixed_income/ portfolio/ regimes/      M4
  hypotheses/        M5  DSL types, operators, expression trees, search, ledger
  falsification/     M6  bootstrap, multiple testing, RC/SPA, DSR, PBO, DM, placebo
  adversarial/       M7  perturbation spaces, constrained search, boundary maps
  identifiability/   M8
  evidence/          M9  DuckDB schema, append-only evidence graph
  experiment_planning/ M9
  reporting/         M9–M11 dossiers
campaigns/           C1–C5 pre-registration files + runners
```

`mathematics/` from the original sketch is folded into the modules that use it, plus tests in
`tests/mathematical/`. A shared numerical-utilities module will be added only if
duplication appears.

## 4. Data model (M0)

`SyntheticMarket(generator, generator_version, seed, returns[T,N], signals[T,N,K], ground_truth)`

* Arrays are float64, C-contiguous and read-only.
* `predictive_pairs(k)` is the only sanctioned alignment of signals to future returns.
* Content hash = SHA-256(dtype string ‖ shape string ‖ raw bytes). It does not depend on the
  file format.

`ExperimentManifest` fields: `schema_version`, `run_id`, `created_utc`, `experiment_name`,
`description`, `data_partition`, `config`, `config_sha256`, `seed`, `generator`,
`generator_version`, `ground_truth`, `outputs{name: {content_sha256, shape, dtype, path}}`,
`summary_statistics` (marked `descriptive_only`), `environment` (Python, platform, package
versions), `git` (commit, dirty, note), `status`.

`run_id = <UTC timestamp with µs>_<name>_<config_sha256[:8]>`.

## 5. Versioning rules

* `GENERATOR_VERSION` is bumped whenever output for a fixed (config, seed) changes. The
  golden-hash test enforces this.
* Manifest `schema_version` is bumped on any field change. Old manifests stay readable.
* Stream-role indices in `simulation/base.py` are append-only.

## 6. Planned technology choices (deferred until needed)

| Need | Choice | Milestone | Reason |
|---|---|---|---|
| Tabular data | Polars or pandas + PyArrow/Parquet | M2 | Decide in M2 by benchmarking memory on the real dataset sizes |
| Query store / evidence graph | DuckDB | M2/M9 | Embedded, no server, SQL, Parquet-native |
| Econometrics | statsmodels, arch | M4 | Reference implementations (GARCH, HAR via OLS, HAC SEs) |
| Optimisation | CVXPY (+ default solvers) | M4 | Convex portfolio problems; solver choice recorded per run |
| Symbolic checks | SymPy | M5 | DSL simplification / equivalence of expressions |
| ML baselines | scikit-learn; PyTorch/XGBoost only with a research question | M4+ | Avoid GPU dependence by default |

## 7. Determinism hazards and controls

* **BLAS threading.** Matrix products can differ in the last bits with thread count. M0
  products (`z @ L.T`) gave identical hashes across the dev venv and a clean venv on the
  same machine. Cross-machine determinism is **not yet verified**. Mitigation, if needed:
  fixed thread counts (`OMP_NUM_THREADS=1`) recorded in the manifest.
* **NumPy stream changes** between versions: pinned by the golden hash. A failure requires a
  version bump plus an ADR.
* **GPU nondeterminism:** no GPU code exists. Any future GPU path must document its
  determinism settings.
* **OneDrive.** The repository sits in a OneDrive-synced folder, and sync conflicts could
  corrupt append-only files. The venv is kept outside OneDrive. Moving the repository out is
  recommended (DECISIONS.md D-003).
