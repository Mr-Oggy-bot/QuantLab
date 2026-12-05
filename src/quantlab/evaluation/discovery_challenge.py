"""Scorer-side data generating mechanisms for the registered synthetic M5 challenge."""

from dataclasses import dataclass

import numpy as np

from quantlab.observations import Observations, immutable_array

CASES = (
    "interaction",
    "nonlinear",
    "redundant",
    "persistent",
    "regime",
    "null",
    "unstable",
    "unsupported",
)


@dataclass(frozen=True, slots=True)
class ChallengePath:
    observations: Observations
    oracle_driver: np.ndarray
    coefficient: float
    innovation: np.ndarray


def generate_challenge(case: str, seed: int, role: int, periods: int, assets: int) -> ChallengePath:
    if (
        case not in CASES
        or role not in (0, 1)
        or not 16 <= periods <= 1_000
        or not 2 <= assets <= 32
    ):
        raise ValueError("unregistered challenge dimensions")
    rng = np.random.default_rng(np.random.SeedSequence([seed, CASES.index(case), role]))
    shape = (periods, assets)
    offered = rng.standard_normal((*shape, 5))
    x, z = offered[:, :, 0].copy(), offered[:, :, 1].copy()
    amplitude = 0.55
    if case == "interaction":
        driver = x * z
    elif case == "nonlinear":
        driver = (x * x - 1.0) / np.sqrt(2.0)
    elif case == "redundant":
        driver = rng.standard_normal(shape)
        for column in (0, 1, 2):
            offered[:, :, column] = driver + 0.30 * offered[:, :, column]
    elif case == "persistent":
        phi = 0.85
        for t in range(1, periods):
            x[t] = phi * x[t - 1] + np.sqrt(1 - phi * phi) * x[t]
        offered[:, :, 0] = x
        driver = np.vstack((np.zeros((4, assets)), x[:-4]))
    elif case == "regime":
        sign = np.cumprod(np.where(rng.random(shape) < 0.08, -1.0, 1.0), axis=0)
        offered[:, :, 1] = sign + 0.55 * z
        driver = x * sign
    elif case == "unstable":
        driver = (x * x - 1.0) / np.sqrt(2.0)
        amplitude = 0.15 if role == 0 else -0.15
    elif case == "unsupported":
        # A finite piecewise-algebraic expression cannot represent this sine exactly.
        driver = np.sin(8 * x)
    else:
        driver = rng.standard_normal(shape)
        amplitude = 0.0
    binding_rng = np.random.default_rng(np.random.SeedSequence([seed, CASES.index(case), 2]))
    offered = offered[:, :, binding_rng.permutation(offered.shape[-1])]
    innovation = rng.standard_normal(shape)
    y = innovation.copy()
    # DGP construction: events at t affect the return ending at t+1.
    y[1:] += amplitude * driver[:-1]
    origins = np.arange(periods)
    return ChallengePath(
        Observations(y, offered, origins, origins),
        immutable_array(driver),
        amplitude,
        immutable_array(innovation),
    )
