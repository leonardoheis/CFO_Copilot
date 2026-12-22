from collections.abc import Mapping
from enum import StrEnum
from typing import Final

import pandas as pd
from pydantic import BaseModel, ConfigDict, field_validator

from app.domain import TargetVariable
from app.services.evaluation import ForecastTask
from app.services.features import TargetArm
from app.services.tabular.config import ModelsConfig
from app.services.tabular.dataset import task_rows, with_shuffled_macro
from app.services.tabular.features import AblationGroup, model_features
from app.services.tabular.forecaster import Choice, TabularForecaster
from app.services.tabular.grouping import Grouping
from app.services.tabular.learners import (
    ElasticNetLearner,
    ElasticNetSetting,
    LightGbmLearner,
    LightGbmSetting,
    RidgeLearner,
)

MACRO_SHUFFLE_SEEDS: Final = (1, 2, 3, 4, 5)
REVENUE_ARMS: Final = (TargetArm.LOG_DIFF1, TargetArm.LOG_DIFF4)
_GROUPING_SUFFIX: Final = {
    Grouping.SECTOR: "by_sector",
    Grouping.VOLATILITY: "by_volatility",
    Grouping.COMPANY: "local",
}


class TabularModel(StrEnum):
    """The registered models (spec R2): ``Variant(model=model)`` is one."""

    LIGHTGBM = "lightgbm"
    RIDGE = "ridge"
    ELASTICNET = "elasticnet"


type ModelForecaster = (
    TabularForecaster[LightGbmSetting]
    | TabularForecaster[float]
    | TabularForecaster[ElasticNetSetting]
)


class _Change(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class Registered(_Change):
    """Changes nothing: every feature and company, the real macro, the default arm."""


class Grouped(_Change):
    """One model per sector, volatility tercile or company, not one for all."""

    grouping: Grouping

    @field_validator("grouping")
    @classmethod
    def _not_the_registered_grouping(cls, grouping: Grouping) -> Grouping:
        if grouping is Grouping.ALL:
            msg = "one model for all companies is the registered grouping"
            raise ValueError(msg)
        return grouping


class Ablated(_Change):
    """Trained without one feature group."""

    without: AblationGroup


class MacroShuffled(_Change):
    """Trained on macro values shuffled across quarters with ``seed``."""

    seed: int


class InArm(_Change):
    """Trained and scored on another arm of the target."""

    arm: TargetArm


type Change = Registered | Grouped | Ablated | MacroShuffled | InArm


class Variant(BaseModel):
    """A registered model, or one that changes one thing from it (spec R2, R7)."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    model: TabularModel
    change: Change = Registered()

    @property
    def name(self) -> str:
        """The ``model`` value of its records: the model, then what it changes."""
        match self.change:
            case Registered():
                return self.model.value
            case Grouped(grouping=grouping):
                changed = _GROUPING_SUFFIX[grouping]
            case Ablated(without=group):
                changed = f"without_{group.value}"
            case MacroShuffled(seed=seed):
                changed = f"macro_shuffled_{seed}"
            case InArm(arm=arm):
                changed = arm.value
        return f"{self.model.value}_{changed}"

    def config(self, shipped: ModelsConfig) -> ModelsConfig:
        """The values this variant is tuned over; local LightGBM adds a smaller leaf.

        Returns:
            ``shipped``, or a copy with local LightGBM's minimum leaves.
        """
        local = Grouped(grouping=Grouping.COMPANY)
        if self.model is not TabularModel.LIGHTGBM or self.change != local:
            return shipped
        lightgbm = shipped.lightgbm
        local_lightgbm = lightgbm.model_copy(
            update={"minimum_leaf": lightgbm.local_minimum_leaf}
        )
        return shipped.model_copy(update={"lightgbm": local_lightgbm})

    def task_for(self, task: ForecastTask) -> ForecastTask:
        """The task this variant is scored on: ``task`` in the variant's arm.

        Returns:
            ``task``, or the same variable and horizon in another arm.
        """
        match self.change:
            case InArm(arm=arm):
                return ForecastTask(
                    variable=task.variable, arm=arm, horizon=task.horizon
                )
            case _:
                return task

    def rows(
        self,
        dataset: pd.DataFrame,
        *,
        panels: Mapping[str, pd.DataFrame],
        task: ForecastTask,
    ) -> pd.DataFrame:
        """The rows this variant trains and is scored on.

        Returns:
            ``task_rows`` for its task, with the macro quarters shuffled if asked.
        """
        rows = task_rows(dataset, panels=panels, task=self.task_for(task))
        match self.change:
            case MacroShuffled(seed=seed):
                return with_shuffled_macro(rows, seed=seed)
            case _:
                return rows

    def forecaster(
        self, config: ModelsConfig, *, choices: list[Choice]
    ) -> ModelForecaster:
        """A fresh forecaster for one evaluation or one Protocol B fold.

        Returns:
            The model's learner on the variant's features, tuned per R5.
        """
        match self.change:
            case Ablated(without=group):
                features = model_features(group)
            case _:
                features = model_features()
        grouping = (
            self.change.grouping if isinstance(self.change, Grouped) else Grouping.ALL
        )
        values = self.config(config)
        match self.model:
            case TabularModel.LIGHTGBM:
                return TabularForecaster(
                    LightGbmLearner(features, values.lightgbm),
                    choices=choices,
                    grouping=grouping,
                )
            case TabularModel.RIDGE:
                return TabularForecaster(
                    RidgeLearner(features, values.ridge),
                    choices=choices,
                    grouping=grouping,
                )
            case TabularModel.ELASTICNET:
                return TabularForecaster(
                    ElasticNetLearner(features, values.elasticnet),
                    choices=choices,
                    grouping=grouping,
                )


def explaining_variants(variable: TargetVariable) -> tuple[Variant, ...]:
    """R7's variants of LightGBM and Ridge, each changing one thing.

    Returns:
        Per model: three groupings, nine ablations, five macro shuffles, and
        for revenue two more arms.
    """
    arms = REVENUE_ARMS if variable is TargetVariable.REVENUE else ()
    changes: tuple[Change, ...] = (
        *(Grouped(grouping=grouping) for grouping in _GROUPING_SUFFIX),
        *(Ablated(without=group) for group in AblationGroup),
        *(MacroShuffled(seed=seed) for seed in MACRO_SHUFFLE_SEEDS),
        *(InArm(arm=arm) for arm in arms),
    )
    return tuple(
        Variant(model=model, change=change)
        for model in (TabularModel.LIGHTGBM, TabularModel.RIDGE)
        for change in changes
    )
