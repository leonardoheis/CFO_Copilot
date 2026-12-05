from typing import cast

import numpy as np
import pandas as pd
import pytest
from statsforecast.models import AutoARIMA

from app.domain import TargetVariable
from app.services.statistical import (
    SARIMAX_REGRESSORS,
    OrderSelection,
    lagged_regressors,
)

REVENUE = TargetVariable.REVENUE
QUARTERS = pd.date_range("2020-03-31", periods=20, freq="QE")
ORIGIN_POSITION = 15
ORIGIN = QUARTERS[ORIGIN_POSITION]
HORIZONS = [1, 2, 3, 4]
SELECTION_QUARTERS = pd.date_range("2010-03-31", periods=40, freq="QE")
SELECTION_ORIGIN = SELECTION_QUARTERS[29]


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


def test_a_refit_of_the_selected_order_reproduces_autoarimas_forecast(
    panels: dict[str, pd.DataFrame],
) -> None:
    panel = panels["AAA"]
    # The panel's first quarter has no lagged regressor, so the window starts after it.
    window = panel[panel["date"].le(SELECTION_ORIGIN)].iloc[1:]
    y = np.log(window[REVENUE].to_numpy())
    x = lagged_regressors(
        panel, quarters=pd.DatetimeIndex(window["date"]), horizon=1
    ).to_numpy()
    next_x = lagged_regressors(
        panel,
        quarters=pd.DatetimeIndex([SELECTION_ORIGIN + pd.offsets.QuarterEnd(1)]),
        horizon=1,
    ).to_numpy()
    orders = OrderSelection(panels, selection_origin=SELECTION_ORIGIN)

    refit = orders.order("AAA", variable=REVENUE, history=None).arima().fit(y, X=x)

    autoarima = AutoARIMA(season_length=4).fit(y, X=x)
    np.testing.assert_allclose(
        refit.predict(h=1, X=next_x)["mean"], autoarima.predict(h=1, X=next_x)["mean"]
    )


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
                orders.order(ticker, variable=REVENUE, history=history)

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
                ticker, variable=REVENUE, history=history
            )
            for ticker in panels
        ]
        for shown in (panels, scrambled_after_origin)
    )

    assert orders == orders_after_change
