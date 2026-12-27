from collections import Counter
from itertools import product
from pathlib import Path
from typing import Self

import yaml
from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.data.exceptions import ConfigError
from app.domain import TARGET_VARIABLES, TargetVariable
from app.services.evaluation import ForecastTask
from app.services.features.transforms import MAX_HORIZON
from app.services.tabular import LstmConfig


class LstmSetting(BaseModel):
    """One combination of the values spec NB05, R5 chooses between."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    lookback: int
    hidden_size: int
    learning_rate: float
    steps: int


class ChosenSetting(BaseModel):
    """The setting with the lowest MAE for one target and horizon."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    variable: TargetVariable
    horizon: int
    setting: LstmSetting
    mae: float


class FrozenSettings(BaseModel):
    """Every target and horizon's setting, chosen once on targets before 2016."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    git_commit: str = Field(pattern=r"^[0-9a-f]{40}$")
    data_freeze: str
    chosen: tuple[ChosenSetting, ...]

    @model_validator(mode="after")
    def _one_setting_per_target_and_horizon(self) -> Self:
        times_chosen = Counter((one.variable, one.horizon) for one in self.chosen)
        expected = Counter(product(TARGET_VARIABLES, range(1, MAX_HORIZON + 1)))
        missing = expected - times_chosen
        repeated_or_unexpected = times_chosen - expected
        if missing or repeated_or_unexpected:
            listed = ", ".join(
                f"{variable} h={horizon}"
                for variable, horizon in (*missing, *repeated_or_unexpected)
            )
            message = f"needs exactly one setting for each of: {listed}"
            raise ValueError(message)
        return self

    def setting_for(self, task: ForecastTask) -> LstmSetting:
        """Look up the setting chosen for a task's target and horizon.

        Returns:
            The frozen setting.
        """
        return next(
            one.setting
            for one in self.chosen
            if (one.variable, one.horizon) == (task.variable, task.horizon)
        )

    def refuse_settings_outside(self, grid: tuple[LstmSetting, ...]) -> None:
        """Check that every chosen setting is one the grid offers.

        Raises:
            ValueError: If a setting is not in the grid.
        """
        outside = [one for one in self.chosen if one.setting not in grid]
        if outside:
            listed = "; ".join(
                f"{one.variable} h={one.horizon} ({one.setting})" for one in outside
            )
            message = f"outside the grid: {listed}"
            raise ValueError(message)


def lstm_grid(config: LstmConfig) -> tuple[LstmSetting, ...]:
    """Combine every value of the grid with every other.

    Returns:
        One setting per combination.
    """
    return tuple(
        LstmSetting(
            lookback=lookback,
            hidden_size=hidden_size,
            learning_rate=learning_rate,
            steps=steps,
        )
        for lookback, hidden_size, learning_rate, steps in product(
            config.lookbacks, config.hidden_sizes, config.learning_rates, config.steps
        )
    )


def save_frozen_settings(frozen: FrozenSettings, path: Path) -> None:
    """Write the chosen settings, to be committed before the full run."""
    content = yaml.safe_dump(frozen.model_dump(mode="json"), sort_keys=False)
    path.write_text(content, encoding="utf-8", newline="\n")


def load_frozen_settings(
    path: Path, *, grid: tuple[LstmSetting, ...]
) -> FrozenSettings:
    """Load the chosen settings and check that the full run can use them.

    Returns:
        The frozen settings.

    Raises:
        ConfigError: If the file is missing, incomplete or outside the grid.
    """
    try:
        frozen = FrozenSettings.model_validate(
            yaml.safe_load(path.read_text(encoding="utf-8"))
        )
        frozen.refuse_settings_outside(grid)
    except FileNotFoundError as error:
        message = (
            f"No LSTM settings at {path}: choose them in 05_neural_models.ipynb, "
            "then commit the file"
        )
        raise ConfigError(message) from error
    except (OSError, ValueError, yaml.YAMLError) as error:
        message = f"Invalid LSTM settings {path}: {error}"
        raise ConfigError(message) from error
    return frozen
