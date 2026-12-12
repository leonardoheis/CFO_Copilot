import logging

import pandas as pd
import pytest

from app.domain import TargetVariable
from app.services.evaluation import ForecastTask
from app.services.features import TargetArm
from app.services.statistical import (
    SARIMAX_REGRESSORS,
    OrderSelection,
    StatisticalForecaster,
    StatisticalModel,
)

REVENUE = TargetVariable.REVENUE


@pytest.mark.parametrize(
    "model", [StatisticalModel.ETS, StatisticalModel.ARIMA_FROZEN_ORDER]
)
@pytest.mark.parametrize("final_fit", [False, True])
def test_a_company_too_short_is_logged_with_model_target_and_origin(
    model: StatisticalModel,
    caplog: pytest.LogCaptureFixture,
    *,
    final_fit: bool,
) -> None:
    origin = pd.Timestamp("2023-03-31")
    panels = {
        "CCC": pd.DataFrame({
            "ticker": ["CCC"],
            "sector": "Technology",
            "date": [origin],
            REVENUE: [100.0],
            **dict.fromkeys(SARIMAX_REGRESSORS, 1.0),
        })
    }
    task = ForecastTask(variable=REVENUE, arm=TargetArm.LOG_DIFF4, horizon=1)
    orders = (
        OrderSelection(panels, selection_origin=origin)
        if model is StatisticalModel.ARIMA_FROZEN_ORDER
        else None
    )
    forecaster = StatisticalForecaster(model, panels=panels, task=task, orders=orders)

    with caplog.at_level(logging.WARNING, logger="app.services.statistical.forecaster"):
        if final_fit:
            assert not forecaster.final_fits()
        else:
            test = pd.DataFrame({"ticker": ["CCC"], "origin_date": [origin]})
            assert forecaster.predict(test)["y_hat"].isna().all()

    (message,) = caplog.messages
    assert all(
        part in message
        for part in ("CCC", model.value, REVENUE.value, str(origin.date()))
    )
