# M4 quantitative research baseline specification

**Proposed mathematical contracts.** This specification supports the parallel
M4 track from `e5f7866`. M2 live ALFRED validation and real-return partition
approval remain open. The M3 accounting gate and execution-dependent M4 acceptance
are separate requirements. The contracts here describe synthetic research and
hypothetical mathematical inputs.

## Information and timing contract

Use M1 `Observations` and `feature_target` for horizon-one synthetic relationships.
For calendar data, use M2 decision-scoped `TemporalView` and `FeatureCompiler`
values, retaining the availability witness. Any extension to multiple horizons
joins by explicit decision, label interval and label availability. A feature at
the close of period \(t\) targets the first return realized at \(t+1\). Fitted
parameters inherit the latest availability of all training features and labels.
All transformations, state initialization and hyperparameter selection use
information eligible by the declared cutoff. Use common chronological fit and
evaluation periods, with an availability gap for any training label that would
overlap evaluation. Record the exact common evaluation rows and any abstentions.

Each result carries the series/instrument identity, origin, target interval,
horizon, units, fit cutoff, applicable feature witness, evaluated dataset hash
and model/configuration identity. Missing observations and failed fits produce
explicit abstentions. An evaluation-only scorer may compare outputs to the M1
truth registry or oracle state. Fit and prediction APIs receive observable inputs.
Latent factors, regime states, coefficients and true variances can be used after
forecasts freeze to score recovery or stratify results. They cannot be used to
select fit rows or generate forecasts.

## Alpha research

| Baseline | Definition and scope |
|---|---|
| Time-series momentum | Trailing cumulative simple total return over eligible contiguous intervals. For M1 simple excess returns, use the arithmetic trailing sum and label it as excess-return momentum. |
| Cross-sectional momentum | Rank eligible momentum values within the effective universe at each decision and common reference timestamp. Use average ranks for ties. Report coverage and abstain for a degenerate cross-section. |
| Mean reversion | Reverse the sign of a registered short trailing return or use the negative deviation from a registered causal trailing mean. Fix the variant before evaluating it. |
| Volatility-adjusted momentum | Divide trailing momentum by the square root of a strictly positive trailing variance estimate from the same eligible information set. Report any registered variance floor and when it binds. |
| Factor regression | Compare an intercept and observable lagged controls with a nested model that adds the signal. Use QR/SVD least squares and disclose rank failure. M1 factor oracle arrays remain scoring inputs only. |
| Risk-adjusted ranking | Rank standardized forecasts by predicted per-period risk on a fixed eligible comparison panel. Report denominators and coverage. A score has no execution or wealth interpretation. |
| Signal decay | Evaluate a fixed set of label horizons or signal ages on matched rows. Use M1 analytical decay only where the registry supports the relevant information set. Stratify latent state or age in the scorer after predictions freeze. Overlapping horizons induce dependent errors. |

Compute Pearson IC with centered dot products and Spearman IC by applying
Pearson to midranks. Report sample count and abstain for constants or insufficient
variation. Compute cross-sectional IC per decision before aggregating across
dates. An unconditional pooled IC has a different estimand and needs its own
label. For conditional and incremental comparisons, report the signal
coefficient, partial IC after residualizing both variables against the same
controls, and the held-out loss difference between frozen baseline and augmented
models on matched rows. Declare the controls and residualize only with eligible
training data when residuals are used as evaluation forecasts. For an in-sample
descriptive partial IC, explicitly identify the sample used for both projections.

Statistical edge concerns information about the conditional return. Incremental
edge is relative to a declared baseline. Economic edge requires feasible realized
positions, order timing, costs and a benchmark supplied by the accepted M3 engine.
The provisional deliverables report predictive evidence only.

## Volatility forecasting

