"""Independent closed forms and adversarial inputs for provisional M4."""

from datetime import date as calendar_date
from math import exp, log, sqrt

import numpy as np
import pytest
from hypothesis import given
from hypothesis import strategies as st
from scipy.stats import spearmanr

from quantlab.data.features import FeatureCompiler, Input
from quantlab.data.temporal import TemporalIndex, Unavailable
from quantlab.observations import Observations
from quantlab.research.alpha import (
    TemporalPredictor,
    conditional_information,
    cross_sectional_momentum,
    incremental_predictability,
    information_coefficients,
    return_signal,
    signal_decay,
    synthetic_momentum,
    temporal_predictability,
)
from quantlab.research.fixed_income import (
    CashFlows,
    DiscountCurve,
    act_365f,
    bond_analytics,
    fit_nelson_siegel,
    yield_to_maturity,
)
from quantlab.research.portfolio import (
    equal_weight,
    mean_variance,
    minimum_variance,
    risk_parity,
    shrink_covariance,
    volatility_target,
)
from quantlab.research.volatility import (
    diebold_mariano,
    forecast_variances,
    variance_diagnostics,
    variance_path,
)
from tests.test_m2_temporal import date, label, macro, member


def observations(returns, *signals):
    data = np.asarray(returns, dtype=float)[:, None]
    x = np.column_stack(signals) if signals else np.arange(len(returns))[:, None]
    t = np.arange(len(data))
    return Observations(data, x[:, None, :], t, t)


def test_alpha_temporal_ranking_and_witness():
    records = [
        label(1, 0.1),
        label(2, 0.3),
        label(3, 0.9),
        label(1, 0.05).model_copy(update={"series": "B"}),
        label(2, 0.04).model_copy(update={"series": "B"}),
        member("A", 0, 0, 0, True),
        member("B", 0, 0, 0, True),
        member("B", 2, 3, 2, False),
    ]
    idx = TemporalIndex(records)
    decision = date(2)
    assert return_signal(idx, decision, "A", 2).value == pytest.approx(0.43)
    assert return_signal(idx, decision, "A", 2, mean_reversion=True).value == pytest.approx(-0.43)
    assert return_signal(idx, decision, "A", 2, risk_adjusted=True).value == pytest.approx(4.3)
    result = cross_sectional_momentum(idx, decision, "example", 2, risk_adjusted=True)
    assert {k: item.value for k, item in result.items()} == {"A": 0.0, "B": 1.0}
    assert all(item.available == decision for item in result.values())
    with pytest.raises(Unavailable):
        cross_sectional_momentum(idx, date(3), "example", 2)


def test_alpha_cross_section_rejects_stale_row():
    from quantlab.data.features import Freshness

    a = label(2, 0.2)
    b = label(1, 0.1).model_copy(update={"series": "B"})
    index = TemporalIndex([a, b, member("A", 0, 0, 0, True), member("B", 0, 0, 0, True)])
    with pytest.raises(Unavailable, match="freshness"):
        cross_sectional_momentum(index, date(2), "example", 1)
    with pytest.raises(Unavailable, match="matched reference"):
        cross_sectional_momentum(index, date(2), "example", 1, freshness=Freshness("carry"))


def test_information_coefficients_and_horizon_alignment():
    x = np.array([1, 3, 2, 3, 0, 4, 1, 2, 3])
    y = np.r_[99, 2 * x[:-1]]
    data = observations(y, x)
    scores = signal_decay(data, 0, 0, (1, 2))
    assert scores[1].count == scores[2].count == 7
    assert scores[1].pearson == pytest.approx(1.0)
    assert scores[2].pearson == pytest.approx(np.corrcoef(x[:7], y[2:])[0, 1])
    ic = information_coefficients(x[:-1], y[1:][::-1])
    assert ic.spearman == pytest.approx(spearmanr(x[:-1], y[1:][::-1]).statistic)
    assert information_coefficients(np.ones(3), [1, 2, 3]).pearson is None
    np.testing.assert_allclose(
        synthetic_momentum(data, 2).ravel(), [sum(y[i : i + 2]) for i in range(7)]
    )


