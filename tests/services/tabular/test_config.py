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
    ],
)
def test_a_value_that_cannot_run_is_refused(
    tmp_path: Path, section: str, name: str, value: object
) -> None:
    path = _written(tmp_path, section, name, value)

    with pytest.raises(ConfigError, match=rf"{section}\.{name}"):
        load_models_config(path)
