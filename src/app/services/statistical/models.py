from enum import StrEnum
from typing import Protocol, Self, assert_never

import numpy as np
import numpy.typing as npt
from statsforecast.models import AutoARIMA, AutoETS, AutoTheta

from app.services.features.transforms import SEASONAL_LAG, TargetFamily


class StatisticalModel(StrEnum):
    ETS = "ets"
    THETA = "theta"
    AUTOARIMA = "autoarima"


class StatsforecastModel(Protocol):
    """The part of an untyped statsforecast model this package uses."""

    model_: dict[str, object]

    def fit(self, y: npt.NDArray[np.float64]) -> Self: ...

    def predict(self, h: int) -> dict[str, npt.NDArray[np.float64]]: ...


def statsforecast_model(
    model: StatisticalModel, family: TargetFamily
) -> StatsforecastModel:
    """Build ``model`` for one target family, quarterly (spec R2, R4).

    Returns:
        An unfitted statsforecast model, additive only for a signed target.
    """
    additive_only = family is TargetFamily.SIGNED
    built: StatsforecastModel
    match model:
        case StatisticalModel.ETS:
            # statsforecast's restrict rule bars a multiplicative trend or season
            # under additive error, so "AZZ" still selects the rest by AICc.
            built = AutoETS(
                season_length=SEASONAL_LAG, model="AZZ" if additive_only else "ZZZ"
            )
        case StatisticalModel.THETA:
            # Its own additive fallback fires only on a window with a value <= 0.
            built = AutoTheta(
                season_length=SEASONAL_LAG,
                decomposition_type="additive" if additive_only else "multiplicative",
            )
        case StatisticalModel.AUTOARIMA:
            built = AutoARIMA(season_length=SEASONAL_LAG)
        case _ as unreachable:
            assert_never(unreachable)
    return built