def test_regression_excludes_future_targets_from_fit():
    signal = np.arange(18, dtype=float) ** 2 % 7
    control = np.arange(18, dtype=float) % 4
    returns = np.r_[12, 1 + 2 * signal[:-1] + 3 * control[:-1]]
    data = observations(returns, signal, control)
    result = incremental_predictability(data, 0, asset=0, controls=(1,), fit_cutoff=9)
    tamper = returns.copy()
    tamper[10:] += 9999
    changed = incremental_predictability(
        observations(tamper, signal, control), 0, asset=0, controls=(1,), fit_cutoff=9
    )
    assert result.fit_count == 9
    assert result.origin[0] == 9
    np.testing.assert_allclose(result.coefficients, [1, 3, 2], rtol=0, atol=1e-12)
    np.testing.assert_array_equal(result.coefficients, changed.coefficients)
    np.testing.assert_array_equal(result.augmented_forecast, changed.augmented_forecast)
    assert result.augmented_mse < 1e-25 < result.baseline_mse
    assert (
        sum(s.count for s in conditional_information(data, 0, 1, asset=0, cutpoints=(2.0,))) == 17
    )
    with pytest.raises(ValueError, match="rank deficient"):
        incremental_predictability(
            observations(returns, signal, signal), 0, asset=0, controls=(1,), fit_cutoff=9
        )


def test_variance_recurrence_asymmetry_and_positivity():
    past = [0.4, -0.4, 0.0]
    expected = [0.2]
    for residual in past:
        expected.append(
            0.01
            + 0.2 * residual**2
            + (0.1 * residual**2 if residual < 0 else 0)
            + 0.6 * expected[-1]
        )
    assert variance_path("gjr", past, (0.01, 0.2, 0.1, 0.6), 0.2) == pytest.approx(expected)
    with pytest.raises(ValueError, match="positivity"):
        variance_path("gjr", past, (0.01, 0.2, -0.3, 0.6), 0.2)
    with pytest.raises(ValueError, match="positivity"):
        variance_path("garch", past, (-0.01, 0.2, 0.6), 0.2)


def test_witnessed_temporal_factor_regression_respects_delayed_labels():
    features = [macro(day, day, (day**2) % 7, series="candidate") for day in range(12)]
    controls = [macro(day, day, day % 4, series="factor") for day in range(12)]
    index = TemporalIndex([*features, *controls])
    compiler = FeatureCompiler(index)
    rows = []
    for day, (x, factor) in enumerate(zip(features, controls, strict=True)):
        signal = compiler.evaluate(Input("macro"), date(day), "candidate")
        control = compiler.evaluate(Input("macro"), date(day), "factor")
        target = label(
            day + 1, 0.01 + 0.02 * x.value + 0.03 * factor.value, delay=3 if day == 4 else 0
        )
        rows.append(TemporalPredictor(signal, (control,), target))
    result = temporal_predictability(tuple(rows), date(7))
    assert result.fit_count == 6
    np.testing.assert_allclose(result.coefficients, [0.01, 0.03, 0.02], rtol=0, atol=1e-12)
    assert result.augmented_mse < 1e-25
    future_control = (rows[1].controls[0],)
    wrong = TemporalPredictor(rows[0].signal, future_control, rows[0].label)
    with pytest.raises(Unavailable, match="matched decision"):
        temporal_predictability((wrong, *rows[1:]), date(7))


