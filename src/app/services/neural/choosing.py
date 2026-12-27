import operator
from collections.abc import Mapping
from typing import Final

import numpy as np
import pandas as pd
from sklearn.metrics import mean_absolute_error

from app.domain import Forecaster
from app.services.evaluation import (
    EvaluationError,
    ForecastTask,
    check_no_look_ahead,
    protocol_a_splits,
)
from app.services.evaluation.leakage import LABEL_COLUMNS
from app.services.neural.settings import ChosenSetting, LstmSetting

CHOOSING_ORIGINS: Final = 8
# Later quarters decide on NHITS, calibrate and test (spec NB05), so they never
# choose a setting.
LAST_CHOOSING_TARGET: Final = pd.Timestamp("2015-12-31")


def choosing_error(forecaster: Forecaster, dataset: pd.DataFrame) -> float:
    """Score a forecaster on the last origins whose targets end by 2015.

    Returns:
        The mean absolute error over every scored row, in the arm's target space.

    Raises:
        EvaluationError: A row has no forecast.
    """
    old = dataset[dataset["target_date"].le(LAST_CHOOSING_TARGET)]
    forecasts = []
    for split in protocol_a_splits(old, CHOOSING_ORIGINS):
        train = old[split.train]
        test = old[split.test].drop(columns=list(LABEL_COLUMNS))
        check_no_look_ahead(train, test, split.origin)
        y_hat = forecaster.fit(train).predict(test)["y_hat"]
        forecasts.append(y_hat.reindex(test.index))
    y_hat = pd.concat(forecasts)
    missing = int((~np.isfinite(y_hat)).sum())
    if missing:
        message = f"{missing} of {len(y_hat)} rows have no forecast"
        raise EvaluationError(message)
    return float(mean_absolute_error(old.loc[y_hat.index, "y"], y_hat))


def lowest_error(
    task: ForecastTask, errors: Mapping[LstmSetting, float]
) -> ChosenSetting:
    """Choose the setting with the lowest error; a tie goes to the first.

    Returns:
        The setting and its error, for the task's target and horizon.
    """
    setting, mae = min(errors.items(), key=operator.itemgetter(1))
    return ChosenSetting(
        variable=task.variable, horizon=task.horizon, setting=setting, mae=mae
    )
