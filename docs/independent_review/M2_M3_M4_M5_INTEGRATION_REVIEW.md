# M2/M3/M4/M5 integration review from the M3 track (read-only)

Sources inspected via `git show` only (M5 added at `29787c5`, §5): Codex M2 `e5f7866` (MARKET_DATA_CONTRACT_V1.md,
M2_TEMPORAL_SPECIFICATION.md, CODEX_M2_HANDOFF.md, M2_ACCEPTANCE_AUDIT.md,
src/quantlab/data/{records,temporal}.py) and Codex M4 `0986e77` (M4_RESEARCH_SPECIFICATION.md,
CODEX_M4_HANDOFF.md, M4_PROVISIONAL_AUDIT.md, src/quantlab/research/portfolio.py).
No Codex worktree was opened or edited. No code from either branch was executed by me.

## 1. Temporal semantics: M2 vs M3

| Topic | M2 (e5f7866) | M3 (EXECUTION_CONTRACT_V1) | Status |
|---|---|---|---|
| Clock | UTC instants; Clock{observation, availability, ingestion, event, publication, effective, revision}; DecisionExecution(decision ≤ execution) | integer period index; decision at CLOSE(t); fill at CLOSE(t+d) or OPEN(t+1+d) | **Needs adapter**: session→period map must be a recorded, injective, order-preserving function |
| Bar adjacency | `realized_return` requires `current.preceding_close == previous.clock.observation` | consecutive rows assumed adjacent; no missing rows | **Incompatible if bars are missing**: M3 must reject (not forward-fill) a gap; adapter must assert adjacency per instrument |
| Availability | strategy may use record only if availability ≤ decision | StrategyView = rows 0..t (all of row t is known at CLOSE(t)) | **Risk**: a bar observed at close t but *available* after decision instant (delayed vendor) must be mapped to row t+k, not t. Adapter must place features by availability, prices by observation, and flag any row where close(t) availability > decision(t) |
| Execution price | raw OHLC per venue/currency | raw close (and optional open) used as mark & fill | aligned if adapter emits raw (unadjusted) bars |
| Corporate actions | cash_dividend (amount per pre-action share) and split; same-day: dividends before splits; requires ActionCoverage over the interval | dividend per pre-action share, applied before same-day split; no coverage concept | Ordering **aligned**. **Gap**: M3 cannot distinguish "no action" from "unknown"; adapter must refuse periods without ActionCoverage |
| Dividend timing | `effective` clock (ex-date) | credited at OPEN_CORPORATE of the period whose close first reflects the ex-date | needs explicit rule: ex-date session ⇒ period; pay-date vs ex-date cash timing is not modelled in M3 (cash credited at ex) — **documented limitation** |
| Total return | TotalReturn record with `basis`; realized_return without reinvestment | `MarketPanel.total_returns()` = (k P_t + D_t)/P_{t−1} − 1 | numerically the same formula; strategies should consume one source only (prefer M3's derived series from adapted raw data, cross-checked with M2 `realized_return`) |
| Currency | per-bar currency; dividend currency conversion raises | single implicit currency | adapter must assert single currency (as M2 does for dividends) |
| Volume / liquidity | volume optional | liquidity_notional per period from ExecutionConditions | volume→liquidity requires a declared assumption (participation × close × volume, using *lagged* volume only if same-day volume is unavailable at decision) |
| Tradability / universe | UniverseMembership records | `tradable` boolean per (t, asset) | map membership & halts to `tradable`; survivorship: delisted names must stay in panel with tradable=False and a terminal value rule (M3 has no delisting cash-out — **gap**) |
| Revisions | versioned records; revision clock | none | prices assumed final; revised bars must be rejected or pinned to the version available at decision |

## 2. Accounting / information incompatibilities (ranked)

1. **Weight budget tolerance mismatch (M4→M3, concrete).** M4 `_checked` accepts
   |Σw − budget| ≤ 1e-9; M3 `validate_target_weights` rejects Σw > 1 + 1e-12. A SLSQP
   minimum-variance or risk-parity output with Σw = 1 + 5e-10 passes M4 and raises
   `InfeasibleAllocation` in M3. Bridge must not silently renormalise (M3 forbids it);
   proposal: M4 projects to Σw ≤ 1 exactly (scale by 1/max(1, Σw) and record the
   residual) *before* emitting, and the bridge test covers Σw ∈ {1−1e-9, 1, 1+1e-13, 1+1e-9}.
2. **Leverage.** `volatility_target(max_gross>1)` is valid in M4; M3 is long-only gross ≤ 1.
   Codex handoff already states max_gross = 1 for integration — agreed; a leveraged
   execution contract is out of scope.
3. **Residual cash explicit vs implied.** M4 TargetWeights.cash = 1 − budget; M3 implies
   cash = 1 − Σw. Equivalent only if budget == Σw within 1e-12 (see item 1).
4. **Abstention.** M4 explicit abstention ↔ M3 `None` (no order) vs NaN row (ScheduleStrategy).
   Must not map to zeros (that would liquidate). Partial abstention (some assets) has no
   M3 representation — proposal: per-asset NaN means "keep current target" is NOT
   supported; bridge must either abstain wholly or treat missing scores by a declared rule.
5. **Instrument order.** M3 arrays are positional; M2/M4 keyed by stable IDs. Bridge
   must bind to `MarketPanel.instrument_ids` and assert set equality per decision.
6. **Same-close information.** M4 features "at the close of t target r_{t+1}" — matches
   M3 delay 0 (idealised). Realistic integration should use delay ≥ 1 or next_open; the
   "instantaneous" label must propagate to M4 economic reports.
7. **Fit cutoff vs view.** M4 fitted params inherit latest availability of training
   labels; label r_{t+1} is only available at close t+1. Under walk-forward use inside
   an M3 strategy, the fit at decision t may only use labels with availability ≤ t, i.e.
   pairs (x_s, r_{s+1}) with s+1 ≤ t. The M3 StrategyView supplies total_returns[0..t],
   so this holds only if the strategy aligns pairs itself — **leakage hazard**;
   recommend using `SyntheticMarket.predictive_pairs`-style helper on the view.
8. **Cost basis.** M4 reports predictive evidence only; any M4 "economic edge" must use
   M3 net NAV, with costs from ExecutionConditions documented as assumptions.
9. **Calendar.** P = 252 is a label in synthetic M3; M2 sessions are actual; annualisation
   for real data must use the realised session count per year from the M2 calendar.

## 3. Integration plan (proposal; requires human approval and M2/M3 gates)

Phase A – contracts (no code merge):
 A1. Agree `SessionPeriodMap` (M2 owns): ordered sessions → period_index, with decision
     instant, close observation instant, open instant, and availability witness per row.
 A2. Agree bridge semantics for weights (items 1–5 above) in EXECUTION_CONTRACT_V1 §open
     questions; ADR in each namespace referencing the other.
Phase B – adapters (each its own branch, reviewed):
 B1. `panel_from_temporal(view_factory, instruments, sessions)` in M3 adapters; refuses
     missing bars, missing ActionCoverage, mixed currency, revised bars after decision.
 B2. Cross-check: M3 `MarketPanel.total_returns()` vs M2 `realized_return` on every row,
     agreement 1e-14 relative (both float64; same formula).
 B3. `M4Strategy(Strategy)` wrapper: calls M4 models on the causal view, projects
     weights per item 1, maps abstention → None, records model/fit identity per decision.
Phase C – evidence:
 C1. Synthetic end-to-end: M1 market → (M2 records synthesised with known availability
     delays) → M3 panel → M4 strategy → M3 run; oracle agreement unchanged.
 C2. Leakage canaries: perturb data with availability > decision; decisions must be
     invariant (extend `test_decisions_invariant_to_future_data`).
 C3. Phantom-Alpha style defect injection at the bridge (off-by-one availability).
Phase D – acceptance: each milestone's gate separately; no combined claim.

Merge order proposal: M2 → M3 (rebased, conflicts only in shared docs) → M4. Shared
files with conflict risk: PROGRESS.md, docs/DECISIONS.md, docs/KNOWN_LIMITATIONS.md,
pyproject.toml (deps), src/quantlab/__init__? (check), tests/conftest.py (check).

## A. Mathematical assumptions behind Phantom Alpha

Written while v2 ran and **before its outcomes were seen**. This section is kept as written.
Two expectations in it were wrong. H3 was expected to be possibly underpowered. It was
supported, with t = 11.75 and 168/200 seeds positive. H5 was expected to be possibly
offset by costs. It was supported, but the planted net Sharpe is only about +0.05
(see docs/M3_PROVISIONAL_AUDIT.md).

1. **Inference unit.** Seeds are independent (distinct seeds 3000000+rep, PCG64 via M1
   `generate`). Paired differences D_r = f(variant, seed r) − f(correct, seed r) are i.i.d.
   The test is Student t with df = 199. Validity needs only finite variance and a CLT at
   R = 200. Sharpe differences are bounded for these DGPs (σ = 0.01, T = 1260), so their
   moments are finite. Skew of D is reported as a diagnostic, not as a decision.
2. **Multiplicity.** 16 one-sided primaries with Bonferroni 0.003125. FWER ≤ 0.05 under
   any dependence, which matters because the hypotheses share seeds. This is
   conservative, which is acceptable for a pilot.
3. **H1 (look-ahead).** The strategy at decision t sees rows up to t+delay+1 = t+2. The
   fill at CLOSE(t+1) earns r_{t+2}. Momentum therefore holds w ∝ max(r_{t+2},0) while
   earning r_{t+2}, so the effect is mechanically huge. The magnitude is irrelevant:
   H1 tests detection of the direction. Look-ahead has no effect on equal weight. On
   signal tilt the effect is unclear: the signal row t+2 is s_{t+2}, which predicts
   r_{t+3}, not r_{t+2}. So any effect on signal tilt is a correlation artefact, and it
   is secondary only.
4. **H2 (cost omission).** The cost stream is strictly positive whenever turnover > 0.
   Equal weight rebalances daily, so its drift turnover is > 0 on every seed. The
   effect's sign is deterministic per seed, so p ≈ 0 is expected. This hypothesis is a
   positive control, not a discovery.
5. **H3 (instantaneous).** The predictive correlation is ρ = 0.05 at delay 0 versus
   ρφ = 0.045 at delay 1. The expected difference is small: about 0.005·σ-scaled per
   period, and the per-seed Sharpe difference is ~O(0.1/√years)… Power may be low, and
   the result **may legitimately be inconclusive**. That would be a valid finding,
   not a failure; it was not power-checked in advance. This limitation must be stated.
6. **H4 (retrospective).** The per-period bias (Σw r² − r_p²)/(1+r_p) ≥ 0 holds for long-only
   weights (Jensen/variance). It is exactly 0 only if every held return equals r_p.
   The sign is deterministic, so this is also a positive control.
7. **H5 (planted vs null).** Common random numbers mean the null and planted runs share
   signals and innovations. The planted run adds ρ·(standardised signal) to the mean
   component. The test measures planted alpha net of costs at delay 1. Signal-tilt
   turnover is high (φ = 0.9 daily signal), and cost (10 bp per unit notional) may
   offset the gross gain. **Inconclusive or contradicted is possible and must be
   reported as-is.**
8. **Secondary: naive and NW size on gross null returns.** For a correct, cost-free null
   with μ = 0, gross returns have mean 0, so the size check is valid. Net returns have
   negative mean, which is why the spurious-discovery rate is computed on net returns,
   one-sided.
9. **H4 magnitude approximation.** 252σ²(1−1/N)(1−c) is approximate. It assumes equal
   weights and equicorrelation c = 0.3 on raw innovations. Planted mean components and
   drift of weights are ignored. The comparison is descriptive only.
10. **Not covered.** Heavy tails, regime shifts, N ≠ 10, other cost levels, short
    selling, and the effect of the lot or participation cap (the campaign uses neither).

## B. Failure modes not covered by the 12 M3 mutants (candidate new mutants/tests)

| # | Failure mode | Current coverage | Proposed check |
|---|---|---|---|
| F1 | Pending (unfilled, delay ≥ 1) orders not adjusted for a split between decision and fill | oracle has splits, but delay>0 together with split-on-pending-period not targeted | targeted test: split on t+1 with delay 2; mutant: skip pending adjustment |
| F2 | Order sized from held only, ignoring pending, so it double-buys when delay ≥ 2 and rebalances every period | implicit in the oracle | mutant: projected = held |
| F3 | tradable=False on the fill day but True on the decision day | hand test exists? verify; no mutant | mutant: ignore tradable at fill |
| F4 | `beyond_horizon` orders silently dropped vs recorded | recorded; no mutant | mutant: drop the record and assert the trade-log count |
| F5 | NAV ≤ 0 or cash → negative under fixed fees with tiny NAV | `fee_exceeds_cash` path | property test: NAV0 tiny, fixed fee large |
| F6 | Risk-free / cash accrual non-zero (real data) | rf = 0 only | out of scope; flag in limitations |
| F7 | Survivorship: delisted asset with no terminal price | none | contract gap (see integration review) |
| F8 | Lot rounding at exact boundaries (q = k·lot ± 1 ulp) | lot tests | Hypothesis test near the boundary; floor must not drop a whole lot through float error |
| F9 | Adapter price-index drift (cumprod over 1260 periods; relative error ~T·ε) | rtol 1e-13 at T = 80 | test at T = 5000 with the explicit bound |
| F10 | Stale orders surviving a later rebalance (two batches pending for the same fill) | none explicit | test: delay 2, decisions at t and t+1, fills netted correctly |
| F11 | Dividend on a non-tradable day | not targeted | oracle branch |
| F12 | Metric annualisation P mismatch (P = 252 vs 12) | explicit argument | API has no default → keep it that way; test that a missing P raises |
| F13 | Sortino denominator over the downside subset only | covered by a hand case? check | mutant: DD over the downside subset |
| F14 | NW bandwidth off-by-one (L vs L+1) | statsmodels oracle (WSL only) | Windows-runnable hand case |
| F15 | Purged split embargo applied only before the test fold, not after | split tests | mutant |
| F16 | Strategy mutating `view.portfolio` | arrays read-only; is PortfolioSnapshot frozen? verify | test |
| F17 | Campaign: same seed reused across variants changes when the variant order changes | CRN assumption | test: run_seed outputs invariant to variant order |
| F18 | Runner: source-hash check bypassed if only `experiments/` changed in tracked code | by design | document |

## C. Independent audit checklist (M3), applied in docs/M3_PROVISIONAL_AUDIT.md

Evidence integrity
- [ ] Every number in the audit traces to a run_id or a quoted command output
- [ ] Ledger: append-only diff (`git diff experiments/ledger.jsonl` shows only + lines)
- [ ] All aborted, refused or failed runs are retained, with failure.json and ledger events
- [ ] The v2 manifest preregistration_sha256 equals the canonical hash of configs/m3_phantom_alpha_v2.json at commit a272307
- [ ] The v2 config differs from v1 only in budget (+ id/amends) — machine diff
- [ ] dataset_sha256 matches backtests.jsonl on disk
- [ ] git.commit = a272307, git.dirty = false at start

Statistics
- [ ] Recompute every primary paired t and p from backtests.jsonl with independent code (scipy.stats.ttest_1samp or a manual t + scipy t.sf)
- [ ] Decision rule applied exactly: α = 0.003125, one-sided, three-way outcome
- [ ] Report the inconclusive and contradicted hypotheses explicitly
- [ ] No threshold, hypothesis or variant changed after viewing (compare prereg doc at a272307)
- [ ] Secondary analyses are labelled "no decision"

Engine correctness
- [ ] Oracle agreement test passes (40 seeds), max disagreement recorded
- [ ] 12/12 mutants detected, output saved
- [ ] Identities I1–I6 within tolerance on campaign-like runs
- [ ] Windows and Linux pytest at the final commit, outputs saved
- [ ] ruff check and format check, outputs saved

Boundaries
- [ ] AST: defects imported only by phantom_alpha.py
- [ ] No ground_truth / oracle_state reaches a strategy (adapter test)
- [ ] No sealed access, no Codex worktree edits, no merges or pushes

Claims
- [ ] No "works/proven" language; synthetic-only scope stated
- [ ] M3 status = provisional; final acceptance requires M2 integration


## 5. Codex M5 (`agents/codex-m5` @ `29787c5`): read-only review against the nine interface requirements

Inspected: M5_MATHEMATICAL_SPECIFICATION.md, CODEX_M5_HANDOFF.md, M5_PROVISIONAL_AUDIT.md,
and a keyword-level reading of `src/quantlab/discovery/{market,evaluator,language,search}.py`.
No M5 code was executed here. This is not a full code review: the
"Status" column describes what the committed text and code visibly provide.

| # | Requirement | Visible in M5 @ 29787c5 | Status |
|---|---|---|---|
| 1 | Feature and label availability timestamps | M2 eligibility before exposing cells. Synthetic availability is checked against declared origins (`market.py`). Labels come from a prefix whose labels are available | provided for synthetic input |
| 2 | Stable instrument IDs | unique, non-empty instrument IDs bound into the information-set receipt | provided |
| 3 | Abstain vs liquidate vs zero exposure | explicit unavailable-score records; mapping to M3 orders deferred to integration | **open: shared policy needed** |
| 4 | Statistical vs economic edge | the spec states economic eligibility needs an accepted M3 contract. No explicit classification field found by keyword search | needs confirmation |
| 5 | Recorded execution assumptions | none (M5 emits scores, not orders) | open, integration work |
| 6 | Reject unsupported gaps / incomplete coverage | missing cells are **masked**. A candidate abstains below `minimum_coverage`. Cross-sectional ops need a complete panel | partial: masking is not rejection. M3 still refuses gaps at the panel level |
| 7 | Provenance of fitted transforms and training pairs | expressions have no fitted parameters beyond fixed trailing windows. Prefix buffers are owned (3fa2b05 fix) | provided for the current grammar; must be extended if fitted transforms are added |
| 8 | Shared numerical feasibility policy | not applicable until M5 emits allocations | open |
| 9 | No miscalibrated DM test as a confirmed discovery gate | the handoff states the DM calibration failure. The objective uses descriptive IC only | provided |
