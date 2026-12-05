"""Manual mutation check: inject known generator bugs and confirm the test suite catches them.

Usage:  python scripts/mutation_check.py [WORKDIR]

Each mutant is applied to a fresh copy of src/ + tests/ in WORKDIR (default: a temp dir).
The repository itself is never modified. Exit code 0 iff every mutant is detected
(i.e. at least one selected test fails).
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]

MUTANTS = [
    ("audit_reveal_true_regimes_as_signal","src/quantlab/simulation/regime_market.py",
     "effective = coeff[states] * cfg.signal_decay ** age[:, None]",
     "signals[:, :, -1] = states[:, None]\n    effective = coeff[states] * cfg.signal_decay ** age[:, None]",
     ["tests/test_final_leakage_audit.py::test_true_regime_values_cannot_change_independent_predictors"]),
    ("audit_expose_planted_coefficients_as_signal","src/quantlab/simulation/factor_market.py",
     "lagged = np.empty((cfg.n_periods, cfg.n_assets))",
     "signals[:, :, -1] = c[None, :]\n    lagged = np.empty((cfg.n_periods, cfg.n_assets))",
     ["tests/test_final_leakage_audit.py::test_true_coefficients_cannot_change_independent_predictors"]),
    ("execution_signed_costs","src/quantlab/execution/costs.py","absolute = np.abs(changes)","absolute = changes",
     ["tests/test_execution_costs.py::test_exact_currency_bills_sign_scaling_and_zero_orders"]),
    ("execution_ignored_delay","src/quantlab/execution/costs.py","fill = decisions + conditions.delay","fill = decisions",
     ["tests/test_execution_costs.py::test_exact_currency_bills_sign_scaling_and_zero_orders"]),
    ("execution_same_period_returns","src/quantlab/execution/costs.py","immutable_array(fill + 1)","immutable_array(fill)",
     ["tests/test_execution_costs.py::test_exact_currency_bills_sign_scaling_and_zero_orders"]),
    ("execution_fee_on_zero_orders","src/quantlab/execution/costs.py","(absolute > 0)","np.ones_like(absolute)",
     ["tests/test_execution_costs.py::test_exact_currency_bills_sign_scaling_and_zero_orders"]),
    ("execution_missing_lognormal_normalization","src/quantlab/simulation/cost_liquidity.py","np.exp(logdeviation - v / 2)","np.exp(logdeviation)",
     ["tests/test_execution_costs.py::test_liquidity_prefix_underlying_identity_independent_recursion",
      "tests/test_execution_costs.py::test_liquidity_regime_mean_calibration"]),
    ("bootstrap_stationary_incorrect_restart_probability","src/quantlab/simulation/resampling.py",
     "p = 1 / mean_block_length","p = 1 / (1.1 * mean_block_length)",
     ["tests/test_resampling.py::test_stationary_exact_restart_probability_and_circular_wrap"]),
    ("bootstrap_stationary_fixed_length_substitution","src/quantlab/simulation/resampling.py",
     "restart[t] = rng.random() < p","restart[t] = (t % int(mean_block_length)) == 0",
     ["tests/test_resampling.py::test_stationary_exact_restart_probability_and_circular_wrap"]),
    ("bootstrap_stationary_broken_circular_indexing","src/quantlab/simulation/resampling.py",
     "(indices[t - 1] + 1) % n_source","min(indices[t - 1] + 1, n_source - 1)",
     ["tests/test_resampling.py::test_stationary_exact_restart_probability_and_circular_wrap"]),
    ("bootstrap_moving_wrong_block_length","src/quantlab/simulation/resampling.py",
     "for t in range(0, n_output, block_length):","block_length = 1\n    for t in range(0, n_output, block_length):",
     ["tests/test_resampling.py::test_moving_exact_blocks_and_boundaries"]),
    ("bootstrap_desynchronized_assets","src/quantlab/simulation/resampling.py",
     "return source[indices]","return np.column_stack([source[np.roll(indices,j),j] for j in range(source.shape[1])])",
     ["tests/test_resampling.py::test_joint_assets_preserve_exact_relation"]),
    (
        "correlated_removed_innovation_correlation",
        "src/quantlab/simulation/correlated_predictive.py",
        "cfg.innovation_correlation * g[:, :, 0]",
        "0.0 * g[:, :, 0]",
        ["tests/test_correlated_predictive.py::test_innovation_covariance_unit_predictor_and_null_forward_mean"],
    ),
    (
        "correlated_future_innovation_in_signal",
        "src/quantlab/simulation/correlated_predictive.py",
        "+ v[t]",
        "+ v[min(t + 1, cfg.n_periods - 1)]",
        ["tests/test_correlated_predictive.py::test_correlated_exact_reference_and_prefix",
         "tests/test_correlated_predictive.py::test_innovation_covariance_unit_predictor_and_null_forward_mean"],
    ),
    (
        "structural_break_omitted",
        "src/quantlab/simulation/structural_break.py",
        "and t >= cfg.breaks[event_index].at",
        "and t < 0 and t >= cfg.breaks[event_index].at",
        ["tests/test_structural_break.py::test_post_break_signal_rule_degradation"],
    ),
    (
        "structural_break_gradual_becomes_abrupt",
        "src/quantlab/simulation/structural_break.py",
        "weight = min(1.0, weight)",
        "weight = 1.0",
        ["tests/test_structural_break.py::test_break_independent_scalar_reference_and_prefix"],
    ),
    (
        "structural_break_one_period_early",
        "src/quantlab/simulation/structural_break.py",
        "and t >= cfg.breaks[event_index].at",
        "and t + 1 >= cfg.breaks[event_index].at",
        ["tests/test_structural_break.py::test_break_independent_scalar_reference_and_prefix"],
    ),
    (
        "regime_covariance_wrong_orientation",
        "src/quantlab/simulation/regime_market.py",
        '"ti,ji->tj"',
        '"ti,ij->tj"',
        ["tests/test_regime_market.py::test_regime_cross_asset_covariance_and_expected_durations"],
    ),
    (
        "regime_transition_ignores_current_state",
        "src/quantlab/simulation/regime_market.py",
        "p[states[t - 1]]",
        "p[0]",
        ["tests/test_regime_market.py::test_regime_transition_counts_occupancy_and_covariance"],
    ),
    (
        "regime_omits_signal_decay",
        "src/quantlab/simulation/regime_market.py",
        "cfg.signal_decay ** age[:, None]",
        "np.ones_like(age[:, None])",
        ["tests/test_regime_market.py::test_regime_decay_and_nonunique_stationarity"],
    ),
    (
        "regime_forward_filter_uses_future_emission",
        "src/quantlab/evaluation/regime_filter.py",
        "data.returns[t]",
        "data.returns[min(t + 1, len(data.returns) - 1)]",
        ["tests/test_regime_market.py::test_forward_oracle_scalar_bayes_and_prefix"],
    ),
    (
        "sv_future_driver_in_current_log_variance",
        "src/quantlab/simulation/stochastic_volatility.py",
        "cfg.leverage * g[t - 1]",
        "cfg.leverage * g[t]",
        ["tests/test_stochastic_volatility.py::test_sv_determinism_prefix_independent_reference"],
    ),
    (
        "sv_omitted_persistence",
        "src/quantlab/simulation/stochastic_volatility.py",
        "cfg.persistence * (x[t - 1] - cfg.mean_log_variance)",
        "0.0 * (x[t - 1] - cfg.mean_log_variance)",
        ["tests/test_stochastic_volatility.py::test_sv_determinism_prefix_independent_reference"],
    ),
    (
        "garch_variance_recursion_missing_alpha",
        "src/quantlab/simulation/garch_market.py",
        "cfg.alpha * eps[t - 1] ** 2",
        "0.0 * eps[t - 1] ** 2",
        ["tests/test_garch_market.py::test_garch_determinism_prefix_and_independent_scalar_recursion"],
    ),
    (
        "garch_variance_recursion_unsquared_shock",
        "src/quantlab/simulation/garch_market.py",
        "eps[t - 1] ** 2",
        "np.abs(eps[t - 1])",
        ["tests/test_garch_market.py::test_garch_determinism_prefix_and_independent_scalar_recursion"],
    ),
    (
        "research_feature_replaced_with_future_return",
        "src/quantlab/research/features.py",
        "return data.predictive_pairs(signal_index)",
        "return data.returns[1:], data.returns[1:]",
        ["tests/test_truth_and_boundary.py::test_boundary_rejects_oracle_and_copies_only_observable_fields"],
    ),
    (
        "factor_covariance_wrong_cholesky_orientation",
        "src/quantlab/simulation/factor_market.py",
        "@ np.linalg.cholesky(q).T",
        "@ np.linalg.cholesky(q)",
        ["tests/test_factor_market.py"],
    ),
    (
        "factor_hidden_predictive_signal",
        "src/quantlab/simulation/factor_market.py",
        "residual_cov = b @ q @ b.T",
        "returns[1:] += 0.1 * np.std(returns, axis=0) * signals[:-1, :, 0]\n    residual_cov = b @ q @ b.T",
        ["tests/test_factor_market.py::test_null_no_hidden_predictive_signal"],
    ),
    (
        "factor_future_signal_alignment",
        "src/quantlab/simulation/factor_market.py",
        "lagged[1:] = signals[:-1, :, 0]",
        "lagged[1:] = signals[1:, :, 0]",
        ["tests/test_factor_market.py::test_independent_exact_gaussian_reference",
         "tests/test_factor_market.py::test_planted_conditional_mean_and_variance"],
    ),
    (
        "oracle_export_reveals_latent_state",
        "src/quantlab/evaluation/oracle.py",
        "return Observations(market.returns, market.signals, times, times)",
        "return market",
        ["tests/test_truth_and_boundary.py::test_boundary_rejects_oracle_and_copies_only_observable_fields"],
    ),
    (
        "observable_contract_exposes_coefficients",
        "src/quantlab/observations.py",
        "return_available: np.ndarray",
        "planted_coefficients: object\n    return_available: np.ndarray",
        ["tests/test_truth_and_boundary.py::test_boundary_rejects_oracle_and_copies_only_observable_fields"],
    ),
    (
        "observable_timestamps_shifted",
        "src/quantlab/evaluation/oracle.py",
        "np.arange(market.n_periods)",
        "np.arange(market.n_periods)-1",
        ["tests/test_truth_and_boundary.py::test_boundary_rejects_oracle_and_copies_only_observable_fields"],
    ),
    (
        "lookahead_planted_uses_contemporaneous_signal",
        "src/quantlab/simulation/planted_signal.py",
        "lagged[0] = s_pre[:, k]\n    lagged[1:] = signals[:-1, :, k]",
        "lagged[:] = signals[:, :, k]",
        ["tests/leakage", "tests/statistical/test_planted_signal.py"],
    ),
    (
        "null_leaks_ic_0.10_on_signal_0",
        "src/quantlab/simulation/null_market.py",
        "returns = cfg.mean_return + cfg.volatility * eps",
        "returns = cfg.mean_return + cfg.volatility * eps; "
        "returns[1:] += 0.1 * cfg.volatility * signals[:-1, :, 0]",
        ["tests/statistical/test_null_market.py"],
    ),
    (
        "null_leaks_ic_0.03_on_last_signal",
        "src/quantlab/simulation/null_market.py",
        "returns = cfg.mean_return + cfg.volatility * eps",
        "returns = cfg.mean_return + cfg.volatility * eps; "
        "returns[1:] += 0.03 * cfg.volatility * signals[:-1, :, -1]",
        ["tests/statistical/test_null_market.py"],
    ),
    (
        "student_t_missing_unit_variance_scaling",
        "src/quantlab/simulation/base.py",
        "np.sqrt((df - 2.0) / df) / np.sqrt(w / df)",
        "1.0 / np.sqrt(w / df)",
        ["tests/statistical/test_null_market.py"],
    ),
    (
        "cholesky_factor_not_transposed",
        "src/quantlab/simulation/base.py",
        "z = z @ constant_correlation_cholesky(n_assets, cross_correlation).T",
        "z = z @ constant_correlation_cholesky(n_assets, cross_correlation)",
        ["tests/statistical/test_null_market.py"],
    ),
    (
        "ar1_innovation_scale_wrong",
        "src/quantlab/simulation/base.py",
        "b = np.sqrt(1.0 - phi * phi)",
        "b = 1.0",
        ["tests/statistical/test_null_market.py", "tests/unit/test_determinism.py"],
    ),
]


def main() -> int:
    work = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(tempfile.mkdtemp(prefix="qlmut_"))
    all_detected = True
    selected = [m for m in MUTANTS if m[0].startswith(os.environ.get("QUANTLAB_MUTATION_PREFIX", ""))]
    if not selected:
        raise ValueError("no matching mutants")
    for name, rel, old, new, tests in selected:
        d = work / name
        if d.exists():
            shutil.rmtree(d)
        d.mkdir(parents=True)
        for item in ("src", "tests", "configs"):
            shutil.copytree(REPO / item, d / item)
        shutil.copy(REPO / "pyproject.toml", d / "pyproject.toml")
        f = d / rel
        text = f.read_text()
        assert text.count(old) == 1, f"mutation anchor not unique/absent: {name}"
        f.write_text(text.replace(old, new))
        env = {**os.environ, "PYTHONPATH": os.pathsep.join([str(d / "src"), str(d)])}
        res = subprocess.run(
            [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", *tests],
            cwd=d,
            env=env,
            capture_output=True,
            text=True,
        )
        failed = [ln.split(" - ")[0] for ln in res.stdout.splitlines() if ln.startswith("FAILED")]
        detected = res.returncode != 0 and bool(failed)
        all_detected &= detected
        print(f"[{'DETECTED' if detected else 'SURVIVED'}] {name}: {len(failed)} failing test(s)")
        for ln in failed:
            print(f"    {ln}")
    print("ALL MUTANTS DETECTED" if all_detected else "SOME MUTANTS SURVIVED")
    return 0 if all_detected else 1


if __name__ == "__main__":
    sys.exit(main())
