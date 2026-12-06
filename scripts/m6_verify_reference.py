"""Compare the production kernels with a separately checked-out calibration oracle."""

import numpy as np
from calibration_lab.oracles import multiple_testing, resampling

from quantlab.falsification.calibration import (
    Adjustment,
    BootstrapPlan,
    CalibrationCandidate,
    CalibrationFamily,
    Dependence,
    EvaluationObservations,
    Resampling,
    Studentization,
    TestPlan,
    adjust_pvalues,
    evaluate_calibration,
    romano_wolf,
)


def main():
    rng = np.random.default_rng(602031)
    methods = {
        Adjustment.BONFERRONI: multiple_testing.bonferroni_adjusted,
        Adjustment.HOLM: multiple_testing.holm_adjusted,
        Adjustment.BH: multiple_testing.bh_adjusted,
        Adjustment.BY: multiple_testing.by_adjusted,
    }
    compared = 0
    for size in range(1, 21):
        for _ in range(24):
            p = rng.integers(0, 101, size) / 100
            for method, reference in methods.items():
                np.testing.assert_allclose(adjust_pvalues(p, method), reference(p), rtol=2e-14)
            observed = rng.integers(-4, 5, size)
            draws = rng.integers(-5, 6, (39, size))
            np.testing.assert_array_equal(
                romano_wolf(observed, draws).adjusted,
                resampling.romano_wolf_adjusted(observed, draws),
            )
            compared += 1
        compare_public(rng, size)
    print(
        f"INDEPENDENT REFERENCE MATCH: {compared} probability vectors and finite maxT matrices; "
        "20 public-API panels with matched joint draws for per-draw HAC and experimental iid"
    )


def compare_public(rng, size):
    n, b, lag, block = 67, 43, 4, 8
    differences = rng.normal(size=(n, size))
    indices = resampling.stationary_bootstrap_indices(n, block, b, rng)
    family = CalibrationFamily(
        tuple(CalibrationCandidate(f"candidate-{j}", 1) for j in range(size)),
        "paired arithmetic fixture",
        "zero difference",
        "mean of engineered scores",
    )
    observations = EvaluationObservations(family.identity, tuple(range(n)), differences)
    for method in (Studentization.PER_DRAW_HAC, Studentization.PER_DRAW_IID_EXPERIMENTAL):
        plan = TestPlan(
            Adjustment.ROMANO_WOLF,
            Dependence.STATIONARY_WEAK,
            0.05,
            "fixed engineering input",
            family.estimand,
            bootstrap=BootstrapPlan(Resampling.STATIONARY, 17, b, block, lag, method),
        )
        actual = evaluate_calibration(
            family, observations, plan, seed_roots=(16,), indices=indices, retain_bootstrap=True
        )
        if method == Studentization.PER_DRAW_HAC:
            mean = differences.mean(axis=0)
            se = np.array([resampling.newey_west_se(column, lag) for column in differences.T])
            observed = mean / se
            draws = np.array(
                [
                    (sample.mean(axis=0) - mean)
                    / [resampling.newey_west_se(column, lag) for column in sample.T]
                    for sample in differences[indices]
                ]
            )
        else:
            ref = resampling.bootstrap_statistics(differences, indices, studentize="iid")
            observed, draws, se = ref.t, ref.tstar, ref.se
        np.testing.assert_allclose(
            [item.statistic for item in actual.statistical.outcomes], observed, atol=1e-12, rtol=0
        )
        np.testing.assert_allclose(
            [item.standard_error for item in actual.statistical.outcomes], se, atol=1e-12, rtol=0
        )
        np.testing.assert_allclose(actual.bootstrap_statistics, draws, atol=1e-12, rtol=0)
        np.testing.assert_array_equal(
            [item.marginal_p for item in actual.statistical.outcomes],
            resampling.marginal_pvalues(observed, draws),
        )
        np.testing.assert_array_equal(
            [item.adjusted_p for item in actual.statistical.outcomes],
            resampling.romano_wolf_adjusted(observed, draws),
        )
        np.testing.assert_array_equal(
            actual.single_step_p, resampling.maxt_single_step_pvalues(observed, draws)
        )


if __name__ == "__main__":
    main()
