# M3 performance metric conventions

Implementation: `src/quantlab/backtest/metrics.py`; inference: `src/quantlab/backtest/inference.py`.
Validation: `tests/backtest/test_metrics.py` (exact rational `statistics`/`Fraction`
references, brute-force drawdown, `numpy` inverted-CDF quantiles, hand cases, and a
statsmodels HAC oracle run under WSL).

## Sampling assumptions and conventions

| Metric | Definition | Undefined / notes |
|---|---|---|
| Simple return | `r_t = NAV_t / NAV_{t−1} − 1`, `NAV_{−1}` = initial cash | NAV must stay > 0 |
| Log return | `log(1 + r_t)` | NaN if any `r ≤ −1` |
| Cumulative | `Π(1 + r_t) − 1` | — |
| Geometric mean | `exp(mean log(1+r)) − 1` | NaN if `r ≤ −1` or n = 0 |
| Annualised return | `(1 + cumulative)^{P/n} − 1` (compound) | NaN as above |
| Annualised arithmetic mean | `P · mean(r)` | used for paired cost/bias effects |
| Annualised volatility | `√P · sd(r)`, ddof = 1 | n < 2 → NaN; exactly constant series → 0 |
| Sharpe | `√P · mean(r − rf)/sd(r − rf)`, rf per period (scalar or series) | constant excess return → NaN (not ±1e17) |
| Sortino | `√P · mean(r − τ)/DD`, `DD = √(mean(min(r − τ, 0)²))` over **all** n | no downside → NaN |
| Max drawdown | `max_t 1 − V_t / max_{s≤t} V_s`, initial capital included as a peak | returns fraction in [0,1) |
| Turnover | per period `Σ|Δq|·mid / NAV_{t−1}` (one-sided traded notional) | half of the "two-sided" convention some sources use |
| Tracking error | `√P · sd(r − b)` | — |
| Information ratio | `P · mean(r − b) / TE` | TE = 0 → NaN |
| Historical VaR_α | `−x_(⌈nα⌉)`, i.e. minus the inverted-CDF lower α-quantile | α converted exactly from its decimal string |
| Expected shortfall_α | `−(1/(nα))[Σ_{i≤⌊nα⌋} x_(i) + (nα − ⌊nα⌋) x_(⌊nα⌋+1)]` (Acerbi–Tasche) | coherent, ES ≥ VaR |

`P` (periods per year) is always explicit. Synthetic campaigns use P = 252 as a labelling
convention only; synthetic periods have no calendar. Risk-free treatment: M1 returns are
excess returns and cash earns 0, so rf = 0 is consistent. With real data, the cash
accrual and rf series must come from M2 (not implemented).

**√P scaling** is exact only for serially uncorrelated returns. Persistent positions or
autocorrelated P&L make annualised volatility and Sharpe convention values, not
estimates of multi-period risk.

## Uncertainty

No metric function returns a confidence interval. A Sharpe ratio CI is **not** reported
as reliable anywhere in M3. Two mean tests exist only as objects of study:

* naive i.i.d. t-test: mis-sized under serial dependence. An AR(1) φ = 0.5 check
  (preregistered band) shows it over-rejects, consistent with the retained M1.6 failure;
* Newey–West (Bartlett, `L = ⌊4(n/100)^{2/9}⌋`): matches statsmodels (`use_correction=False`)
  to 1e-12; asymptotic; its finite-sample size is measured, not assumed.

Campaign inference uses independent seeds as the unit, so seed-level means are i.i.d.
by construction and a paired t on R = 200 seeds needs only a CLT on the seed level.

## Validation evidence

See PROGRESS.md (M3 section) for the exact commands and outputs. Two metric defects were
found by property tests and fixed before any campaign: constant series gave Sharpe ≈ 1e17
(float sd ≈ 2e-18); fixed by treating exactly constant input as undefined.
