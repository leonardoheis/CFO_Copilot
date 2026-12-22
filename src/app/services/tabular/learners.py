from collections.abc import Hashable
from itertools import product
from typing import Final, NamedTuple, Protocol, TypedDict, cast

import numpy as np
import pandas as pd
from lightgbm import LGBMRegressor
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.linear_model import ElasticNet, Ridge, enet_path
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from app.services.tabular.config import ElasticNetConfig, LightGbmConfig, RidgeConfig
from app.settings import RANDOM_SEED

CATEGORICAL: Final = ("sector", "target_quarter")


class SharedLightGbmValues(TypedDict):
    objective: str
    random_state: int
    deterministic: bool
    force_row_wise: bool
    n_jobs: int
    verbosity: int


# Every LightGBM fit in NB04, grid or Optuna, so R12 compares like with like.
SHARED_LIGHTGBM_VALUES: Final = SharedLightGbmValues(
    objective="regression_l1",
    random_state=RANDOM_SEED,
    deterministic=True,
    force_row_wise=True,
    # Evaluations run in parallel, so one fit never shares its threads.
    n_jobs=1,
    verbosity=-1,
)


class LightGbmSetting(NamedTuple):
    leaves: int
    minimum_leaf: int
    trees: int
    shrinkage: float


class ElasticNetSetting(NamedTuple):
    l1_ratio: float
    penalty_share: float


class FittedLearner(Protocol):
    """A model trained with one setting; ``converged`` is false if it was cut short."""

    @property
    def converged(self) -> bool: ...

    def predict(self, rows: pd.DataFrame) -> np.ndarray: ...


class Learner[SettingT: Hashable](Protocol):
    """A model family and the settings it can be tuned over (spec R5)."""

    def trial_forecasts(
        self, training: pd.DataFrame, validation: pd.DataFrame
    ) -> dict[SettingT, np.ndarray]:
        """Forecast ``validation`` with every setting, after learning ``training``."""
        ...

    def fit(self, training: pd.DataFrame, setting: SettingT) -> FittedLearner:
        """Train one setting on ``training``."""
        ...


class FittedLightGbm:
    converged: Final = True

    def __init__(
        self, model: LGBMRegressor, features: tuple[str, ...], shrinkage: float
    ) -> None:
        self.model = model
        self.features = features
        self.shrinkage = shrinkage

    def predict(self, rows: pd.DataFrame) -> np.ndarray:
        return self.shrinkage * np.asarray(
            self.model.predict(rows[list(self.features)])
        )


class LightGbmLearner:
    """Boosted trees on absolute error; missing values go in as they are.

    Usage::

        learner = LightGbmLearner(model_features())
        trials = learner.trial_forecasts(training, validation)
        y_hat = learner.fit(training, setting).predict(test)
    """

    def __init__(self, features: tuple[str, ...], config: LightGbmConfig) -> None:
        self._features = features
        self._config = config

    def _trained(
        self, training: pd.DataFrame, *, leaves: int, minimum_leaf: int, trees: int
    ) -> LGBMRegressor:
        model = LGBMRegressor(
            **SHARED_LIGHTGBM_VALUES,
            learning_rate=self._config.learning_rate,
            num_leaves=leaves,
            min_child_samples=minimum_leaf,
            n_estimators=trees,
        )
        return model.fit(training[list(self._features)], training["y"])

    def trial_forecasts(
        self, training: pd.DataFrame, validation: pd.DataFrame
    ) -> dict[LightGbmSetting, np.ndarray]:
        """Forecast with every setting, reading the smaller tree counts off one fit.

        Returns:
            Each setting's forecasts, in the order of ``validation``.
        """
        shown = validation[list(self._features)]
        config = self._config
        trials: dict[LightGbmSetting, np.ndarray] = {}
        for leaves, minimum_leaf in product(config.leaves, config.minimum_leaf):
            model = self._trained(
                training,
                leaves=leaves,
                minimum_leaf=minimum_leaf,
                trees=max(config.trees),
            )
            for trees in config.trees:
                y_hat = np.asarray(model.predict(shown, num_iteration=trees))
                for shrinkage in config.shrinkage:
                    setting = LightGbmSetting(leaves, minimum_leaf, trees, shrinkage)
                    trials[setting] = shrinkage * y_hat
        return trials

    def fit(self, training: pd.DataFrame, setting: LightGbmSetting) -> FittedLightGbm:
        model = self._trained(
            training,
            leaves=setting.leaves,
            minimum_leaf=setting.minimum_leaf,
            trees=setting.trees,
        )
        return FittedLightGbm(model, self._features, setting.shrinkage)


