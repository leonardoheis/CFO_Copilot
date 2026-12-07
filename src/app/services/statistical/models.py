from enum import StrEnum
from typing import Final, Protocol, Self, assert_never

import numpy as np
import numpy.typing as npt
from statsforecast.models import AutoARIMA, AutoETS, AutoTheta

from app.services.features.transforms import SEASONAL_LAG, TargetFamily

# statsforecast 2.1.1 raises, instead of skipping, a search candidate that needs
# more quarters than the window holds. Only at 12 quarters can two ordinary
# differences on top of a seasonal one reach one: 2 + 4 + 3 + 4 = 13 (spec N6).
_ONE_DIFFERENCE_HISTORY: Final = 12


class StatisticalModel(StrEnum):
    ETS = "ets"
    THETA = "theta"
    AUTOARIMA = "autoarima"
    SARIMAX = "sarimax"
    SARIMAX_UNIVARIATE_ORDER = "sarimax_univariate_order"
    ARIMA_FROZEN_ORDER = "arima_frozen_order"


# statsforecast leaves R's fallback for tiny series unimplemented and raises:
# ETS on 2 + 4 points or fewer even in its simplest form, Theta on 3 or fewer.
MINIMUM_FIT_QUARTERS: Final = {
    StatisticalModel.ETS: 7,
    StatisticalModel.THETA: 4,
    StatisticalModel.AUTOARIMA: 1,
    StatisticalModel.SARIMAX: 1,
    StatisticalModel.SARIMAX_UNIVARIATE_ORDER: 1,
    StatisticalModel.ARIMA_FROZEN_ORDER: 1,
}

# Worker processes per origin's fit (Checkpoint 1). ETS and Theta take 2 s and
# 0.2 s per origin in one process, less than a pool saves. AutoARIMA takes 26 s
# in one process and 6 s on joblib's pool, which starts once and is reused
# (2026-12-07); a StatsForecast pool restarts each call, costing 12 s of it.
# The frozen-order models refit each company's own order, outside StatsForecast.
FIT_JOBS: Final = {
    StatisticalModel.ETS: 1,
    StatisticalModel.THETA: 1,
    StatisticalModel.AUTOARIMA: -1,
}


class StatsforecastModel(Protocol):
    """The part of an untyped statsforecast model this package uses."""

    alias: str
    model_: dict[str, object]

    def fit(
        self, y: npt.NDArray[np.float64], X: npt.NDArray[np.float64] | None = None
    ) -> Self: ...

    def predict(
        self, h: int, X: npt.NDArray[np.float64] | None = None
    ) -> dict[str, npt.NDArray[np.float64]]: ...


def statsforecast_model(
    model: StatisticalModel, family: TargetFamily, *, history: int | None = None
) -> StatsforecastModel:
    """Build ``model`` for one target family and Protocol B history (spec R2, R4).

    Returns:
        An unfitted quarterly statsforecast model, additive only for a signed
        target; AutoARIMA with one ordinary difference at most on 12 quarters.
    """
    additive_only = family is TargetFamily.SIGNED
    match model:
        case StatisticalModel.ETS:
            # statsforecast's restrict rule bars a multiplicative trend or season
            # under additive error, so "AZZ" still selects the rest by AICc.
            return AutoETS(
                season_length=SEASONAL_LAG, model="AZZ" if additive_only else "ZZZ"
            )
        case StatisticalModel.THETA:
            # Its own additive fallback fires only on a window with a value <= 0.
            return AutoTheta(
                season_length=SEASONAL_LAG,
                decomposition_type="additive" if additive_only else "multiplicative",
            )
        # The frozen-order models' orders are AutoARIMA's search (spec R4, N8).
        case (
            StatisticalModel.AUTOARIMA
            | StatisticalModel.SARIMAX
            | StatisticalModel.SARIMAX_UNIVARIATE_ORDER
            | StatisticalModel.ARIMA_FROZEN_ORDER
        ):
            return AutoARIMA(
                season_length=SEASONAL_LAG,
                max_d=1 if history == _ONE_DIFFERENCE_HISTORY else 2,
            )
        case _ as unreachable:
            assert_never(unreachable)