The first comparison targets one-period conditional variance under a zero or
known constant conditional mean. The observable proxy is the squared next-period
return innovation \(q_{t+1}\). When the mean is estimated, document the eligible
mean estimator or interpret the target as a conditional second moment around a
declared center. Daily squared returns are a noisy daily proxy. Synthetic latent
variance is a separately labelled evaluation oracle. Conditional on information
at the forecast origin, the proxy must be unbiased for the robustness property of
the chosen loss. [Patton, volatility proxies](https://public.econ.duke.edu/~ap172/Patton_vol_proxies_JoE_2011.pdf).

| Model | One-step definition |
|---|---|
| Historical variance | Average the last \(L\) squared innovations for the zero-mean contract. A centered sample variance is a distinct estimator. |
| EWMA | \(h_{t+1}=\lambda h_t+(1-\lambda)q_t\). Declare the decay, initialization and required warm-up. |
| GARCH(1,1) | \(h_{t+1}=\omega+\alpha q_t+\beta h_t\), with positive intercept, nonnegative shock and persistence coefficients, and \(\alpha+\beta<1\) for finite variance under standardized innovations. |
| GJR-GARCH | Add \(\gamma q_t\mathbf{1}_{\epsilon_t<0}\). Require \(\alpha+\gamma\ge 0\). Under symmetric standardized innovations impose \(\alpha+\beta+\gamma/2<1\) for finite unconditional variance. |
| EGARCH | Apply the recursion to \(\log h\) with terms \(\alpha(|z_t|-E|z_t|)+\gamma z_t+\beta\log h_t\), where \(z_t=\epsilon_t/\sqrt{h_t}\). Gaussian estimation uses \(E|z|=\sqrt{2/\pi}\). Check exponentiation and finite forecasts. Log-variance persistence alone does not guarantee all ordinary variance moments. |
| HAR-style daily proxy | Regress the next squared innovation on short-, weekly- and monthly-scale trailing means of the daily proxy. Use a documented positive forecast rule. The inputs are daily return proxies rather than intraday realized measures. |
| Ridge | Use the same trailing summaries and declared eligible lagged features, standardize using the fit sample, and penalize the slopes with a fixed or chronologically selected penalty. Record clipping or abstention for nonpositive predictions. |

Fit each parametric model on the same declared training history. Freeze
parameters for the first comparison and update filter states only as returns
arrive. Use an identical forecast index and horizon. Any exclusion of an origin
uses a declared common rule across models and is reported by model and origin.
Each variance path is filtered forward. A numerical failure preserves the valid
prefix and marks the remaining origins unavailable. Gaussian likelihood fits use
training RMS scale, conditional on the training initialization, and then undo the
scaling. The GJR fit estimates separate nonnegative positive/negative shock
responses and converts their difference to the leverage coefficient.
Use the installed WSL2 `arch` reference for one-step recursion and scale checks,
including asymmetry and aligned origin. Capture convergence flags and retain each
failure. Use an independently coded scalar recursion at fixed parameters to
distinguish implementation disagreement from optimizer differences. XGBoost is
out of the initial comparison pending a specific predictive rationale and
separately declared selection budget. [arch forecasting](https://arch.readthedocs.io/en/stable/univariate/univariate_volatility_forecasting.html).

For target \(q\ge0\) and variance forecast \(h>0\), use QLIKE
\(\log h+q/h\), MSE \((q-h)^2\), MAE \(|q-h|\), and bias \(h-q\). Report
calibration-in-the-large and a descriptive calibration slope/intercept on a
declared evaluation sample. MAE targets a conditional median and is secondary
when the estimand is a variance. Report single-thread fit and forecast times.
For regime comparisons, use scorer-only state or the preregistered break dates,
and disclose evaluation counts and uncertainty by regime.

For comparable loss sequences define \(d_t=L_A(t)-L_B(t)\). H0 is equal mean
loss, E[d]=0. The two-sided H1 is E[d]≠0. The proposed Diebold–Mariano statistic
is the sample mean divided by a Bartlett HAC standard error for the loss
differential. Preregister the bandwidth and a sensitivity range, allowing for
overlap where applicable. A zero/nonfinite estimated long-run variance is an
abstention. The asymptotic reference requires a stable, weakly dependent series
with sufficient moments and positive long-run variance. Nesting, persistent
dependence, breaks and small samples can invalidate nominal inference. Treat a
break-straddling comparison as descriptive unless an appropriate design is
validated. Calibrate size on a stationary null with a known long-run variance
and power under preregistered shifts before interpreting nominal p-values.
[Diebold and Mariano, original paper](https://doi.org/10.1080/07350015.1995.10524599).

## Fixed-income mathematics

The initial instrument is a hypothetical fixed-rate bullet bond. Use explicit
cash-flow times in years and payment amounts in one currency. For regular
coupons use coupon frequency \(m\), nominal annual coupon rate, and exact
period counts. When taking dates, declare ACT/365F or an explicit alternative.
Accrual fractions and discounting year fractions are distinct when there are
irregular coupons. Price the full remaining cash flows. Clean prices, accrued
interest, settlement adjustments, embedded options and traded-bond claims are
outside the initial contract.

For nominal annual yield \(y>-m\) with \(m\) compounding periods per year,
\(P(y)=\sum_i C_i(1+y/m)^{-m t_i}\). Yield to maturity is the bracketed root
for a positive price and nonnegative future flows with at least one positive
flow. Macaulay duration is PV-weighted time, modified duration is
\(-P'(y)/P(y)=D_{Mac}/(1+y/m)\), and convexity is \(P''(y)/P(y)\).
DV01 is the positive local price-loss magnitude for a one-basis-point rise,
\(-P'(y)10^{-4}\), expressed in the bond's currency. Compare against symmetric
finite differences using an independently chosen step and convergence of the
difference quotient. Report finite bump-and-reprice separately if requested.

Continuous spot rates and discount factors satisfy \(D(t)=e^{-t z(t)}\).
The continuous forward rate between \(a<b\) is
\((\log D(a)-\log D(b))/(b-a)\). Keep compounding explicit when converting.
Construct parallel or maturity-specific spot shocks in decimal rate units and
reprice cash flows using shocked discount factors. The initial interpolation
rule is piecewise linear in log discount factors between quoted nodes. Any
extrapolation policy requires separate documentation and a sensitivity check.
Negative spot rates are admissible. Curve fitting alone conveys no guarantee
about rate behavior outside the fitted maturity range.

Fit Nelson–Siegel to continuous synthetic spot observations. With \(x=t/\tau\)
and \(f(x)=(1-e^{-x})/x\), use \(z(t)=\beta_0+\beta_1 f(x)+\beta_2(f(x)-e^{-x})\).
Calculate the small-\(x\) limit stably. Profile over a declared positive decay
range and solve the linear loadings conditionally by QR/SVD. Record rank,
residuals and sensitivity to the maturity grid. A flat curve leaves the decay
unidentified. Market par yields require a separate pricing/bootstrap model.
Nelson–Siegel–Svensson is optional and requires an identifiability diagnostic
for competing decay parameters. [Nelson and Siegel](https://www.nber.org/papers/w1594).

## Portfolio mathematics

Consume a finite expected-return vector when needed, an ordered asset list, a
same-horizon covariance estimate, and explicit long-only lower/upper bounds and
a budget. Check covariance symmetry and positive semidefiniteness with a
documented scale-aware rounding tolerance. Require positive definiteness for
methods that need an invertible covariance. Report gradient and feasibility
residuals independently of the numerical solver's status. An infeasible target
or singular unsupported problem returns an explicit diagnostic.

| Method | Objective or construction |
|---|---|
| Equal weighting | Set \(w_i=1/N\) if feasible in the stated fully invested universe. |
| Minimum variance | Minimize \(w^\top\Sigma w/2\) over the feasible set. Compare unconstrained fully invested solutions to \(\Sigma^{-1}\mathbf1/(\mathbf1^\top\Sigma^{-1}\mathbf1)\). |
| Mean–variance | Minimize \(\gamma w^\top\Sigma w/2-\mu^\top w\), with \(\gamma>0\), over the same constraints. Compare interior cases with the equality-constrained KKT system. |
| Covariance shrinkage | Use \((1-\lambda)S+\lambda\operatorname{diag}(S)\) for a fixed or eligible-fitted \(\lambda\in[0,1]\). Report the coefficient, sample window and covariance conditioning. |
| Risk parity | Solve for positive weights so \(w_i(\Sigma w)_i/(w^\top\Sigma w)=b_i\) for a declared positive budget vector summing to one. Test diagonal covariance against \(w_i\propto \sqrt{b_i}/\sigma_i\). Separately report constraint conflicts and budget residuals. |
| Volatility targeting | Scale a validated risky sleeve using a same-horizon variance estimate and explicit gross exposure limits. Report achievable volatility and residual cash. Reject undefined risk or incompatible bounds. |

Return target weights and diagnostics in declared asset order. M3 determines
whether and when these targets can be executed, and how realized cash, fees and
positions evolve.

The optimization feasibility guard is `1e-9` in weight units. The quadratic
solver checks feasible pairwise exchanges of gradient components after scaling
the objective, with a `2e-6` residual guard. Risk budgeting checks normalized
contributions against their requested shares with a `2e-7` guard. Exact risk
budgeting is solved over positive weights and then checked against the box. A box
which excludes that allocation makes exact risk budgets infeasible for this solver.

## Preregistration and acceptance design

The following is planning input for committed preregistrations. Fix sample
sizes, seeds, targets, fit boundaries, comparison rules, thresholds and compute
budgets before execution. Keep each evaluated hypothesis and outcome in a
separate M4 ledger. Use serial execution and bound the pilot while M3 runs
resource-intensive tests.

| Pilot | Design and independent check |
|---|---|
| Planted signal recovery | M1 null and planted Gaussian cases plus a redundant observable control. Compare estimates with the registry and an independent normal-equation or residualization oracle. Record null size and planted power for any inferential claim. |
| Volatility and regimes | Common-origin forecasts on a zero-mean volatility regime change. Separate proxy and scorer-only oracle metrics. Retain fit failures and degradation by realized regime. |
| GARCH misspecification | Fit the same Gaussian GARCH on a correctly specified M1 path and on a registered heavy-tail or regime path. Report bias relative to identified parameters in the specified case, and forecast loss/failures in the misspecified case. |
| Yield curve recovery | Recover exact synthetic Nelson–Siegel parameters from an identified tenor grid. Include a flat-curve abstention and independent cash-flow/derivative checks. |
| Portfolio sensitivity | Perturb training covariance at fixed ex ante magnitudes. Measure weight movement, constraint residuals and variance under the unperturbed reference covariance. Compare with analytical small-portfolio solutions. |

Run unit, property-based, integration and targeted mutation checks for future
access, shifted target alignment, variance positivity, covariance validity,
bond-price sensitivity and portfolio feasibility. Reuse the existing 1e-10
closed-form bond acceptance tolerance. Add no result-dependent tolerances. Mark
campaigns and tests as unexecuted until their receipts exist.
