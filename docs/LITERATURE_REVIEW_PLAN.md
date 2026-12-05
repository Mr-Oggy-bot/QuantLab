# Literature Review Plan

> **Verification status: every reference below was listed from memory during M0 and is
> UNVERIFIED.** Before any reference is cited in a dossier or publication, check its
> authors, year, venue and claimed content against the primary source, and mark it
> `verified` in `docs/literature/register.csv` (to be created). No novelty claim is made
> until §4 is complete.

## 1. Goals

1. Position the novelty candidates NC1–NC5 (RESEARCH_CHARTER.md §6) against prior work.
   Drop or re-scope any candidate that prior work already covers.
2. Get the exact assumptions, null hypotheses and known failure modes of every statistical
   procedure implemented in M6.
3. Find established empirical facts (stylised facts, anomaly replication rates) to use as
   *validation targets* for M1 simulators. They are not targets to optimise.

## 2. Search protocol

* Sources: Google Scholar, SSRN, arXiv (q-fin.ST, q-fin.PM, stat.ME, econ.EM), NBER working
  papers, journal sites (JF, JFE, RFS, Econometrica, JoE, JBES, J. Financial Econometrics,
  Management Science, Journal of Portfolio Management, Quantitative Finance).
* Query families: "data snooping technical trading rules"; "multiple testing cross-section
  expected returns"; "backtest overfitting"; "automated alpha mining / formulaic alphas /
  genetic programming trading rules"; "synthetic financial time series validation";
  "adversarial robustness backtest / stress testing strategies"; "partial identification
  finance"; "observational equivalence asset pricing"; "Bayesian experimental design
  sequential testing"; "LLM / agent automated quantitative research" (2023–2026).
* Forward and backward citation chasing from the core references in §3.
* Each source is logged with: claim, method, DGP/data, assumptions, relevance to NC1–NC5,
  verification status.

## 3. Seed reference list (UNVERIFIED, from memory)

**Data snooping and multiple testing**
* White (2000), "A Reality Check for Data Snooping", *Econometrica*.
* Hansen (2005), "A Test for Superior Predictive Ability", *JBES*.
* Romano & Wolf (2005), stepwise multiple testing, *Econometrica*.
* Sullivan, Timmermann & White (1999), data snooping and technical trading rules, *Journal of Finance*.
* Benjamini & Hochberg (1995), the false discovery rate, *JRSS-B*.
* Harvey, Liu & Zhu (2016), "…and the Cross-Section of Expected Returns", *RFS*.
* Bailey & López de Prado (2014), "The Deflated Sharpe Ratio", *Journal of Portfolio Management*.
* Bailey, Borwein, López de Prado & Zhu (2017), Probability of Backtest Overfitting, *Journal of Computational Finance*.
* López de Prado (2018), *Advances in Financial Machine Learning* (purging, embargo, CPCV).

**Replication and anomaly decay**
* McLean & Pontiff (2016), post-publication decay of return predictability, *Journal of Finance*.
* Hou, Xue & Zhang (2020), "Replicating Anomalies", *RFS*.
* Welch & Goyal (2008), equity premium prediction out of sample, *RFS*.
* Stambaugh (1999), predictive regressions, *JFE*.

**Automated strategy discovery**
* Allen & Karjalainen (1999), genetic algorithms for trading rules, *JFE*.
* Kakushadze (2016), "101 Formulaic Alphas", *Wilmott*.
* Recent LLM/agent-based "AI quant researcher" literature (2023–2026): to be searched. Expected
  to be the closest prior art for NC1/NC5.

**Forecast comparison and stability**
* Diebold & Mariano (1995), *JBES*; Giacomini & White (2006), *Econometrica*.
* Andrews (1993), structural change with unknown break point, *Econometrica*; Bai & Perron (1998), *Econometrica*.

**Resampling under dependence**
* Künsch (1989), moving block bootstrap, *Annals of Statistics*.
* Politis & Romano (1994), stationary bootstrap, *JASA*.

**Volatility**
* Engle (1982) ARCH; Bollerslev (1986) GARCH; Corsi (2009) HAR-RV, *J. Financial Econometrics*.
* Patton (2011), robust loss functions for volatility forecast comparison, *J. Econometrics*.

**Fixed income, portfolios, regimes, premia**
* Nelson & Siegel (1987), *Journal of Business*.
* Ledoit & Wolf (2004), covariance shrinkage, *J. Multivariate Analysis*.
* Hamilton (1989), regime switching, *Econometrica*.
* Jegadeesh & Titman (1993) momentum; Moskowitz, Ooi & Pedersen (2012) time-series momentum, *JFE*; Koijen, Moskowitz, Pedersen & Vrugt (2018) carry, *JFE*.

**Identification and ambiguity**
* Manski (2003), *Partial Identification of Probability Distributions*.
* Hansen & Sargent, robustness / model uncertainty (book, 2008).

## 4. Comparison matrix (to fill)

Rows are prior works. Columns:
| Calibrates full pipeline (NC1) | Adversarial minimal perturbation (NC2) | Abstention / identifiability (NC3) | Ledger-based trial counting (NC4) | Adaptive scheduling (NC5) | Synthetic ground truth used | Real data used | Code available |

A novelty candidate survives only if no row covers it *and* the gap is non-trivial, judged
in writing by the principal researcher.

## 5. Timeline

* Before M5: §3 verified; matrix filled for NC1/NC4.
* Before M7: NC2 matrix complete.
* Before M8: NC3 matrix complete.
* Before M9: NC5 matrix complete.
* M11: final related-work section, from verified sources only.

## 6. Free data-source evaluation (input to M2; licences UNVERIFIED)

| Source | Content | Point-in-time features | Licence concern to verify |
|---|---|---|---|
| FRED / ALFRED (St. Louis Fed) | Macro, rates | ALFRED provides vintages | Series-level copyright notes; API terms |
| U.S. Treasury | Daily par yield curve | Publication-dated | Public domain expected; verify |
| Kenneth French Data Library | Factor returns, portfolios | Revised over time (not PIT) | Terms of use on site |
| Stooq | Daily OHLCV for equities/ETFs/FX/commodity proxies | No PIT universe | Redistribution terms |
| Yahoo Finance via `yfinance` | Adjusted prices, actions | No PIT universe; adjustments revised | Unofficial API; Yahoo ToS restricts use: likely **excluded** unless verified acceptable |
| SEC EDGAR | Filings with acceptance timestamps | True availability timestamps | Fair-access rate limits; User-Agent policy |
