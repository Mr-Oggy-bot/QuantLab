# M1.8 controlled costs and execution acceptance

Subgate met; prerequisite bootstrap gate ecbd342. Final overall M1 audit follows;
no M2 implementation started.

Executed Linux commands:

* `python -m ruff check src tests` -> `All checks passed!`
* `python -m ruff format --check src tests` -> `62 files already formatted`
* `python -m pytest -q -p no:cacheprovider` -> `198 passed in 81.41s (0:01:21)`
* `python scripts/m1_8_cost_pilot.py` -> `COST PILOT ACCEPTED`
* `QUANTLAB_MUTATION_PREFIX=execution_ python scripts/mutation_check.py`
  -> `ALL MUTANTS DETECTED`

Logs: results/m1_8/*_initial.txt. Signed negative costs, ignored delays, same-period
return eligibility, fees on zero orders and missing lognormal normalization each
fail independent currency/timing/recursion/moment tests. Existing underlying market
arrays remain identical. Quotes cannot be requested before their availability.
No statistical threshold changed. No production backtester is introduced.

Pilot `20261205T191414872818Z_m1_8_cost_economics_v1`: 385 independent paths in each of four configurations.
Gross, cost and net means agree with analytical expectations within seven
independent-path MC SE, with the fixed precision cap met. Dependence within a path
is accounted for by using its mean as the Monte Carlo unit. Every path receipt,
negative net case and data hash is retained; means/SE independently rederived in
results/m1_8/ledger_verification.json.

Fixed fees have currency units; proportional, half-spread and volatility rates
multiply absolute notional currency. Delay d fills at t+d and first earns r_(t+d+1).
Stochastic spread mean is normalized lognormal; liquidity changes are controlled.
Folded Gaussian products are independently checked by numerical integration, so
volatility cost is not incorrectly assumed independent of turnover. The model
has no empirical impact/capacity/financing calibration. The economic oracle is
limited to an explicit unconstrained stationary signal rule and zero-excess
benchmark, excludes opening boundaries and abstains for unsupported folded laws.
No real-market profitability conclusion.

Every number below traces to the pilot above (currency per unit notional scale).

| Case | Expected net | Observed net | MC SE net | Gross mean | Cost mean |
|---|---|---|---|---|---|
| 0 | 0.000766681517 | 0.000767680238 | 1.01693485e-05 | 0.00100109766 | 0.000233417424 |
| 1 | -0.000108243863 | -9.95689948e-05 | 1.06978484e-05 | 0.000133709174 | 0.000233278169 |
| 2 | 0.000107041205 | 9.29528615e-05 | 1.03140191e-05 | 0.000486008588 | 0.000393055727 |
| 3 | -0.000751338177 | -0.000754691863 | 9.91413673e-06 | 0.00019760515 | 0.000952297013 |

Performance: wall 19.695100896999996 seconds; CPU 16.260074011 seconds; peak 108793856 bytes, from the same manifest. All pilot budgets respected.
