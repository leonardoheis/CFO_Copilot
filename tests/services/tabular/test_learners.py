from typing import Any

import numpy as np
import pandas as pd
import pytest
from sklearn.exceptions import ConvergenceWarning

from app.services.tabular import (
    ElasticNetLearner,
    ElasticNetSetting,
    Learner,
    LightGbmLearner,
    LightGbmSetting,
    RidgeLearner,
    load_models_config,
)
from app.settings import Settings

FEATURES = ("growth", "margin", "sector", "target_quarter", "covid")
CONFIG = load_models_config(Settings.MODELS_CONFIG_PATH)
N_ROWS = 400
N_TRAINING = 300
SETTINGS: list[tuple[Learner[Any], Any]] = [
    (
        LightGbmLearner(FEATURES, CONFIG.lightgbm),
        LightGbmSetting(leaves=7, minimum_leaf=20, trees=50, shrinkage=0.5),
    ),
    (RidgeLearner(FEATURES, CONFIG.ridge), 10.0),
    (
        ElasticNetLearner(FEATURES, CONFIG.elasticnet),
        ElasticNetSetting(l1_ratio=0.5, penalty_share=0.0264),
    ),
]
every_learner = pytest.mark.parametrize(
    ("learner", "setting"), SETTINGS, ids=["lightgbm", "ridge", "elasticnet"]
)


@pytest.fixture
def rows() -> pd.DataFrame:
    rng = np.random.default_rng(0)
    growth = rng.normal(0.0, 1.0, N_ROWS)
    margin = rng.normal(5.0, 1.0, N_ROWS)
    sector = rng.choice(["Energy", "Technology"], N_ROWS)
    sector_effect = np.where(sector == "Technology", 1.0, 0.0)
    return pd.DataFrame({
        "growth": growth,
        "margin": np.where(rng.binomial(1, 0.1, N_ROWS), np.nan, margin),
        "sector": pd.Categorical(sector),
        "target_quarter": rng.integers(1, 5, N_ROWS),
        "covid": rng.binomial(1, 0.1, N_ROWS).astype(bool),
        "y": 2.0 * growth + sector_effect + rng.normal(0.0, 0.1, N_ROWS),
    })


def _lowest_error(learner: Learner[Any], rows: pd.DataFrame) -> float:
    training, validation = rows.iloc[:N_TRAINING], rows.iloc[N_TRAINING:]
    trials = learner.trial_forecasts(training, validation)
    return min(
        float((validation["y"] - y_hat).abs().mean()) for y_hat in trials.values()
    )


def test_lightgbm_learns_a_threshold_a_line_cannot(rows: pd.DataFrame) -> None:
    far_from_zero = rows["growth"].abs().gt(1.0)
    stepped = rows.assign(y=np.where(far_from_zero, 1.0, -1.0))
    half_of_predicting_zero = 0.5

    lightgbm = LightGbmLearner(FEATURES, CONFIG.lightgbm)
    ridge = RidgeLearner(FEATURES, CONFIG.ridge)

    assert _lowest_error(lightgbm, stepped) < half_of_predicting_zero
    assert _lowest_error(ridge, stepped) > half_of_predicting_zero


@pytest.mark.parametrize(
    "learner",
    [
        RidgeLearner(FEATURES, CONFIG.ridge),
        ElasticNetLearner(FEATURES, CONFIG.elasticnet),
    ],
)
def test_the_linear_models_learn_a_linear_effect(
    learner: Learner[Any], rows: pd.DataFrame
) -> None:
    predicting_zero = float(rows["y"].iloc[N_TRAINING:].abs().mean())

    assert _lowest_error(learner, rows) < predicting_zero / 2


def test_each_learner_tries_its_whole_grid(rows: pd.DataFrame) -> None:
    training, validation = rows.iloc[:N_TRAINING], rows.iloc[N_TRAINING:]
    lightgbm, ridge, elasticnet = CONFIG.lightgbm, CONFIG.ridge, CONFIG.elasticnet
    local = lightgbm.model_copy(update={"minimum_leaf": (5, 20)})
    learners = (*(learner for learner, _ in SETTINGS), LightGbmLearner(FEATURES, local))

    counts = [
        len(learner.trial_forecasts(training, validation)) for learner in learners
    ]

    lightgbm_count = (
        len(lightgbm.leaves) * len(lightgbm.trees) * len(lightgbm.shrinkage)
    )
    assert counts == [
        lightgbm_count,
        len(ridge.penalties),
        len(elasticnet.l1_ratios) * len(elasticnet.penalty_shares),
        lightgbm_count * 2,
    ]


