import numpy as np
import pandas as pd
import pytest

from app.services.tabular import (
    LightGbmLearner,
    LightGbmSetting,
    contributions,
    load_models_config,
)
from app.services.tabular.learners import FittedLightGbm
from app.settings import Settings

FEATURES = ("growth", "constant", "sector")
CONFIG = load_models_config(Settings.MODELS_CONFIG_PATH)
N_ROWS = 200


@pytest.fixture
def rows() -> pd.DataFrame:
    rng = np.random.default_rng(0)
    growth = rng.normal(0.0, 1.0, N_ROWS)
    sector = rng.choice(["Energy", "Technology"], N_ROWS)
    return pd.DataFrame({
        "growth": growth,
        "constant": 1.0,
        "sector": pd.Categorical(sector),
        "y": 2.0 * growth + np.where(sector == "Technology", 1.0, 0.0),
    })


@pytest.fixture
def fitted(rows: pd.DataFrame) -> FittedLightGbm:
    setting = LightGbmSetting(leaves=7, minimum_leaf=20, trees=50, shrinkage=0.5)
    return LightGbmLearner(FEATURES, CONFIG.lightgbm).fit(rows, setting)


def test_contributions_and_the_base_value_sum_to_the_forecast(
    fitted: FittedLightGbm, rows: pd.DataFrame
) -> None:
    explained = contributions(fitted, rows)

    assert list(explained.columns) == [*FEATURES, "base_value"]
    np.testing.assert_allclose(explained.sum(axis=1), fitted.predict(rows))


def test_a_feature_the_model_ignores_contributes_nothing(
    fitted: FittedLightGbm, rows: pd.DataFrame
) -> None:
    explained = contributions(fitted, rows)

    assert explained["constant"].eq(0.0).all()
    assert explained["growth"].ne(0.0).any()
