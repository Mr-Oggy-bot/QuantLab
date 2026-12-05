"""M3.7 adversarial accounting laboratory: inject financial defects, require detection.

Usage: python scripts/m3_mutation_check.py [WORKDIR]

Reuses the copy-mutate-test mechanism of scripts/mutation_check.py (the repository is
never modified). Each mutant is a meaningful financial or mathematical defect; the
"expected failure" column states which independent check must catch it. Detection of
every listed mutant does NOT show that no other defect exists.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import mutation_check  # noqa: E402

HAND = "tests/backtest/test_accounting_handcalc.py::"
ORACLE = (
    "tests/backtest/test_oracle_agreement.py::test_engine_matches_oracle_on_randomized_portfolios"
)
TIMING = "tests/backtest/test_timing_and_leakage.py::"
METRICS = "tests/backtest/test_metrics.py::"

# (name, file, anchor, replacement, tests, expected failure behaviour)
M3_MUTANTS = [
    (
        "m3_trade_before_signal_availability",
        "src/quantlab/backtest/engine.py",
        "end = t + 1",
        "end = t + 2",
        [
            TIMING + "test_decisions_invariant_to_future_data",
            TIMING + "test_strategy_view_is_causal_and_observable_only",
        ],
        "strategy sees row t+1 at decision t: future-perturbation invariance and view length fail",
    ),
    (
        "m3_transaction_cost_sign",
        "src/quantlab/backtest/accounting.py",
        "self.cash -= dq * price + fee",
        "self.cash -= dq * price - fee",
        [HAND + "test_known_fees_and_insufficient_cash", ORACLE],
        "fees credited instead of debited: hand-computed NAV and oracle cash disagree",
    ),
    (
        "m3_double_counted_returns",
        "src/quantlab/backtest/engine.py",
        "                positions[t] = port.q",
        '                port.cash += rec["holding"][t]\n                positions[t] = port.q',
        [HAND + "test_buy_and_hold_zero_cost", ORACLE],
        "holding P&L credited to cash on top of mark-to-market: identity I4 and oracle fail",
    ),
    (
        "m3_incorrect_order_timing",
        "src/quantlab/backtest/contracts.py",
        "return decision_period + self.delay + (1",
        "return decision_period + max(self.delay - 1, 0) + (1",
        [
            TIMING + "test_delay_d_first_earns_return_t_plus_d_plus_1",
            HAND + "test_delayed_execution_versus_instantaneous",
        ],
        "fills one period early: first earned return and hand delayed NAV fail",
    ),
    (
        "m3_phantom_cash_short_sale",
        "src/quantlab/backtest/accounting.py",
        "            if size > held:",
        "            if size > held and False:",
        [HAND + "test_nonnegative_position_constraint_caps_sales"],
        "selling unheld shares would create cash; kernel raises AccountingError, cap test fails",
    ),
    (
        "m3_trade_log_inconsistent_with_positions",
        "src/quantlab/backtest/accounting.py",
        "filled_qty=float(filled[i]),",
        "filled_qty=float(requested[i]),",
        [
            HAND + "test_known_fees_and_insufficient_cash",
            HAND + "test_liquidity_cap_and_lot_rounding",
            ORACLE,
        ],
        "log records requested not filled quantity: trade-log replay (I3/I4) fails",
    ),
    (
        "m3_weight_normalization",
        "src/quantlab/backtest/strategies.py",
        "x / total",
        "x / x.max()",
        [
            "tests/backtest/test_strategies.py::test_normalize_long_only_sums_to_one_and_preserves_proportions"
        ],
        "weights scaled by max not sum: sum-to-one property fails (engine also rejects >1)",
    ),
    (
        "m3_double_counted_dividend",
        "src/quantlab/backtest/accounting.py",
        "self.cash += income",
        "self.cash += 2 * income",
        [HAND + "test_dividend_and_split_fixture", ORACLE],
        "dividend credited twice (as if prices were also total-return adjusted): fixture NAV fails",
    ),
    (
        "m3_hidden_leverage_validation",
        "src/quantlab/backtest/contracts.py",
        "if w.sum() > 1.0 + WEIGHT_TOLERANCE:",
        "if w.sum() > 2.0 + WEIGHT_TOLERANCE:",
        [HAND + "test_infeasible_targets_rejected"],
        "levered targets silently accepted and scaled: infeasible-target rejection test fails",
    ),
    (
        "m3_hidden_leverage_margin_buys",
        "src/quantlab/backtest/accounting.py",
        "if fixed + variable <= available:",
        "if True:",
        [HAND + "test_known_fees_and_insufficient_cash", ORACLE],
        "buys not scaled to cash (borrowing): negative cash raises, hand case fails",
    ),
    (
        "m3_invalid_drawdown_excludes_initial_peak",
        "src/quantlab/backtest/metrics.py",
        "return (1.0 - v / np.maximum.accumulate(v))[1:]",
        "v = v[1:]\n    return 1.0 - v / np.maximum.accumulate(v)",
        [
            METRICS + "test_max_drawdown_hand_cases",
            METRICS + "test_max_drawdown_matches_brute_force",
        ],
        "running peak ignores initial capital: hand case [0.8, 0.9] and brute force fail",
    ),
    (
        "m3_simulator_only_information_in_features",
        "src/quantlab/backtest/adapters.py",
        "features=np.asarray(obs.signals),",
        'features=np.asarray(obs.signals) + market.oracle_state.get("full_spread", np.zeros(r.shape))[:, :, None],',
        [TIMING + "test_adapter_panel_ignores_oracle_state_and_truth"],
        "latent spread path leaks into features: oracle-state invariance fails",
    ),
]


def main() -> int:
    prefix = os.environ.get("QUANTLAB_MUTATION_PREFIX", "m3_")
    mutation_check.MUTANTS = [m[:5] for m in M3_MUTANTS if m[0].startswith(prefix)]
    os.environ["QUANTLAB_MUTATION_PREFIX"] = ""
    for name, path, *_rest, expected in M3_MUTANTS:
        print(f"# {name} ({path}): expected -> {expected}")
    return mutation_check.main()


if __name__ == "__main__":
    sys.exit(main())
