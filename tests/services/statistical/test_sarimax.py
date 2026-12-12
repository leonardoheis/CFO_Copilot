from typing import cast

import numpy as np
import pandas as pd
import pytest
from statsforecast.models import AutoARIMA

from app.domain import TargetVariable
from app.services.statistical import (
    SARIMAX_REGRESSORS,
    ArimaOrder,
    OrderSelection,
    StatisticalModel,
    lagged_regressors,
)

REVENUE = TargetVariable.REVENUE
SARIMAX = StatisticalModel.SARIMAX
UNIVARIATE_ORDER_MODELS = [
    StatisticalModel.SARIMAX_UNIVARIATE_ORDER,
    StatisticalModel.ARIMA_FROZEN_ORDER,
]
QUARTERS = pd.date_range("2020-03-31", periods=20, freq="QE")
ORIGIN_POSITION = 15
ORIGIN = QUARTERS[ORIGIN_POSITION]
HORIZONS = [1, 2, 3, 4]
SELECTION_QUARTERS = pd.date_range("2010-03-31", periods=40, freq="QE")
SELECTION_ORIGIN = SELECTION_QUARTERS[29]
# A real 12-quarter log revenue window (AAPL to 2020-Q3) whose conditional sum of
# squares estimate is non-stationary, which statsforecast 2.1.1 fails to reject.
NONSTATIONARY_CSS_WINDOW = np.array([
    11.388,
    11.021,
    10.883,
    11.049,
    11.342,
    10.968,
    10.893,
    11.067,
    11.428,
    10.974,
    10.997,
    11.077,
])


@pytest.fixture
def panel() -> pd.DataFrame:
    """Every regressor's value is the position of its own quarter.

    Returns:
        A 20-quarter panel whose regressor values name the quarter they come from.
    """
    positions = np.arange(len(QUARTERS), dtype=float)
    return pd.DataFrame(
        {"date": QUARTERS} | dict.fromkeys(SARIMAX_REGRESSORS, positions)
    )


@pytest.mark.parametrize("horizon", HORIZONS)
def test_every_value_a_fit_or_forecast_uses_is_known_at_the_origin(
    panel: pd.DataFrame, horizon: int
) -> None:
    fitted_and_forecast = QUARTERS[ORIGIN + pd.offsets.QuarterEnd(horizon) >= QUARTERS]

    regressors = lagged_regressors(panel, quarters=fitted_and_forecast, horizon=horizon)

    source_positions = regressors.dropna().to_numpy()
    assert source_positions.size > 0
    assert (source_positions <= ORIGIN_POSITION).all()


@pytest.mark.parametrize("horizon", HORIZONS)
def test_the_forecast_quarter_uses_the_origins_own_values(
    panel: pd.DataFrame, horizon: int
) -> None:
    target_quarter = ORIGIN + pd.offsets.QuarterEnd(horizon)

    regressors = lagged_regressors(
        panel, quarters=pd.DatetimeIndex([target_quarter]), horizon=horizon
    )

    assert regressors.to_numpy().tolist() == [[ORIGIN_POSITION] * 3]


