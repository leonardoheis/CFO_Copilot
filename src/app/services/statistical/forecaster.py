import logging
from collections.abc import Mapping
from typing import Self

import numpy as np
import pandas as pd
from joblib import Parallel, delayed, effective_n_jobs
from statsforecast import StatsForecast

from app.domain import TargetVariable
from app.services.evaluation.models import ForecastTask
from app.services.features.transforms import (
    MAX_HORIZON,
    TargetFamily,
    TargetTransformer,
    target_family,
)
from app.services.statistical.models import (
    FIT_JOBS,
    MINIMUM_FIT_QUARTERS,
    StatisticalModel,
    StatsforecastModel,
    statsforecast_model,
)
from app.services.statistical.sarimax import (
    REGRESSOR_USE,
    OrderSelection,
    RegressionWindow,
    lagged_regressors,
    regression_window,
)
from app.services.statistical.series import fitting_series

logger = logging.getLogger(__name__)

# Forecast levels by (target, origin, history, frozen-order model's horizon).
type FitLevels = dict[
    tuple[TargetVariable, pd.Timestamp, int | None, int | None], pd.Series
]


def _refit_window(
    panel: pd.DataFrame,
    *,
    model: StatisticalModel,
    task: ForecastTask,
    origin: pd.Timestamp,
    history: int | None,
) -> RegressionWindow:
    window = regression_window(
        panel,
        variable=task.variable,
        origin=origin,
        history=history,
        horizon=task.horizon,
    )
    if REGRESSOR_USE[model].in_refits:
        return window
    # The N8 pair differs only in regressors. StatsForecast accepts zero-column X.
    return RegressionWindow(window.series, window.regressors[[]])


