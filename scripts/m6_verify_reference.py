"""Compare the production kernels with a separately checked-out calibration oracle."""

import numpy as np
from calibration_lab.oracles import multiple_testing, resampling

from quantlab.falsification.testing import Adjustment, _standard_error, adjust_pvalues, romano_wolf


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
        differences = rng.normal(size=(67, size))
        lag = 4
        np.testing.assert_allclose(
            _standard_error(differences, lag),
            [resampling.newey_west_se(differences[:, j], lag) for j in range(size)],
            rtol=2e-14,
        )
    print(
        f"INDEPENDENT REFERENCE MATCH: {compared} probability vectors and finite maxT matrices; 20 HAC panels"
    )


if __name__ == "__main__":
    main()