def test_forecasts_have_common_origins_and_survive_future_amendment():
    x = np.sin(np.arange(168) * 0.91) * 0.03 + np.cos(np.arange(168) * 0.11) * 0.015
    frozen = 100
    models = ("historical", "ewma", "har", "ridge", "garch", "gjr", "egarch")
    result = forecast_variances(observations(x), asset=0, fit_cutoff=frozen, models=models)
    changed = x.copy()
    changed[120:] *= 1.4
    revised = forecast_variances(observations(changed), asset=0, fit_cutoff=frozen, models=models)
    for key, row in result.items():
        assert row.failure is None, (key, row.failure)
        assert row.origins[0] == frozen
        assert row.target_times[0] == frozen + 1
        assert row.proxy[0] == pytest.approx(x[frozen + 1] ** 2)
        assert np.array_equal(row.target_times, result["historical"].target_times)
        assert (row.forecast > 0).all()
        np.testing.assert_array_equal(
            row.forecast[row.origins < 120], revised[key].forecast[row.origins < 120]
        )
    assert result["historical"].forecast[0] == pytest.approx(sum(x[79:101] ** 2) / 22)


def test_variance_losses_calibration_and_bartlett_oracle():
    q, h = [0.0, 2.0, 4.0], [1.0, 2.0, 3.0]
    diag = variance_diagnostics(q, h)
    assert diag["qlike"] == pytest.approx((log(2) + 1 + log(3) + 4 / 3) / 3)
    assert diag["mse"] == diag["mae"] == pytest.approx(2 / 3)
    assert diag["bias"] == 0
    assert diag["calibration_slope"] == 2
    comparison = diebold_mariano([2, 4, 5, 6], [1, 2, 4, 4], bandwidth=1)
    # d=(1,2,1,2), gamma(0)=1/4, gamma(1)=-3/16 for divisor n.
    assert comparison.long_run_variance == 1 / 16
    assert comparison.statistic == 12
    assert diebold_mariano([1, 1, 1], [0, 0, 0], bandwidth=0).pvalue is None


def test_bond_closed_form_and_derivatives():
    bond = CashFlows.bullet(100, 0.05, 12, 2)
    y = 0.039
    a = bond_analytics(bond, y)
    factor = (1 + y / 2) ** -12
    reference = 2.5 * (1 - factor) / (y / 2) + 100 * factor
    assert a.price == pytest.approx(reference, rel=0, abs=1e-10)
    assert bond_analytics(bond, 0.05).price == pytest.approx(100, rel=0, abs=1e-10)
    assert yield_to_maturity(bond, a.price) == pytest.approx(y, rel=0, abs=1e-10)

    def scalar(rate):
        return sum(
            c / (1 + rate / 2) ** (2 * t) for c, t in zip(bond.amounts, bond.times, strict=True)
        )

    e = 1e-4
    p0, p1, p2 = scalar(y), scalar(y + e), scalar(y - e)
    first = (p1 - p2) / (2 * e)
    second = (p1 + p2 - 2 * p0) / (e * e)
    assert -a.modified * a.price == pytest.approx(first, rel=1e-6)
    assert a.convexity * a.price == pytest.approx(second, rel=1e-6)
    assert a.dv01 == pytest.approx(-first * 1e-4, rel=1e-6)
    assert act_365f(calendar_date(2020, 1, 1), calendar_date(2021, 1, 1)) == 366 / 365


@given(st.floats(min_value=-0.1, max_value=0.4, allow_nan=False), st.integers(1, 60))
def test_zero_coupon_price_and_yield_invert(y, periods):
    bond = CashFlows.bullet(100, 0, periods, 2)
    a = bond_analytics(bond, y)
    expected = 100 / (1 + y / 2) ** periods
    assert a.price == pytest.approx(expected, rel=0, abs=1e-10)
    assert a.macaulay == periods / 2
    assert yield_to_maturity(bond, a.price) == pytest.approx(y, rel=0, abs=1e-10)