def test_a_smaller_shrinkage_scales_the_forecast(rows: pd.DataFrame) -> None:
    training, validation = rows.iloc[:N_TRAINING], rows.iloc[N_TRAINING:]
    full = LightGbmSetting(leaves=7, minimum_leaf=20, trees=50, shrinkage=1.0)

    trials = LightGbmLearner(FEATURES, CONFIG.lightgbm).trial_forecasts(
        training, validation
    )

    np.testing.assert_array_equal(
        trials[full._replace(shrinkage=0.5)], trials[full] * 0.5
    )


@every_learner
def test_a_trial_matches_a_fit_of_its_setting(
    learner: Learner[Any], setting: Any, rows: pd.DataFrame
) -> None:
    training, validation = rows.iloc[:N_TRAINING], rows.iloc[N_TRAINING:]
    trials = learner.trial_forecasts(training, validation)
    nearest = min(trials, key=lambda tried: np.abs(np.subtract(tried, setting)).sum())

    fitted = learner.fit(training, nearest)

    assert fitted.predict(validation) == pytest.approx(trials[nearest], abs=1e-3)
    assert fitted.converged


@every_learner
def test_a_trial_never_sees_the_validation_targets(
    learner: Learner[Any], setting: Any, rows: pd.DataFrame
) -> None:
    training, validation = rows.iloc[:N_TRAINING], rows.iloc[N_TRAINING:]

    trials = learner.trial_forecasts(training, validation)
    blind = learner.trial_forecasts(training, validation.drop(columns="y"))

    assert np.isfinite(learner.fit(training, setting).predict(validation)).all()
    for tried, y_hat in trials.items():
        np.testing.assert_array_equal(y_hat, blind[tried])


@pytest.mark.parametrize(
    ("learner", "setting"), SETTINGS[1:], ids=["ridge", "elasticnet"]
)
def test_the_linear_models_fill_with_the_training_median(
    learner: Learner[Any], setting: Any, rows: pd.DataFrame
) -> None:
    training = rows.iloc[:N_TRAINING].assign(y=lambda known: known["margin"].fillna(0))
    unknown = rows.iloc[N_TRAINING:].assign(margin=np.nan)
    filled = unknown.assign(margin=training["margin"].median())
    fitted = learner.fit(training, setting)

    # Beside rows with other margins, so a median of these rows would differ.
    beside_others = pd.concat([unknown, rows.iloc[:50].assign(margin=100.0)])
    y_hat = fitted.predict(beside_others)[: len(unknown)]

    assert y_hat == pytest.approx(fitted.predict(filled))


@pytest.mark.filterwarnings("error")
@every_learner
def test_a_feature_missing_in_every_row_is_accepted(
    learner: Learner[Any], setting: Any, rows: pd.DataFrame
) -> None:
    without_margin = rows.assign(margin=np.nan)
    training = without_margin.iloc[:N_TRAINING]
    validation = without_margin.iloc[N_TRAINING:]

    trials = learner.trial_forecasts(training, validation)
    y_hat = learner.fit(training, setting).predict(validation)

    assert np.isfinite(y_hat).all()
    assert all(np.isfinite(trial).all() for trial in trials.values())


@every_learner
def test_an_unseen_sector_is_forecast(
    learner: Learner[Any], setting: Any, rows: pd.DataFrame
) -> None:
    training = rows[rows["sector"].eq("Energy") & rows["target_quarter"].ne(4)]
    unseen = rows[rows["sector"].eq("Technology") & rows["target_quarter"].eq(4)]

    y_hat = learner.fit(training, setting).predict(unseen)

    assert len(y_hat) == len(unseen) > 0
    assert np.isfinite(y_hat).all()


def test_a_penalty_share_of_one_keeps_only_the_mean(rows: pd.DataFrame) -> None:
    only_the_mean = ElasticNetSetting(l1_ratio=0.5, penalty_share=1.0)

    fitted = ElasticNetLearner(FEATURES, CONFIG.elasticnet).fit(rows, only_the_mean)

    assert fitted.predict(rows) == pytest.approx(rows["y"].mean())


def test_a_fit_that_runs_out_of_iterations_says_so(rows: pd.DataFrame) -> None:
    one_iteration = CONFIG.elasticnet.model_copy(update={"max_iterations": 1})
    # Two nearly equal features take the solver many passes to share out.
    nearly_equal = rows.assign(margin=rows["growth"] + 0.01 * rows["margin"])
    setting = ElasticNetSetting(l1_ratio=0.5, penalty_share=0.001)

    with pytest.warns(ConvergenceWarning):
        fitted = ElasticNetLearner(FEATURES, one_iteration).fit(nearly_equal, setting)

    assert not fitted.converged
    assert np.isfinite(fitted.predict(nearly_equal)).all()
