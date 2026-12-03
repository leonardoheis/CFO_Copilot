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
    MINIMUM_FIT_QUARTERS,
    StatisticalModel,
    statsforecast_model,
)
from app.services.statistical.series import fitting_series

# Forecast levels by (target, origin, history), shared by a forecaster's copies.
type FitLevels = dict[tuple[TargetVariable, pd.Timestamp, int | None], pd.Series]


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
        n_jobs: int = -1,
        fits: FitLevels | None = None,
    ) -> None:
        self._model = model
        self._panels = panels
        self._task = task
        self._n_jobs = n_jobs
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
            n_jobs=self._n_jobs,
            fits=self._levels_by_fit,
        )

    def _levels(self, origin: pd.Timestamp, history: int | None) -> pd.Series:
        key = (self._task.variable, origin, history)
        if key not in self._levels_by_fit:
            self._levels_by_fit[key] = self._fit_every_company(origin, history)
        return self._levels_by_fit[key]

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
        family = target_family(variable)
        model = statsforecast_model(self._model, family, history=history)
        # A target is defined only if its reference quarter, origin + h - 4, is
        # reported, so four steps from the last reported quarter reach origin + h.
        forecasts = StatsForecast(
            models=[model], freq="QE", n_jobs=self._n_jobs
        ).forecast(df=fitted, h=MAX_HORIZON)
        levels = forecasts.set_index(["unique_id", "ds"])[model.alias]
        return np.exp(levels) if family is TargetFamily.POSITIVE else levels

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