def test_spot_forward_and_curve_shocks():
    curve = DiscountCurve((1.0, 2.0), (0.02, 0.04))
    assert curve.discount(0) == 1.0
    assert curve.discount(1.5) == pytest.approx(exp(-0.05))
    assert curve.spot(1) == 0.02
    assert curve.forward(1, 2) == pytest.approx(0.06)
    bond = CashFlows.bullet(100, 0.04, 2, 1)
    assert curve.shocked(0.01).value(bond) < curve.value(bond)
    shifted = curve.shocked((0.01, -0.02))
    assert shifted.value(bond) == pytest.approx(4 * exp(-0.03) + 104 * exp(-0.04))
    with pytest.raises(ValueError, match="outside"):
        curve.discount(2.5)


def test_nelson_siegel_recovers_independent_spots():
    t = np.array([0.25, 0.5, 1.0, 2.0, 3.0, 5.0, 7.0, 10.0, 20.0, 30.0])
    beta, decay = (0.04, -0.025, 0.018), 1.6

    def spot(n):
        x = n / decay
        first = (1 - exp(-x)) / x
        return beta[0] + beta[1] * first + beta[2] * (first - exp(-x))

    fit = fit_nelson_siegel(t, list(map(spot, t)))
    assert fit.decay == pytest.approx(decay, rel=0, abs=1e-6)
    assert fit.beta == pytest.approx(beta, rel=0, abs=1e-8)
    assert fit.rmse < 1e-10
    assert fit.predict([0.0])[0] == pytest.approx(beta[0] + beta[1])
    with pytest.raises(ValueError, match="flat curve"):
        fit_nelson_siegel(t, np.full(t.shape, 0.03))


@given(st.lists(st.floats(min_value=0.2, max_value=3.0, allow_nan=False), min_size=2, max_size=6))
def test_minimum_variance_diagonal_matches_analytic_solution(variances):
    matrix = np.diag(variances)
    result = minimum_variance(matrix)
    expected = [1 / value / sum(1 / v for v in variances) for value in variances]
    assert result.weights == pytest.approx(expected, rel=0, abs=2e-6)
    assert result.budget_residual < 1e-9


def test_mean_variance_and_explicit_constraints():
    cov = np.array([[0.2, 0.03], [0.03, 0.1]])
    mu = np.array([0.07, 0.04])
    system = np.block([[3 * cov, np.ones((2, 1))], [np.ones((1, 2)), np.zeros((1, 1))]])
    expected = np.linalg.solve(system, [*mu, 1])[:2]
    assert mean_variance(cov, mu, 3).weights == pytest.approx(expected, abs=1e-8)
    assert minimum_variance(cov, lower=(0.6, 0.0)).weights == pytest.approx([0.6, 0.4], abs=1e-8)
    with pytest.raises(ValueError, match="feasibility"):
        equal_weight(cov, upper=(0.4, 0.8))
    with pytest.raises(ValueError, match="infeasible"):
        minimum_variance(cov, upper=0.4)
    with pytest.raises(ValueError, match="semidefinite"):
        minimum_variance([[1, 2], [2, 1]])


def test_shrinkage_risk_budgets_and_volatility_target():
    values = np.array([[1.0, 0.0], [0.0, 1.0], [-1.0, -1.0]])
    sample = np.cov(values, rowvar=False)
    assert shrink_covariance(values, 0.5) == pytest.approx((sample + np.diag(np.diag(sample))) / 2)
    cov = [[1.0, 0.0], [0.0, 4.0]]
    parity = risk_parity(cov, budgets=(0.8, 0.2))
    analytic = np.array([sqrt(0.8), sqrt(0.2) / 2])
    assert parity.weights == pytest.approx(analytic / analytic.sum(), abs=1e-9)
    scaled = volatility_target(cov, parity.weights, 0.5)
    assert sqrt(scaled.variance) == pytest.approx(0.5)
    assert scaled.cash + scaled.weights.sum() == pytest.approx(1.0)
    assert volatility_target(cov, parity.weights, 10, max_gross=0.5).cash == 0.5
    with pytest.raises(ValueError, match="feasibility"):
        risk_parity(cov, budgets=(0.8, 0.2), upper=(0.7, 1.0))
