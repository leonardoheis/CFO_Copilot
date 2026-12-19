from typing import NamedTuple

import numpy as np
import optuna
import pandas as pd
from lightgbm import LGBMRegressor
from optuna.samplers import TPESampler
from sklearn.metrics import mean_absolute_error

from app.services.tabular.config import LightGbmConfig, LightGbmOptunaConfig
from app.services.tabular.learners import SHARED_LIGHTGBM_VALUES, FittedLightGbm
from app.settings import RANDOM_SEED

# Otherwise every trial logs a line: 50 per fit, thousands per run.
optuna.logging.set_verbosity(optuna.logging.WARNING)


class OptunaSetting(NamedTuple):
    leaves: int
    learning_rate: float
    minimum_leaf: int
    feature_share: float
    row_share: float
    l1: float
    l2: float
    trees: int
    shrinkage: float


class OptunaLightGbmLearner:
    """TPE's search over the values the grid fixes, for spec R12's check only.

    Usage::

        learner = OptunaLightGbmLearner(features, config.lightgbm,
                                        config.lightgbm_optuna_check)
        forecaster = TabularForecaster(learner, choices=choices)
    """

    def __init__(
        self,
        features: tuple[str, ...],
        grid: LightGbmConfig,
        search: LightGbmOptunaConfig,
    ) -> None:
        self._features = features
        self._grid = grid
        self._search = search

    def _trained(self, training: pd.DataFrame, setting: OptunaSetting) -> LGBMRegressor:
        model = LGBMRegressor(
            **SHARED_LIGHTGBM_VALUES,
            learning_rate=setting.learning_rate,
            num_leaves=setting.leaves,
            min_child_samples=setting.minimum_leaf,
            n_estimators=setting.trees,
            colsample_bytree=setting.feature_share,
            subsample=setting.row_share,
            # Rows are drawn again for every tree.
            subsample_freq=1,
            reg_alpha=setting.l1,
            reg_lambda=setting.l2,
        )
        return model.fit(training[list(self._features)], training["y"])

    def trial_forecasts(
        self, training: pd.DataFrame, validation: pd.DataFrame
    ) -> dict[OptunaSetting, np.ndarray]:
        """Run the search; each trial offers every tree count and shrinkage.

        Returns:
            Every trial's forecasts of ``validation``, one per tree count and
            shrinkage, read off the trial's one fit with the most trees.
        """
        shown = validation[list(self._features)]
        grid, search = self._grid, self._search
        trials: dict[OptunaSetting, np.ndarray] = {}

        def lowest_error(trial: optuna.Trial) -> float:
            largest = OptunaSetting(
                leaves=trial.suggest_int("leaves", *search.leaves, log=True),
                learning_rate=trial.suggest_float(
                    "learning_rate", *search.learning_rate, log=True
                ),
                minimum_leaf=trial.suggest_int(
                    "minimum_leaf", *search.minimum_leaf, log=True
                ),
                feature_share=trial.suggest_float(
                    "feature_share", *search.feature_share
                ),
                row_share=trial.suggest_float("row_share", *search.row_share),
                l1=trial.suggest_float("l1", *search.l1, log=True),
                l2=trial.suggest_float("l2", *search.l2, log=True),
                trees=max(grid.trees),
                shrinkage=1.0,
            )
            model = self._trained(training, largest)
            errors: list[float] = []
            for trees in grid.trees:
                y_hat = np.asarray(model.predict(shown, num_iteration=trees))
                for shrinkage in grid.shrinkage:
                    setting = largest._replace(trees=trees, shrinkage=shrinkage)
                    trials[setting] = shrinkage * y_hat
                    error = mean_absolute_error(validation["y"], trials[setting])
                    errors.append(float(error))
            return min(errors)

        study = optuna.create_study(sampler=TPESampler(seed=RANDOM_SEED))
        study.optimize(lowest_error, n_trials=search.trials)
        return trials

    def fit(self, training: pd.DataFrame, setting: OptunaSetting) -> FittedLightGbm:
        model = self._trained(training, setting)
        return FittedLightGbm(model, self._features, setting.shrinkage)
