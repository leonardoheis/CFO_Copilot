from collections.abc import Mapping
from typing import Final, NamedTuple, cast

import pandas as pd
from pydantic import BaseModel, ConfigDict
from statsforecast.models import ARIMA

from app.domain import TargetVariable
from app.services.features.transforms import SEASONAL_LAG, target_family
from app.services.statistical.models import (
    StatisticalModel,
    StatsforecastModel,
    statsforecast_model,
)
from app.services.statistical.series import fitting_series

# Demand, prices and the cost of money: one regressor per channel (spec N1).
SARIMAX_REGRESSORS: Final = ("gdp_yoy", "cpi_yoy", "fed_funds")


def lagged_regressors(
    panel: pd.DataFrame, *, quarters: pd.DatetimeIndex, horizon: int
) -> pd.DataFrame:
    """The SARIMAX regressors at each of ``quarters``, lagged by ``horizon`` (spec N2).

    Returns:
        One row per quarter, one column per regressor: the panel's values
        ``horizon`` quarters earlier, NaN before the panel's first quarter.
    """
    macro = panel.set_index("date")[list(SARIMAX_REGRESSORS)]
    return macro.reindex(quarters - pd.offsets.QuarterEnd(horizon)).set_axis(quarters)


class RegressorUse(NamedTuple):
    """Whether a frozen-order model's order search and refits read the regressors."""

    in_search: bool
    in_refits: bool


# The models that refit an order chosen once (spec R5, N8). The univariate pair
# differs only by the regressors in the refits: their gap is what macro adds.
REGRESSOR_USE: Final = {
    StatisticalModel.SARIMAX: RegressorUse(in_search=True, in_refits=True),
    StatisticalModel.SARIMAX_UNIVARIATE_ORDER: RegressorUse(
        in_search=False, in_refits=True
    ),
    StatisticalModel.ARIMA_FROZEN_ORDER: RegressorUse(in_search=False, in_refits=False),
}


class RegressionWindow(NamedTuple):
    """A fitting series and its lagged regressors, quarter for quarter."""

    series: pd.Series
    regressors: pd.DataFrame


def regression_window(
    panel: pd.DataFrame,
    *,
    variable: TargetVariable,
    origin: pd.Timestamp,
    history: int | None,
    horizon: int,
) -> RegressionWindow:
    """The fitting series and its regressors lagged by ``horizon``.

    Returns:
        Both without the panel's first ``horizon`` quarters, which have no
        lagged value.
    """
    series = fitting_series(
        panel, variable=variable, origin=origin, history=history
    ).series
    regressors = lagged_regressors(
        panel, quarters=pd.DatetimeIndex(series.index), horizon=horizon
    )
    lagged = regressors.notna().all(axis="columns")
    return RegressionWindow(series=series[lagged], regressors=regressors[lagged])


class ArimaOrder(BaseModel):
    """The ARIMA order AutoARIMA chose, with its constant or drift (spec R5)."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    order: tuple[int, int, int]
    seasonal_order: tuple[int, int, int]
    include_mean: bool
    include_drift: bool

    def arima(self) -> StatsforecastModel:
        """An ARIMA that refits only this order's coefficients.

        Returns:
            An unfitted quarterly statsforecast ARIMA with this order.
        """
        # Maximum likelihood alone: statsforecast 2.1.1 starts CSS-ML from a
        # non-stationary CSS estimate it fails to reject, and crashes (spec N7).
        return ARIMA(
            order=self.order,
            season_length=SEASONAL_LAG,
            seasonal_order=self.seasonal_order,
            include_mean=self.include_mean,
            include_drift=self.include_drift,
            method="ML",
        )


class OrderSelection:
    """SARIMAX orders, chosen once per company, target and history (spec R5).

    Usage::

        orders = OrderSelection(panels, selection_origin=first_calibration_origin)
        arima = orders.order(
            "AAPL", model=StatisticalModel.SARIMAX, variable=variable, history=None
        ).arima()
    """

    def __init__(
        self, panels: Mapping[str, pd.DataFrame], *, selection_origin: pd.Timestamp
    ) -> None:
        self._panels = panels
        self._selection_origin = selection_origin
        self._orders: dict[
            tuple[str, TargetVariable, int | None, bool], ArimaOrder
        ] = {}

    def order(
        self,
        ticker: str,
        *,
        model: StatisticalModel,
        variable: TargetVariable,
        history: int | None,
    ) -> ArimaOrder:
        """The order AutoARIMA chooses for ``model`` up to the selection origin.

        Returns:
            The company's order for ``variable`` at ``history``.
        """
        with_regressors = REGRESSOR_USE[model].in_search
        key = (ticker, variable, history, with_regressors)
        if key not in self._orders:
            panel = self._panels[ticker]
            self._orders[key] = (
                self._search_with_regressors(panel, variable, history)
                if with_regressors
                else self._search_alone(panel, variable, history)
            )
        return self._orders[key]

    def _search_with_regressors(
        self, panel: pd.DataFrame, variable: TargetVariable, history: int | None
    ) -> ArimaOrder:
        # The newest macro data: every horizon refits this order with its own lag.
        series, regressors = regression_window(
            panel,
            variable=variable,
            origin=self._selection_origin,
            history=history,
            horizon=1,
        )
        return _searched_order(
            statsforecast_model(
                StatisticalModel.SARIMAX, target_family(variable), history=history
            ).fit(series.to_numpy(), X=regressors.to_numpy())
        )

    def _search_alone(
        self, panel: pd.DataFrame, variable: TargetVariable, history: int | None
    ) -> ArimaOrder:
        series = regression_window(
            panel,
            variable=variable,
            origin=self._selection_origin,
            history=history,
            horizon=1,
        ).series
        return _searched_order(
            statsforecast_model(
                StatisticalModel.AUTOARIMA, target_family(variable), history=history
            ).fit(series.to_numpy())
        )


def _searched_order(search: StatsforecastModel) -> ArimaOrder:
    fitted = search.model_
    p, q, seasonal_p, seasonal_q, _, d, seasonal_d = cast(
        "tuple[int, ...]", fitted["arma"]
    )
    coefficients = cast("dict[str, float]", fitted["coef"])
    return ArimaOrder(
        order=(p, d, q),
        seasonal_order=(seasonal_p, seasonal_d, seasonal_q),
        include_mean="intercept" in coefficients,
        include_drift="drift" in coefficients,
    )
