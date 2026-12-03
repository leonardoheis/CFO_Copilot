from typing import cast

import numpy as np
import pytest
from statsforecast.models import AutoARIMA

from app.services.features.transforms import TargetFamily
from app.services.statistical import StatisticalModel, statsforecast_model

YEAR = np.array([-2.0, 5.0, 1.0, 8.0])
# A season that grows with the level: AICc picks multiplicative where allowed.
QUARTERS = np.arange(24)
MULTIPLICATIVE = 100.0 * 1.04**QUARTERS * np.tile([0.6, 1.0, 1.5, 0.9], 6)
# Log revenue from the frozen data. On the 12 quarters statsforecast 2.1.1's
# AutoARIMA raises; on the 8, one ordinary difference forecasts differently.
CRASHING_TWELVE_QUARTERS = np.array([
    9.3084, 9.1549, 9.2440, 9.1226, 9.1668, 9.1924,
    9.3353, 9.3425, 9.4647, 9.4618, 9.5476, 9.5112,
])  # fmt: skip
EIGHT_QUARTERS = np.array([
    9.3473, 9.3839, 9.3287, 9.2505, 9.2194, 9.1847, 9.2081, 9.2245,
])  # fmt: skip


@pytest.mark.parametrize("model", list(StatisticalModel))
def test_each_model_forecasts_the_next_year_of_a_seasonal_series(
    model: StatisticalModel,
) -> None:
    noise = np.random.default_rng(0).normal(0.0, 0.05, 6 * YEAR.size)
    six_years = np.tile(YEAR, 6) + noise

    forecast = (
        statsforecast_model(model, TargetFamily.SIGNED)
        .fit(six_years)
        .predict(h=YEAR.size)["mean"]
    )

    np.testing.assert_allclose(forecast, YEAR, atol=0.1)


# Components: error, trend, season, damping.
@pytest.mark.parametrize(
    ("family", "components"),
    [(TargetFamily.SIGNED, "AAAN"), (TargetFamily.POSITIVE, "MAMN")],
)
def test_a_signed_target_gets_an_additive_ets_even_on_a_positive_window(
    family: TargetFamily, components: str
) -> None:
    ets = statsforecast_model(StatisticalModel.ETS, family)

    fitted = ets.fit(MULTIPLICATIVE).model_

    assert fitted["components"] == components


@pytest.mark.parametrize(
    ("family", "decomposition"),
    [(TargetFamily.SIGNED, "additive"), (TargetFamily.POSITIVE, "multiplicative")],
)
def test_a_signed_target_gets_an_additive_theta_even_on_a_positive_window(
    family: TargetFamily, decomposition: str
) -> None:
    theta = statsforecast_model(StatisticalModel.THETA, family)

    fitted = theta.fit(MULTIPLICATIVE).model_

    assert fitted["decomposition_type"] == decomposition


def test_autoarima_forecasts_a_twelve_quarter_window_its_search_outgrows() -> None:
    autoarima = statsforecast_model(
        StatisticalModel.AUTOARIMA, TargetFamily.POSITIVE, history=12
    )

    forecast = autoarima.fit(CRASHING_TWELVE_QUARTERS).predict(h=4)["mean"]

    assert np.isfinite(forecast).all()


def test_autoarima_may_still_difference_a_twelve_quarter_window_once() -> None:
    autoarima = statsforecast_model(
        StatisticalModel.AUTOARIMA, TargetFamily.POSITIVE, history=12
    )

    fitted = autoarima.fit(CRASHING_TWELVE_QUARTERS).model_

    # arma is (p, q, P, Q, season, d, D).
    assert cast("tuple[int, ...]", fitted["arma"])[5] == 1


@pytest.mark.parametrize("history", [8, None])
def test_autoarima_keeps_its_full_search_on_any_other_window(
    history: int | None,
) -> None:
    autoarima = statsforecast_model(
        StatisticalModel.AUTOARIMA, TargetFamily.POSITIVE, history=history
    )

    forecast = autoarima.fit(EIGHT_QUARTERS).predict(h=4)["mean"]

    plain = AutoARIMA(season_length=4).fit(EIGHT_QUARTERS).predict(h=4)["mean"]
    np.testing.assert_allclose(forecast, plain)
