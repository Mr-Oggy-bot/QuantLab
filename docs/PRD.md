# Product Requirements (research platform)

The "product" is a research instrument. Its users are the principal researcher, independent
reviewers who reproduce results, and coding agents bound by AGENTS.md.

## 1. Goals

1. Produce **trustworthy, reproducible research evidence** about automated hypothesis
   discovery and falsification (RESEARCH_CHARTER.md §2).
2. Make invalid research hard to do by accident: look-ahead, holdout peeking, silent
   threshold changes and lost negative results.
3. Run comfortably on one laptop (16 GB RAM, 10C/16T CPU, optional RTX 4060).

## 2. Non-goals

Live or paper trading. Brokerage APIs. Paid data. Distributed infrastructure. Dashboards
ahead of correctness. Maximising backtested performance.

## 3. Functional requirements by subsystem (milestone in brackets)

| ID | Subsystem | Requirement |
|---|---|---|
| FR-SIM | D. Market world generator [M0, M1] | Registry of DGPs. Each has explicit ground truth, documented limitations and validation tests (distribution, dependence, clustering, transitions, tails). M0: null and planted-signal markets. |
| FR-REP | Reproducibility [M0] | Typed configs; immutable manifests (config hash, seed, generator version, environment, git state, output content hashes); append-only ledger; `verify` command. |
| FR-DATA | A. Point-in-time observatory [M2] | Versioned raw snapshots with SHA-256. Observation, publication and availability timestamps. Vintage-aware macro data. Corporate-action handling. Missingness reports. Leakage detectors. Licence register. |
| FR-ACCT | Backtesting and accounting [M3] | Explicit execution timing, costs, slippage and delays. Accounting checked against an independent oracle implementation. |
| FR-MODEL | C. Research laboratories [M4] | Alpha (IC, decay, turnover, exposure, cost sensitivity). Volatility (rolling, EWMA, GARCH, HAR, ML baseline on identical targets). Fixed income (pricing, YTM, duration, convexity, DV01, Nelson–Siegel, scenarios). Portfolio (EW, min-var, MV, shrinkage, risk parity, constrained). Regimes. Cross-asset dependence. |
| FR-DSL | B. Hypothesis discovery [M5] | Typed expression DSL with lag-safe operators, complexity measure and enumerative/evolutionary search. Every hypothesis carries id, expression, interpretation or "exploratory", data requirements, availability constraints, protocol, falsification criteria and history. Append-only search ledger. Sealed holdout unreachable from discovery. |
| FR-FALS | F. Falsification engine [M6] | Dependence-aware bootstrap, multiple-testing control, White RC / Hansen SPA, DSR, PBO (where valid), Diebold–Mariano, placebo and randomisation tests, ablations, stability tests. Each documents H0/H1, assumptions, statistic, reference distribution and failure modes. Size and power are measured on synthetic DGPs. |
| FR-ADV | E. Adversarial breaker [M7] | Constrained search for minimal plausible perturbations. Failure-boundary maps. Constraint sets declared before evaluation. |
| FR-ID | G. Identifiability [M8] | Observational-equivalence experiments, identifiability diagnostics, Bayesian model uncertainty, prior sensitivity, partial identification where justified, machine-checkable witnesses. |
| FR-EVID | H. Evidence graph [M9] | Versioned relational store (DuckDB/SQLite) for hypotheses, datasets, models, configs, evidence (supporting and contradicting) and decisions. No destructive updates. |
| FR-PLAN | I. Experiment planner [M9] | Transparent heuristic scheduler vs random, exhaustive and fixed-priority baselines under equal budget. |
| FR-RPT | J. Reporting [M9–M11] | Dossier per investigation, with all charter-mandated sections and the five-way verdict. |

## 4. Non-functional requirements

| ID | Requirement |
|---|---|
| NFR-1 | Determinism: identical config + seed + dependency versions give bit-identical outputs (verified by content hash). |
| NFR-2 | Peak memory per default experiment ≤ 4 GB. Configs exceeding 2.5×10⁸ float64 signal values are rejected. |
| NFR-3 | Default test suite completes in under 5 minutes on the reference laptop. |
| NFR-4 | Windows 11 native is primary. Linux (WSL2/CI) is secondary and must also pass. |
| NFR-5 | Dependencies are added only when a milestone needs them. Each addition is recorded in DECISIONS.md. |
| NFR-6 | No network access is needed to run experiments on cached data. |

## 5. Release gates

A milestone is complete only when ACCEPTANCE_CRITERIA.md is met *with execution evidence*.
Compilation or passing unit tests alone does not count.