@pytest.fixture
def panels() -> dict[str, pd.DataFrame]:
    """Two companies with seasonal, trending revenue that follows GDP a quarter late.

    Returns:
        40-quarter panels, keyed by ticker, sharing one macro history.
    """
    rng = np.random.default_rng(7)
    n = len(SELECTION_QUARTERS)
    macro = {name: np.cumsum(rng.normal(0.0, 1.0, n)) for name in SARIMAX_REGRESSORS}
    season = np.log(np.tile([0.9, 1.0, 1.2, 0.9], n // 4))
    gdp_a_quarter_earlier = np.roll(macro["gdp_yoy"], 1)
    return {
        ticker: pd.DataFrame({
            "ticker": ticker,
            "date": SELECTION_QUARTERS,
            REVENUE: np.exp(
                5.0
                + growth * np.arange(n)
                + season
                + 0.01 * gdp_a_quarter_earlier
                + rng.normal(0.0, 0.02, n)
            ),
            **macro,
        })
        for ticker, growth in (("AAA", 0.02), ("BBB", -0.01))
    }


def test_a_refit_of_the_selected_order_has_autoarimas_terms(
    panels: dict[str, pd.DataFrame],
) -> None:
    panel = panels["AAA"]
    # The panel's first quarter has no lagged regressor, so the window starts after it.
    window = panel[panel["date"].le(SELECTION_ORIGIN)].iloc[1:]
    y = np.log(window[REVENUE].to_numpy())
    x = lagged_regressors(
        panel, quarters=pd.DatetimeIndex(window["date"]), horizon=1
    ).to_numpy()
    orders = OrderSelection(panels, selection_origin=SELECTION_ORIGIN)

    refit = (
        orders
        .order("AAA", model=SARIMAX, variable=REVENUE, history=None)
        .arima()
        .fit(y, X=x)
    )

    # arma is (p, q, P, Q, season, d, D); the coefficients name the constant,
    # the drift and each regressor. Only their estimates may differ (spec N7).
    autoarima = AutoARIMA(season_length=4).fit(y, X=x)
    assert refit.model_["arma"] == autoarima.model_["arma"]
    assert (
        cast("dict[str, float]", refit.model_["coef"]).keys()
        == cast("dict[str, float]", autoarima.model_["coef"]).keys()
    )


@pytest.mark.parametrize("model", UNIVARIATE_ORDER_MODELS)
def test_a_univariate_order_is_autoarimas_on_the_series_alone(
    panels: dict[str, pd.DataFrame], model: StatisticalModel
) -> None:
    panel = panels["AAA"]
    # The shared search window excludes the first quarter, which has no lagged value.
    window = panel[panel["date"].le(SELECTION_ORIGIN)].iloc[1:]
    y = np.log(window[REVENUE].to_numpy())
    orders = OrderSelection(panels, selection_origin=SELECTION_ORIGIN)

    refit = (
        orders.order("AAA", model=model, variable=REVENUE, history=None).arima().fit(y)
    )

    autoarima = AutoARIMA(season_length=4).fit(y)
    assert refit.model_["arma"] == autoarima.model_["arma"]
    assert (
        cast("dict[str, float]", refit.model_["coef"]).keys()
        == cast("dict[str, float]", autoarima.model_["coef"]).keys()
    )


@pytest.mark.parametrize("history", [None, 20])
def test_the_univariate_models_share_one_search_on_the_sarimax_quarters(
    panels: dict[str, pd.DataFrame],
    monkeypatch: pytest.MonkeyPatch,
    history: int | None,
) -> None:
    panel = panels["AAA"]
    panel.loc[panel["date"].eq(SELECTION_QUARTERS[15]), SARIMAX_REGRESSORS[0]] = np.nan
    searched: list[tuple[np.ndarray, bool]] = []
    search = AutoARIMA.fit

    def counted(
        self: AutoARIMA, y: np.ndarray, X: np.ndarray | None = None
    ) -> AutoARIMA:
        searched.append((y.copy(), X is not None))
        return cast("AutoARIMA", search(self, y, X=X))

    monkeypatch.setattr(AutoARIMA, "fit", counted)
    orders = OrderSelection(panels, selection_origin=SELECTION_ORIGIN)

    for model in (SARIMAX, *UNIVARIATE_ORDER_MODELS, *UNIVARIATE_ORDER_MODELS):
        orders.order("AAA", model=model, variable=REVENUE, history=history)

    assert [has_regressors for _, has_regressors in searched] == [True, False]
    np.testing.assert_array_equal(searched[1][0], searched[0][0])


def test_a_window_whose_css_estimate_is_nonstationary_still_refits() -> None:
    order = ArimaOrder(
        order=(1, 0, 1),
        seasonal_order=(1, 1, 0),
        include_mean=False,
        include_drift=True,
    )

    forecast = order.arima().fit(NONSTATIONARY_CSS_WINDOW).predict(h=4)["mean"]

    assert np.isfinite(forecast).all()


def test_an_order_is_searched_once_per_company_and_history(
    panels: dict[str, pd.DataFrame], monkeypatch: pytest.MonkeyPatch
) -> None:
    searched: list[int] = []
    search = AutoARIMA.fit

    def counted(
        self: AutoARIMA, y: np.ndarray, X: np.ndarray | None = None
    ) -> AutoARIMA:
        searched.append(len(y))
        return cast("AutoARIMA", search(self, y, X=X))

    monkeypatch.setattr(AutoARIMA, "fit", counted)
    orders = OrderSelection(panels, selection_origin=SELECTION_ORIGIN)
    histories = [None, 20]

    for _ in range(2):
        for ticker in panels:
            for history in histories:
                orders.order(ticker, model=SARIMAX, variable=REVENUE, history=history)

    # Two companies: 30 quarters up to the selection origin less the first,
    # which has no lagged regressor, and the last 20.
    assert sorted(searched) == [20, 20, 29, 29]


@pytest.mark.parametrize("history", [None, 20])
def test_an_order_reads_no_quarter_after_the_selection_origin(
    panels: dict[str, pd.DataFrame], history: int | None
) -> None:
    rng = np.random.default_rng(11)
    scrambled_after_origin = {
        ticker: panel.assign(**{
            column: panel[column].where(
                panel["date"].le(SELECTION_ORIGIN),
                panel[column] * rng.uniform(0.5, 2.0, len(panel)),
            )
            for column in (REVENUE, *SARIMAX_REGRESSORS)
        })
        for ticker, panel in panels.items()
    }

    orders, orders_after_change = (
        [
            OrderSelection(shown, selection_origin=SELECTION_ORIGIN).order(
                ticker, model=SARIMAX, variable=REVENUE, history=history
            )
            for ticker in panels
        ]
        for shown in (panels, scrambled_after_origin)
    )

    assert orders == orders_after_change
