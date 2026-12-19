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


type _Choices[T] = Annotated[
    tuple[T, ...], Field(min_length=1), AfterValidator(_without_repeats)
]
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


class ModelsConfig(_Section):
    """Each model's grid and fixed values; the reasons are in spec NB04, R13."""

    lightgbm: LightGbmConfig
    ridge: RidgeConfig
    elasticnet: ElasticNetConfig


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
