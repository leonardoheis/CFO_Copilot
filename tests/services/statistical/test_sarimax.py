import numpy as np
import pandas as pd
import pytest

from app.services.statistical import SARIMAX_REGRESSORS, lagged_regressors

QUARTERS = pd.date_range("2020-03-31", periods=20, freq="QE")
ORIGIN_POSITION = 15
ORIGIN = QUARTERS[ORIGIN_POSITION]
HORIZONS = [1, 2, 3, 4]


@pytest.fixture
def panel() -> pd.DataFrame:
    """Every regressor's value is the position of its own quarter.

    Returns:
        A 20-quarter panel whose regressor values name the quarter they come from.
    """
    positions = np.arange(len(QUARTERS), dtype=float)
    return pd.DataFrame({"date": QUARTERS} | dict.fromkeys(SARIMAX_REGRESSORS, positions))


@pytest.mark.parametrize("horizon", HORIZONS)
def test_every_value_a_fit_or_forecast_uses_is_known_at_the_origin(
    panel: pd.DataFrame, horizon: int
) -> None:
    fitted_and_forecast = QUARTERS[QUARTERS <= ORIGIN + pd.offsets.QuarterEnd(horizon)]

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

    assert regressors.loc[target_quarter].tolist() == [ORIGIN_POSITION] * 3
