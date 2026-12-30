from pathlib import Path
from typing import Annotated

import yaml
from pydantic import AfterValidator, BaseModel, ConfigDict, Field

from app.data.exceptions import ConfigError


def _without_repeats[T](values: tuple[T, ...]) -> tuple[T, ...]:
    repeated = sorted({str(value) for value in values if values.count(value) > 1})
    if repeated:
        listed = ", ".join(repeated)
        message = f"repeated value: {listed}"
        raise ValueError(message)
    return values


def _rising[T: (int, float)](bounds: tuple[T, T]) -> tuple[T, T]:
    low, high = bounds
    if low >= high:
        message = f"a range must rise from low to high, got {list(bounds)}"
        raise ValueError(message)
    return bounds


type _Choices[T] = Annotated[
    tuple[T, ...], Field(min_length=1), AfterValidator(_without_repeats)
]
type _Range[T: (int, float)] = Annotated[tuple[T, T], AfterValidator(_rising)]
_Share = Annotated[float, Field(gt=0, le=1)]


class _Section(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class LightGbmConfig(_Section):
    learning_rate: Annotated[float, Field(gt=0)]
    leaves: _Choices[Annotated[int, Field(ge=2)]]
    minimum_leaf: _Choices[Annotated[int, Field(ge=1)]]
    local_minimum_leaf: _Choices[Annotated[int, Field(ge=1)]]
    trees: _Choices[Annotated[int, Field(ge=1)]]
    shrinkage: _Choices[_Share]


class RidgeConfig(_Section):
    penalties: _Choices[Annotated[float, Field(gt=0)]]


class ElasticNetConfig(_Section):
    l1_ratios: _Choices[_Share]
    penalty_shares: _Choices[_Share]
    max_iterations: Annotated[int, Field(ge=1)]


class LightGbmOptunaConfig(_Section):
    """The search spec R12 checks LightGBM's grid against: ``[low, high]`` each."""

    trials: Annotated[int, Field(ge=1)]
    leaves: _Range[Annotated[int, Field(ge=2)]]
    learning_rate: _Range[Annotated[float, Field(gt=0)]]
    minimum_leaf: _Range[Annotated[int, Field(ge=1)]]
    feature_share: _Range[_Share]
    row_share: _Range[_Share]
    l1: _Range[Annotated[float, Field(gt=0)]]
    l2: _Range[Annotated[float, Field(gt=0)]]


class LstmConfig(_Section):
    lookbacks: _Choices[Annotated[int, Field(ge=1)]]
    hidden_sizes: _Choices[Annotated[int, Field(ge=1)]]
    learning_rates: _Choices[Annotated[float, Field(gt=0)]]
    steps: _Choices[Annotated[int, Field(ge=1)]]


class LstmOptunaConfig(_Section):
    """The search NB05 R5 checks the LSTM's grid against: ``[low, high]`` each."""

    trials: Annotated[int, Field(ge=1)]
    lookback: _Range[Annotated[int, Field(ge=1)]]
    hidden_size: _Range[Annotated[int, Field(ge=1)]]
    learning_rate: _Range[Annotated[float, Field(gt=0)]]
    steps: _Range[Annotated[int, Field(ge=1)]]


class ModelsConfig(_Section):
    """Each model's grid and fixed values; reasons in specs NB04 R13 and NB05 R5."""

    lightgbm: LightGbmConfig
    ridge: RidgeConfig
    elasticnet: ElasticNetConfig
    lightgbm_optuna_check: LightGbmOptunaConfig
    lstm: LstmConfig
    lstm_optuna_check: LstmOptunaConfig


def load_models_config(path: Path) -> ModelsConfig:
    """Load and check the models' values.

    Returns:
        The values of every model.

    Raises:
        ConfigError: If the file is unreadable or a value cannot run.
    """
    try:
        return ModelsConfig.model_validate(
            yaml.safe_load(path.read_text(encoding="utf-8"))
        )
    except (OSError, ValueError, yaml.YAMLError) as error:
        message = f"Invalid models config {path}: {error}"
        raise ConfigError(message) from error
