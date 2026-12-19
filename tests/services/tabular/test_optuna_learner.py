from itertools import product

import numpy as np
import pandas as pd

from app.services.tabular import load_models_config
from app.services.tabular.optuna_learner import OptunaLightGbmLearner
from app.settings import Settings

FEATURES = ("growth", "margin", "sector", "target_quarter", "covid")
CONFIG = load_models_config(Settings.MODELS_CONFIG_PATH)
TRIALS = 3
N_TRAINING = 300
LEARNER = OptunaLightGbmLearner(
    FEATURES,
    CONFIG.lightgbm,
    CONFIG.lightgbm_optuna_check.model_copy(update={"trials": TRIALS}),
)


def test_every_trial_offers_every_tree_count_and_shrinkage(rows: pd.DataFrame) -> None:
    training, validation = rows.iloc[:N_TRAINING], rows.iloc[N_TRAINING:]

    trials = LEARNER.trial_forecasts(training, validation)

    pairs = set(product(CONFIG.lightgbm.trees, CONFIG.lightgbm.shrinkage))
    assert len(trials) == TRIALS * len(pairs)
    assert {(setting.trees, setting.shrinkage) for setting in trials} == pairs
    assert all(len(forecast) == len(validation) for forecast in trials.values())


def test_the_search_is_repeatable(rows: pd.DataFrame) -> None:
    training, validation = rows.iloc[:N_TRAINING], rows.iloc[N_TRAINING:]

    first = LEARNER.trial_forecasts(training, validation)
    second = LEARNER.trial_forecasts(training, validation)

    assert list(first) == list(second)
    for setting, forecast in first.items():
        np.testing.assert_array_equal(forecast, second[setting])


def test_a_trial_matches_a_fit_of_its_setting(rows: pd.DataFrame) -> None:
    training, validation = rows.iloc[:N_TRAINING], rows.iloc[N_TRAINING:]
    trials = LEARNER.trial_forecasts(training, validation)
    # Fewer trees than the trial's fit, and a shrinkage that changes the forecast.
    setting = next(
        setting
        for setting in trials
        if setting.trees == min(CONFIG.lightgbm.trees) and setting.shrinkage < 1
    )

    fitted = LEARNER.fit(training, setting)

    np.testing.assert_allclose(fitted.predict(validation), trials[setting])