class _LinearDesign:
    """The matrix a linear model reads, with every statistic from the training rows."""

    def __init__(self, training: pd.DataFrame, features: tuple[str, ...]) -> None:
        self._numeric = [name for name in features if name not in CATEGORICAL]
        self._categorical = [name for name in features if name in CATEGORICAL]
        self._transformer = ColumnTransformer([
            (
                "numeric",
                make_pipeline(
                    # A company may never report a feature (UNH's gross margin).
                    SimpleImputer(strategy="median", keep_empty_features=True),
                    StandardScaler(),
                    memory=None,
                ),
                self._numeric,
            ),
            (
                "categorical",
                OneHotEncoder(handle_unknown="ignore", sparse_output=False),
                self._categorical,
            ),
        ]).fit(self._columns(training))

    def _columns(self, rows: pd.DataFrame) -> pd.DataFrame:
        # Flags are booleans, which the imputer refuses.
        numbers = rows[self._numeric].astype(float)
        return pd.concat([numbers, rows[self._categorical]], axis=1)

    def matrix(self, rows: pd.DataFrame) -> np.ndarray:
        return np.asarray(self._transformer.transform(self._columns(rows)))


class _FittedLinear:
    def __init__(
        self,
        design: _LinearDesign,
        *,
        coefficients: np.ndarray,
        intercept: float,
        converged: bool = True,
    ) -> None:
        self._design = design
        self._coefficients = coefficients
        self._intercept = intercept
        self.converged = converged

    def predict(self, rows: pd.DataFrame) -> np.ndarray:
        return cast(
            "np.ndarray",
            self._intercept + self._design.matrix(rows) @ self._coefficients,
        )


class RidgeLearner:
    """Linear regression with an L2 penalty; a setting is the penalty."""

    def __init__(self, features: tuple[str, ...], config: RidgeConfig) -> None:
        self._features = features
        self._penalties = config.penalties

    def trial_forecasts(
        self, training: pd.DataFrame, validation: pd.DataFrame
    ) -> dict[float, np.ndarray]:
        design = _LinearDesign(training, self._features)
        X, shown = design.matrix(training), design.matrix(validation)
        return {
            penalty: np.asarray(
                Ridge(alpha=penalty).fit(X, training["y"]).predict(shown)
            )
            for penalty in self._penalties
        }

    def fit(self, training: pd.DataFrame, setting: float) -> FittedLearner:
        design = _LinearDesign(training, self._features)
        model = Ridge(alpha=setting).fit(design.matrix(training), training["y"])
        return _FittedLinear(
            design, coefficients=model.coef_, intercept=float(model.intercept_)
        )


def _penalty_that_zeroes_everything(
    X: np.ndarray, y: np.ndarray, l1_ratio: float
) -> float:
    correlations = (X - X.mean(axis=0)).T @ (y - y.mean())
    return float(np.abs(correlations).max() / (len(y) * l1_ratio))


class ElasticNetLearner:
    """Linear regression with a mix of L1 and L2 penalties.

    The penalty is tuned as a share of the smallest one that zeroes every
    coefficient, so one grid fits every target and origin.
    """

    def __init__(self, features: tuple[str, ...], config: ElasticNetConfig) -> None:
        self._features = features
        self._config = config

    def trial_forecasts(
        self, training: pd.DataFrame, validation: pd.DataFrame
    ) -> dict[ElasticNetSetting, np.ndarray]:
        design = _LinearDesign(training, self._features)
        X, y = design.matrix(training), training["y"].to_numpy(dtype=float)
        # enet_path fits no intercept, so it is given centred data.
        centre, mean = X.mean(axis=0), y.mean()
        shown = design.matrix(validation) - centre
        trials: dict[ElasticNetSetting, np.ndarray] = {}
        for l1_ratio in self._config.l1_ratios:
            largest = _penalty_that_zeroes_everything(X, y, l1_ratio)
            coefficients = enet_path(
                X - centre,
                y - mean,
                l1_ratio=l1_ratio,
                alphas=largest * np.array(self._config.penalty_shares),
                max_iter=self._config.max_iterations,
            )[1]
            for share, y_hat in zip(
                self._config.penalty_shares,
                (mean + shown @ coefficients).T,
                strict=True,
            ):
                trials[ElasticNetSetting(l1_ratio, share)] = y_hat
        return trials

    def fit(self, training: pd.DataFrame, setting: ElasticNetSetting) -> FittedLearner:
        design = _LinearDesign(training, self._features)
        X, y = design.matrix(training), training["y"].to_numpy(dtype=float)
        largest = _penalty_that_zeroes_everything(X, y, setting.l1_ratio)
        model = ElasticNet(
            alpha=setting.penalty_share * largest,
            l1_ratio=setting.l1_ratio,
            max_iter=self._config.max_iterations,
        ).fit(X, y)
        return _FittedLinear(
            design,
            coefficients=model.coef_,
            intercept=float(model.intercept_),
            converged=int(np.max(model.n_iter_)) < self._config.max_iterations,
        )
