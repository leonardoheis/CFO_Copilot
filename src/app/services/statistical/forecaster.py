from collections.abc import Mapping
from copy import copy
from typing import Self

import numpy as np
import pandas as pd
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
    statsforecast_model,
)
from app.services.statistical.sarimax import (
    REGRESSOR_USE,
    OrderSelection,
    lagged_regressors,
    regression_window,
)
from app.services.statistical.series import fitting_series

# Forecast levels by (target, origin, history, SARIMAX's horizon), shared by a
# forecaster's copies.
type FitLevels = dict[
    tuple[TargetVariable, pd.Timestamp, int | None, int | None], pd.Series
]


class StatisticalForecaster:
    """A statsforecast model behind the ``Forecaster`` interface, fitted per company.

    Usage::

        ets = StatisticalForecaster(StatisticalModel.ETS, panels=panels, task=task)
        harness.evaluate(ets, dataset, panels=panels, task=task)
        harness.evaluate_new_companies(ets.for_fold, dataset, panels=panels, task=task)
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

    def for_fold(self) -> Self:
        """Copy for one Protocol B fold, sharing the fits made so far.

        Returns:
            A new forecaster with the same model, panels, task and fits.
        """
        return copy(self)

    def for_task(self, task: ForecastTask) -> Self:
        """Copy for another horizon or arm, sharing the fits made so far.

        Returns:
            A new forecaster scoring ``task`` from the same fits.
        """
        return type(self)(
            self._model,
            panels=self._panels,
            task=task,
            orders=self._orders,
            fits=self._levels_by_fit,
        )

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

    def _refit_every_company(
        self, orders: OrderSelection, origin: pd.Timestamp, history: int | None
    ) -> pd.Series:
        variable, horizon = self._task.variable, self._task.horizon
        target_quarter = origin + pd.offsets.QuarterEnd(horizon)
        levels = []
        for ticker, panel in self._panels.items():
            if REGRESSOR_USE[self._model].in_refits:
                series, regressors = regression_window(
                    panel,
                    variable=variable,
                    origin=origin,
                    history=history,
                    horizon=horizon,
                )
            else:
                series = fitting_series(
                    panel, variable=variable, origin=origin, history=history
                ).series
                # statsforecast fits a zero-column X as no regressors at all.
                regressors = pd.DataFrame(index=series.index)
            if len(series) < MINIMUM_FIT_QUARTERS[self._model]:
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
        series_by_ticker = {
            ticker: fitting_series(
                panel, variable=variable, origin=origin, history=history
            ).series
            for ticker, panel in self._panels.items()
        }
        fittable = [
            pd.DataFrame({"unique_id": ticker, "ds": series.index, "y": series})
            for ticker, series in series_by_ticker.items()
            if len(series) >= MINIMUM_FIT_QUARTERS[self._model]
        ]
        if not fittable:
            return pd.Series(dtype=float)
        fitted = pd.concat(fittable)
        model = statsforecast_model(
            self._model, target_family(variable), history=history
        )
        # A target is defined only if its reference quarter, origin + h - 4, is
        # reported, so four steps from the last reported quarter reach origin + h.
        forecasts = StatsForecast(
            models=[model], freq="QE", n_jobs=FIT_JOBS[self._model]
        ).forecast(df=fitted, h=MAX_HORIZON)
        return forecasts.set_index(["unique_id", "ds"])[model.alias]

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