class StatisticalForecaster:
    """A statsforecast model behind the ``Forecaster`` interface, fitted per company.

    Usage::

        fits: FitLevels = {}

        def ets_for(task: ForecastTask) -> StatisticalForecaster:
            return StatisticalForecaster(
                StatisticalModel.ETS, panels=panels, task=task, fits=fits
            )

        evaluate_horizons(harness, ets_for, datasets, panels=panels, task=task)
    """

    def __init__(
        self,
        model: StatisticalModel,
        *,
        panels: Mapping[str, pd.DataFrame],
        task: ForecastTask,
        orders: OrderSelection | None = None,
        fits: FitLevels | None = None,
    ) -> None:
        if (model in REGRESSOR_USE) == (orders is None):
            msg = "orders= is for the frozen-order models, which refit the orders given"
            raise ValueError(msg)
        self._model = model
        self._panels = panels
        self._task = task
        self._orders = orders
        self._levels_by_fit: FitLevels = {} if fits is None else fits

    def _levels(self, origin: pd.Timestamp, history: int | None) -> pd.Series:
        # SARIMAX's regressors are lagged by the horizon: one fit per horizon (N2).
        orders = self._orders
        horizon = None if orders is None else self._task.horizon
        key = (self._task.variable, origin, history, horizon)
        if key not in self._levels_by_fit:
            levels = (
                self._fit_every_company(origin, history)
                if orders is None
                else self._refit_every_company(orders, origin, history)
            )
            positive = target_family(self._task.variable) is TargetFamily.POSITIVE
            if positive:
                levels = np.exp(levels)
            # A non-finite forecast is a missing prediction, not a score (R6).
            self._levels_by_fit[key] = levels.where(np.isfinite(levels))
        return self._levels_by_fit[key]

    def _warn_short_company(self, ticker: str, origin: pd.Timestamp) -> None:
        logger.warning(
            "Skipping %s with short history for model %s, target %s, origin %s",
            ticker,
            self._model.value,
            self._task.variable.value,
            origin.date(),
        )

    def _refit_every_company(
        self, orders: OrderSelection, origin: pd.Timestamp, history: int | None
    ) -> pd.Series:
        variable, horizon = self._task.variable, self._task.horizon
        target_quarter = origin + pd.offsets.QuarterEnd(horizon)
        levels = []
        for ticker, panel in self._panels.items():
            series, regressors = _refit_window(
                panel,
                model=self._model,
                task=self._task,
                origin=origin,
                history=history,
            )
            if len(series) < MINIMUM_FIT_QUARTERS[self._model]:
                self._warn_short_company(ticker, origin)
                continue
            # From the last reported quarter, which may precede the origin.
            quarters = pd.date_range(series.index[-1], target_quarter, freq="QE")[1:]
            future = lagged_regressors(panel, quarters=quarters, horizon=horizon)[
                regressors.columns
            ]
            forecast = (
                orders
                .order(ticker, model=self._model, variable=variable, history=history)
                .arima()
                .fit(series.to_numpy(), X=regressors.to_numpy())
                .predict(h=len(quarters), X=future.to_numpy())["mean"]
            )
            levels.append(
                pd.Series(
                    forecast, index=pd.MultiIndex.from_product([[ticker], quarters])
                )
            )
        return pd.concat(levels) if levels else pd.Series(dtype=float)

    def _fit_every_company(
        self, origin: pd.Timestamp, history: int | None
    ) -> pd.Series:
        variable = self._task.variable
        fittable = []
        for ticker, panel in self._panels.items():
            series = fitting_series(
                panel, variable=variable, origin=origin, history=history
            ).series
            if len(series) < MINIMUM_FIT_QUARTERS[self._model]:
                self._warn_short_company(ticker, origin)
                continue
            fittable.append(
                pd.DataFrame({"unique_id": ticker, "ds": series.index, "y": series})
            )
        if not fittable:
            return pd.Series(dtype=float)
        model = statsforecast_model(
            self._model, target_family(variable), history=history
        )
        workers = min(effective_n_jobs(FIT_JOBS[self._model]), len(fittable))
        # A target is defined only if its reference quarter, origin + h - 4, is
        # reported, so four steps from the last reported quarter reach origin + h.
        forecasts: pd.DataFrame = pd.concat(
            Parallel(n_jobs=workers)(
                delayed(StatsForecast(models=[model], freq="QE").forecast)(
                    df=pd.concat(fittable[worker::workers]), h=MAX_HORIZON
                )
                for worker in range(workers)
            )
        )
        return forecasts.set_index(["unique_id", "ds"])[model.alias]

    def final_fits(self) -> dict[str, StatsforecastModel]:
        """Fit every company on all its reported quarters, for the model store (R9).

        Returns:
            The fitted model per ticker; a company too short to fit has none.
        """
        variable = self._task.variable
        fits: dict[str, StatsforecastModel] = {}
        for ticker, panel in self._panels.items():
            last_quarter = panel["date"].iloc[-1]
            if self._orders is None:
                series = fitting_series(
                    panel, variable=variable, origin=last_quarter
                ).series
                regressors = None
            else:
                series, regressors = _refit_window(
                    panel,
                    model=self._model,
                    task=self._task,
                    origin=last_quarter,
                    history=None,
                )
            if len(series) < MINIMUM_FIT_QUARTERS[self._model]:
                self._warn_short_company(ticker, last_quarter)
                continue
            model = (
                statsforecast_model(self._model, target_family(variable))
                if self._orders is None
                else self._orders.order(
                    ticker, model=self._model, variable=variable, history=None
                ).arima()
            )
            fits[ticker] = model.fit(
                series.to_numpy(),
                X=None if regressors is None else regressors.to_numpy(),
            )
        return fits

    def fit(self, _train: pd.DataFrame, /) -> Self:
        """Learn nothing: each company is fitted on its own series in ``predict``.

        Returns:
            This forecaster.
        """
        return self

    def predict(
        self, test: pd.DataFrame, /, *, history: int | None = None
    ) -> pd.DataFrame:
        """Forecast every test row from its company's last ``history`` quarters.

        Returns:
            ``y_hat`` indexed like ``test``, in the task's arm; NaN where the
            company has too few quarters to fit or its target is undefined.
        """
        y_hat = [
            self._target(ticker, origin, history)
            for ticker, origin in zip(test["ticker"], test["origin_date"], strict=True)
        ]
        return pd.DataFrame({"y_hat": y_hat}, index=test.index)

    def _target(self, ticker: str, origin: pd.Timestamp, history: int | None) -> float:
        task = self._task
        panel = self._panels[ticker]
        level = self._levels(origin, history).get(
            (ticker, origin + pd.offsets.QuarterEnd(task.horizon)), np.nan
        )
        target = TargetTransformer(arm=task.arm, horizon=task.horizon).target_for(
            panel[task.variable],
            pd.Series(level, index=panel.index),
            revenue=panel[TargetVariable.REVENUE],
        )
        return float(target[panel["date"].eq(origin)].iloc[0])
