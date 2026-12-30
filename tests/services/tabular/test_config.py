from pathlib import Path

import pytest
import yaml

from app.data.exceptions import ConfigError
from app.services.tabular import load_models_config
from app.settings import Settings

SHIPPED = yaml.safe_load(Settings.MODELS_CONFIG_PATH.read_text(encoding="utf-8"))


def _written(tmp_path: Path, section: str, name: str, value: object) -> Path:
    edited = {key: dict(values) for key, values in SHIPPED.items()}
    edited[section][name] = value
    path = tmp_path / "models.yaml"
    path.write_text(yaml.safe_dump(edited), encoding="utf-8")
    return path


def test_the_shipped_file_loads() -> None:
    config = load_models_config(Settings.MODELS_CONFIG_PATH)

    assert config.lightgbm.leaves == (7, 31)
    assert config.lightgbm.local_minimum_leaf == (5, 20)
    assert config.elasticnet.l1_ratios == (0.1, 0.5, 0.7, 0.9, 0.95, 0.99, 1.0)
    assert config.lightgbm_optuna_check.leaves == (4, 63)
    assert config.lightgbm_optuna_check.feature_share == (0.4, 1.0)
    assert config.lstm_optuna_check.model_dump() == {
        "trials": 50,
        "lookback": (4, 24),
        "hidden_size": (16, 128),
        "learning_rate": (0.0001, 0.1),
        "steps": (250, 2000),
    }


def test_an_unknown_name_is_refused(tmp_path: Path) -> None:
    path = _written(tmp_path, "lightgbm", "leafs", [7, 31])

    with pytest.raises(ConfigError, match="leafs"):
        load_models_config(path)


def test_an_empty_list_is_refused(tmp_path: Path) -> None:
    path = _written(tmp_path, "lightgbm", "trees", [])

    with pytest.raises(ConfigError, match=r"lightgbm\.trees"):
        load_models_config(path)


def test_a_repeated_value_is_refused(tmp_path: Path) -> None:
    path = _written(tmp_path, "lightgbm", "trees", [50, 50])

    with pytest.raises(ConfigError, match=r"(?s)lightgbm\.trees.*repeated value: 50"):
        load_models_config(path)


def test_a_range_must_rise(tmp_path: Path) -> None:
    path = _written(tmp_path, "lightgbm_optuna_check", "leaves", [63, 4])

    with pytest.raises(ConfigError, match=r"(?s)lightgbm_optuna_check\.leaves.*rise"):
        load_models_config(path)


@pytest.mark.parametrize(
    ("section", "name", "value"),
    [
        ("lightgbm", "leaves", [1]),
        ("lightgbm", "minimum_leaf", [0]),
        ("lightgbm", "local_minimum_leaf", [0]),
        ("lightgbm", "trees", [0]),
        ("lightgbm", "shrinkage", [1.5]),
        ("lightgbm", "shrinkage", [0.0]),
        ("lightgbm", "learning_rate", 0),
        ("ridge", "penalties", [-1.0]),
        ("elasticnet", "l1_ratios", [0.0]),
        ("elasticnet", "l1_ratios", [1.5]),
        ("elasticnet", "penalty_shares", [0.0]),
        ("elasticnet", "penalty_shares", [1.5]),
        ("elasticnet", "max_iterations", 0),
        ("lightgbm_optuna_check", "trials", 0),
        ("lightgbm_optuna_check", "leaves", [1, 63]),
        ("lightgbm_optuna_check", "learning_rate", [0.0, 0.2]),
        ("lightgbm_optuna_check", "minimum_leaf", [0, 100]),
        ("lightgbm_optuna_check", "feature_share", [0.0, 1.0]),
        ("lightgbm_optuna_check", "row_share", [0.4, 1.5]),
        ("lightgbm_optuna_check", "l1", [0.0, 10.0]),
        ("lightgbm_optuna_check", "l2", [0.001]),
        ("lstm", "lookbacks", [0]),
        ("lstm", "hidden_sizes", [0]),
        ("lstm", "learning_rates", [0.0]),
        ("lstm", "steps", [0]),
        ("lstm", "steps", [250, 250]),
        ("lstm_optuna_check", "trials", 0),
        ("lstm_optuna_check", "lookback", [0, 24]),
        ("lstm_optuna_check", "hidden_size", [0, 128]),
        ("lstm_optuna_check", "learning_rate", [0.0, 0.1]),
        ("lstm_optuna_check", "steps", [2000, 250]),
    ],
)
def test_a_value_that_cannot_run_is_refused(
    tmp_path: Path, section: str, name: str, value: object
) -> None:
    path = _written(tmp_path, section, name, value)

    with pytest.raises(ConfigError, match=rf"{section}\.{name}"):
        load_models_config(path)
