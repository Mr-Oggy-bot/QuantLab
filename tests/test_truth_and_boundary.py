"""Independent information-set identities and forbidden-input mutations."""

import ast
from dataclasses import fields

import numpy as np
import pytest

from quantlab.evaluation.oracle import export_observations
from quantlab.evaluation.truth import Category, Status, Truth, planted_truth
from quantlab.observations import Observations
from quantlab.research.features import feature_target
from quantlab.simulation import generate
from tests.conftest import REPO_ROOT, planted_cfg


def test_information_relative_labels():
    assert planted_truth(0.2, 0.9, "return_lag").holds
    assert not planted_truth(0.2, 0, "return_lag").holds
    assert not planted_truth(
        0.2, 0.9, "return_lag", Category.INCREMENTAL, ("planted_signal",)
    ).holds
    assert planted_truth(0.2, 0.9, "planted_signal", Category.INCREMENTAL, ("return_lag",)).holds
    assert planted_truth(0.2, 0.9, "linear_signal_rule", Category.GROSS).holds
    assert planted_truth(0.2, 0.9, "linear_signal_rule", Category.NET).holds is None
    assert planted_truth(0.2, 0.9, "arbitrary_rule").status == Status.UNRESOLVED
    with pytest.raises(ValueError, match="binary"):
        Truth("x", Category.MARGINAL, (), (), Status.UNRESOLVED, False, "unknown")


def test_independent_gaussian_projection_calculation():
    # Independent stationary bivariate construction, not the production generator.
    n = 200_000
    rho = 0.4
    phi = 0.8
    rng = np.random.default_rng(317)
    xprev, u, e0, e1 = rng.normal(size=(4, n))
    x = phi * xprev + np.sqrt(1 - phi * phi) * u
    y0 = rho * xprev + np.sqrt(1 - rho * rho) * e0
    y1 = rho * x + np.sqrt(1 - rho * rho) * e1
    slope = np.cov(y0, y1)[0, 1] / np.var(y0, ddof=1)
    # 7/sqrt(n) bounds the marginal slope noise conservatively for unit variables.
    assert abs(slope - rho * rho * phi) < 7 / np.sqrt(n)
    residual = y1 - rho * rho * phi * y0
    assert abs(np.var(residual) - (1 - rho**4 * phi**2)) < 7 * np.sqrt(2 / n)
    beta = np.linalg.lstsq(np.column_stack([np.ones(n), x, y0]), y1, rcond=None)[0]
    assert abs(beta[1] - rho) < 7 / np.sqrt(n * (1 - rho * rho * phi * phi))
    assert abs(beta[2]) < 7 / np.sqrt(n * (1 - rho * rho * phi * phi))


def test_boundary_rejects_oracle_and_copies_only_observable_fields():
    market = generate(planted_cfg(), 12)
    with pytest.raises(TypeError, match="observable"):
        feature_target(market, 0)
    data = export_observations(market)
    assert {f.name for f in fields(data)} == {
        "returns",
        "signals",
        "return_available",
        "signal_available",
    }
    assert not hasattr(data, "ground_truth") and not hasattr(data, "oracle_state")
    assert not np.shares_memory(data.signals, market.signals)
    with pytest.raises(ValueError):
        data.signals.setflags(write=True)
    x, y = feature_target(data, 0)
    np.testing.assert_array_equal(x, market.signals[:-1, :, 0])
    np.testing.assert_array_equal(y, market.returns[1:])


@pytest.mark.parametrize("forbidden", ["latent_regimes", "planted_coefficients", "breakpoints"])
def test_forbidden_metadata_mutations(forbidden):
    a = np.zeros((10, 1))
    s = np.zeros((10, 1, 1))
    t = np.arange(10)
    with pytest.raises(TypeError):
        Observations(a, s, t, t, **{forbidden: np.ones(10)})


def test_timestamp_mutation():
    with pytest.raises(ValueError, match="availability"):
        Observations(np.zeros((10, 1)), np.zeros((10, 1, 1)), np.arange(10) - 1, np.arange(10))


def test_research_imports_no_oracle_modules():
    for path in (REPO_ROOT / "src/quantlab/research").glob("*.py"):
        for node in ast.walk(ast.parse(path.read_text())):
            if isinstance(node, ast.ImportFrom):
                assert not any(
                    x in (node.module or "")
                    for x in ("evaluation", "simulation", "reproducibility")
                )
            if isinstance(node, ast.Import):
                assert not any(
                    any(x in a.name for x in ("evaluation", "simulation", "reproducibility"))
                    for a in node.names
                )
