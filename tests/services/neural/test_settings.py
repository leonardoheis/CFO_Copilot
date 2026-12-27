import re
from itertools import product
from pathlib import Path

import pytest
import yaml

from app.data.exceptions import ConfigError
from app.domain import TARGET_VARIABLES, TargetVariable
from app.services.evaluation import ForecastTask
from app.services.features import default_arm
from app.services.neural import (
    ChosenSetting,
    FrozenSettings,
    LstmSetting,
    load_frozen_settings,
    lstm_grid,
    save_frozen_settings,
)
from app.services.tabular import load_models_config
from app.settings import Settings

GRID = lstm_grid(load_models_config(Settings.MODELS_CONFIG_PATH).lstm)
SMALL = LstmSetting(lookback=8, hidden_size=32, learning_rate=0.001, steps=250)
LARGE = LstmSetting(lookback=16, hidden_size=128, learning_rate=0.01, steps=1000)


@pytest.fixture
def frozen() -> FrozenSettings:
    return FrozenSettings(
        git_commit="0123456789abcdef0123456789abcdef01234567",
        data_freeze="thesis-0123456789ab",
        chosen=tuple(
            ChosenSetting(
                variable=variable,
                horizon=horizon,
                setting=LARGE
                if (variable, horizon) == (TargetVariable.EBITDA, 3)
                else SMALL,
                mae=0.05,
            )
            for variable, horizon in product(TARGET_VARIABLES, (1, 2, 3, 4))
        ),
    )


@pytest.fixture
def path(tmp_path: Path) -> Path:
    return tmp_path / "lstm_settings.yaml"


def test_the_shipped_grid_has_24_settings() -> None:
    config = load_models_config(Settings.MODELS_CONFIG_PATH).lstm

    grid = lstm_grid(config)

    assert config.model_dump() == {
        "lookbacks": (8, 16),
        "hidden_sizes": (32, 128),
        "learning_rates": (0.001, 0.01),
        "steps": (250, 500, 1000),
    }
    assert {SMALL, LARGE} <= set(grid)
    assert len(grid) == len(set(grid)) == 2 * 2 * 2 * 3


def test_frozen_settings_survive_a_round_trip(
    frozen: FrozenSettings, path: Path
) -> None:
    save_frozen_settings(frozen, path)

    loaded = load_frozen_settings(path, grid=GRID)

    assert loaded == frozen


def test_each_target_and_horizon_gets_its_own_setting(frozen: FrozenSettings) -> None:
    ebitda = ForecastTask(
        variable=TargetVariable.EBITDA,
        arm=default_arm(TargetVariable.EBITDA),
        horizon=3,
    )
    revenue = ForecastTask(
        variable=TargetVariable.REVENUE,
        arm=default_arm(TargetVariable.REVENUE),
        horizon=3,
    )

    settings = (frozen.setting_for(ebitda), frozen.setting_for(revenue))

    assert settings == (LARGE, SMALL)


@pytest.mark.parametrize("repeated", [False, True])
def test_incomplete_settings_are_refused(
    frozen: FrozenSettings, path: Path, *, repeated: bool
) -> None:
    content = frozen.model_dump(mode="json")
    removed = content["chosen"].pop()
    if repeated:
        content["chosen"] += [removed, removed]
    path.write_text(yaml.safe_dump(content), encoding="utf-8")

    with pytest.raises(ConfigError, match=r"free_cash_flow_usd_m h=4"):
        load_frozen_settings(path, grid=GRID)


def test_a_setting_outside_the_grid_is_refused(
    frozen: FrozenSettings, path: Path
) -> None:
    content = frozen.model_dump(mode="json")
    content["chosen"][0]["setting"]["steps"] = 300
    path.write_text(yaml.safe_dump(content), encoding="utf-8")

    with pytest.raises(ConfigError, match=r"revenue_usd_m h=1.*steps=300"):
        load_frozen_settings(path, grid=GRID)


def test_missing_settings_say_how_to_make_them(path: Path) -> None:
    with pytest.raises(ConfigError, match=rf"{re.escape(str(path))}.*05_neural_models"):
        load_frozen_settings(path, grid=GRID)
