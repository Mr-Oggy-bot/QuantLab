"""FAULT INJECTION for the Phantom Alpha campaign (M3.8) — research use only.

Each class/function reproduces one *implementation defect* found in careless backtests,
so its effect on apparent performance can be measured against the correct engine.
Nothing in quantlab.backtest imports this module (tested). Definitions are absolute
(relative to the fill), so each variant changes exactly one thing:

* ``LookAheadEngine`` — one-period look-ahead: at a decision at CLOSE(t) the strategy
  receives rows through ``t + delay + 1``, i.e. it sees the first full-period return its
  fill will earn (``r_{t+d+1}``). Fill timing and costs are unchanged.
* ``CostOmissionEngine`` — transaction costs are computed and *reported* but refunded to
  cash, so NAV ignores them (fees and implicit spread/impact costs).
* Instantaneous execution needs no subclass: run the correct engine with ``delay=0``
  where the declared assumption is ``delay=1`` (trading at the close that produced F_t).
* ``retrospective_weight_returns`` — period returns computed with *end-of-period*
  (ex-post, drifted and renormalised) weights instead of start-of-period weights, the
  classic vectorised ``(weights_t * returns_t)`` misalignment. Costs are kept.
"""

from __future__ import annotations

import numpy as np

from quantlab.backtest.contracts import BacktestResult, MarketPanel, StrategyView, readonly
from quantlab.backtest.engine import BacktestEngine


class LookAheadEngine(BacktestEngine):
    def _view(self, t, portfolio):
        honest = super()._view(t, portfolio)
        end = min(t + self.config.delay + 2, self.panel.n_periods)
        p = self.panel
        return StrategyView(
            t=t,
            close=readonly(p.close[:end]),
            open=None if p.open is None else readonly(p.open[:end]),
            dividend=readonly(p.dividend[:end]),
            split_factor=readonly(p.split_factor[:end]),
            total_returns=readonly(self._returns[:end]),
            features=readonly(p.features[:end]),
            tradable=readonly(p.tradable[:end], np.bool_),
            portfolio=honest.portfolio,
        )


class CostOmissionEngine(BacktestEngine):
    def _execute_orders(self, portfolio, quantities, ctx):
        records = super()._execute_orders(portfolio, quantities, ctx)
        portfolio.cash += sum(r.fee + r.implicit_cost for r in records)  # the defect
        return records


def retrospective_weight_returns(result: BacktestResult, panel: MarketPanel) -> np.ndarray:
    """Defective per-period returns using end-of-period weights (costs retained)."""
    r = panel.total_returns()
    t_n = panel.n_periods
    out = np.zeros(t_n)
    prev_nav = result.initial_cash
    q_prev = np.zeros(panel.n_assets)
    cash_prev = result.initial_cash
    prev_close = panel.reference_close if panel.reference_close is not None else panel.close[0]
    for t in range(t_n):
        drifted = q_prev * prev_close * (1.0 + np.nan_to_num(r[t]))  # value at end of t
        end_value = cash_prev + drifted.sum()
        w_post = drifted / end_value if end_value > 0 else np.zeros_like(drifted)
        out[t] = float(w_post @ np.nan_to_num(r[t])) + result.trading_pnl[t] / prev_nav
        prev_nav = result.nav[t]
        q_prev = result.positions[t]
        cash_prev = result.cash[t]
        prev_close = panel.close[t]
    return out
