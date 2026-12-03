import numpy as np
import pytest

from app.services.features.transforms import TargetFamily
from app.services.statistical import StatisticalModel, statsforecast_model

YEAR = np.array([-2.0, 5.0, 1.0, 8.0])
# A season that grows with the level: AICc picks multiplicative where allowed.
QUARTERS = np.arange(24)
MULTIPLICATIVE = 100.0 * 1.04**QUARTERS * np.tile([0.6, 1.0, 1.5, 0.9], 6)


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
