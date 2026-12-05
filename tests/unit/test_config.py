import pytest
from pydantic import ValidationError

from quantlab.reproducibility.config import ExperimentConfig, load_config
from tests.conftest import REPO_ROOT, null_cfg, planted_cfg


def _exp(**kw):
    base = dict(
        name="x",
        description="d",
        seed=1,
        market=dict(
            generator="null_market", n_periods=100, n_assets=2, n_signals=2, volatility=0.01
        ),
    )
    base.update(kw)
    return ExperimentConfig.model_validate(base)


def test_unknown_keys_rejected():
    with pytest.raises(ValidationError):
        _exp(
            market=dict(
                generator="null_market",
                n_periods=100,
                n_assets=2,
                n_signals=2,
                volatility=0.01,
                volatilty=0.02,
            )
        )


@pytest.mark.parametrize(
    "bad",
    [
        dict(cross_correlation=1.0),
        dict(cross_correlation=-0.1),
        dict(signal_persistence=1.0),
        dict(volatility=0.0),
        dict(innovation="student_t"),  # df missing
        dict(innovation="student_t", student_t_df=4.0),  # kurtosis infinite
        dict(student_t_df=5.0),  # df given for gaussian
        dict(n_periods=5),
    ],
)
def test_invalid_market_parameters_rejected(bad):
    with pytest.raises(ValidationError):
        null_cfg(**bad)


def test_planted_index_must_exist():
    with pytest.raises(ValidationError):
        planted_cfg(n_signals=3, planted_signal_index=3)
    with pytest.raises(ValidationError):
        planted_cfg(signal_ic=1.0)


def test_memory_guard():
    with pytest.raises(ValidationError):
        null_cfg(n_periods=1_000_000, n_assets=1000, n_signals=1)


def test_only_synthetic_partition_allowed_in_m0():
    with pytest.raises(ValidationError):
        _exp(data_partition="sealed_final")


def test_config_is_frozen():
    c = _exp()
    with pytest.raises(ValidationError):
        c.seed = 2  # type: ignore[misc]


def test_config_hash_is_stable_and_sensitive():
    a, b = _exp(), _exp()
    assert a.sha256() == b.sha256()
    assert _exp(seed=2).sha256() != a.sha256()
    # Round trip through JSON preserves the hash.
    assert ExperimentConfig.model_validate(a.model_dump(mode="json")).sha256() == a.sha256()


@pytest.mark.parametrize("path", sorted((REPO_ROOT / "configs").glob("*.toml")))
def test_shipped_configs_parse(path):
    cfg = load_config(path)
    assert cfg.name == path.stem
