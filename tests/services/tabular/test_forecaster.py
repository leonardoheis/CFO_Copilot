from collections.abc import Iterable
from typing import Self

import numpy as np
import pandas as pd
import pytest

from app.domain import TargetVariable
from app.services.evaluation import EvaluationHarness, EvaluationSettings, ForecastTask
from app.services.features import TargetArm, TargetTransformer
from app.services.tabular import (
    Choice,
    Grouping,
    NothingToValidateError,
    RidgeLearner,
    TabularForecaster,
    load_models_config,
)
from app.settings import Settings

REVENUE = TargetVariable.REVENUE
TARGET_QUARTERS = pd.date_range("2018-03-31", periods=12, freq="QE")
LAST_FOUR = set(TARGET_QUARTERS[-4:])


class _Fitted:
    def __init__(self, forecast: float, *, converged: bool) -> None:
        self._forecast = forecast
        self.converged = converged

    def predict(self, rows: pd.DataFrame) -> np.ndarray:
        return np.full(len(rows), self._forecast)


class ConstantLearner:
    """Forecasts its setting; remembers every frame it was given."""

    def __init__(
        self,
        settings: Iterable[float],
        *,
        unconverged_sectors: frozenset[str] = frozenset(),
    ) -> None:
        self._settings = tuple(settings)
        self._unconverged_sectors = unconverged_sectors
        self.trial_training: list[pd.DataFrame] = []
        self.validations: list[pd.DataFrame] = []
        self.fitted: list[pd.DataFrame] = []

    def trial_forecasts(
        self, training: pd.DataFrame, validation: pd.DataFrame
    ) -> dict[float, np.ndarray]:
        self.trial_training.append(training)
        self.validations.append(validation)
        return {
            setting: np.full(len(validation), setting) for setting in self._settings
        }

    def fit(self, training: pd.DataFrame, setting: float) -> _Fitted:
        self.fitted.append(training)
        converged = not training["sector"].isin(self._unconverged_sectors).any()
        return _Fitted(setting, converged=converged)


class MeanLearner(ConstantLearner):
    """Forecasts the mean target of its training rows."""

    def __init__(self) -> None:
        super().__init__((0.0,))

    def fit(self, training: pd.DataFrame, setting: float) -> _Fitted:
        super().fit(training, setting)
        return _Fitted(float(training["y"].mean()), converged=True)


def _training_rows(
    sectors: dict[str, str], y: dict[str, float] | None = None
) -> pd.DataFrame:
    rng = np.random.default_rng(0)
    return pd.DataFrame([
        {
            "ticker": ticker,
            "sector": sector,
            "origin_date": quarter - pd.offsets.QuarterEnd(1),
            "target_date": quarter,
            "growth_yoy_lag1": rng.normal(),
            "y": (y or {}).get(ticker, 0.0),
        }
        for ticker, sector in sectors.items()
        for quarter in TARGET_QUARTERS
    ])


def _test_rows(sectors: dict[str, str]) -> pd.DataFrame:
    return pd.DataFrame({
        "ticker": list(sectors),
        "sector": list(sectors.values()),
        "origin_date": TARGET_QUARTERS[-1],
        "growth_yoy_lag1": 0.0,
    })


def test_the_last_four_target_quarters_validate() -> None:
    train = _training_rows({"AAA": "Energy", "BBB": "Technology"})
    learner = ConstantLearner((0.0,))

    TabularForecaster(learner, choices=[]).fit(train)

    assert len(learner.validations) == len(learner.fitted) == 1
    assert set(learner.validations[0]["target_date"]) == LAST_FOUR
    assert not set(learner.trial_training[0]["target_date"]) & LAST_FOUR
    assert len(learner.fitted[0]) == len(train)


def test_the_setting_with_the_lowest_pooled_error_wins() -> None:
    sectors = {"E1": "Energy", "E2": "Energy", "E3": "Energy", "T1": "Technology"}
    train = _training_rows(sectors, y={"T1": 1.0})
    choices: list[Choice] = []
    # Energy prefers 0 and Technology 1; Energy has three times the rows.
    forecaster = TabularForecaster(
        ConstantLearner((1.0, 0.0)), grouping=Grouping.SECTOR, choices=choices
    )

    y_hat = forecaster.fit(train).predict(_test_rows(sectors))["y_hat"]

    assert y_hat.tolist() == [0.0, 0.0, 0.0, 0.0]
    assert [choice.setting for choice in choices] == [0.0]


def test_a_tie_goes_to_the_first_candidate() -> None:
    sectors = {"E1": "Energy", "T1": "Technology"}
    train = _training_rows(sectors, y={"T1": 1.0})
    choices: list[Choice] = []
    forecaster = TabularForecaster(
        ConstantLearner((1.0, 0.0)), grouping=Grouping.SECTOR, choices=choices
    )

    forecaster.fit(train)

    assert [choice.setting for choice in choices] == [1.0]


def test_each_company_is_forecast_by_its_own_group() -> None:
    sectors = {"E1": "Energy", "T1": "Technology"}
    train = _training_rows(sectors, y={"T1": 10.0})
    # A company the model never trained on takes its sector from its rows.
    shown = _test_rows({**sectors, "NEW": "Technology"})

    forecaster = TabularForecaster(
        MeanLearner(), choices=[], grouping=Grouping.SECTOR
    ).fit(train)

    assert forecaster.predict(shown)["y_hat"].tolist() == [0.0, 10.0, 10.0]


def test_a_non_finite_forecast_is_missing() -> None:
    sectors = {"AAA": "Energy"}
    forecaster = TabularForecaster(ConstantLearner((np.inf,)), choices=[])

    y_hat = forecaster.fit(_training_rows(sectors)).predict(_test_rows(sectors))

    assert y_hat["y_hat"].isna().all()


def test_each_fit_records_its_choice() -> None:
    sectors = {"E1": "Energy", "E2": "Energy", "T1": "Technology"}
    train = _training_rows(sectors)
    choices: list[Choice] = []
    learner = ConstantLearner((1.0, 0.0), unconverged_sectors=frozenset({"Technology"}))

    TabularForecaster(learner, grouping=Grouping.SECTOR, choices=choices).fit(train)

    assert choices == [
        Choice(
            origin=TARGET_QUARTERS[-1],
            training_rows=len(train),
            setting=0.0,
            converged=False,
        )
    ]


def test_training_of_four_quarters_or_fewer_is_refused() -> None:
    train = _training_rows({"AAA": "Energy"})
    four_quarters = train[train["target_date"].isin(LAST_FOUR)]

    with pytest.raises(NothingToValidateError, match="2020-12-31"):
        TabularForecaster(ConstantLearner((0.0,)), choices=[]).fit(four_quarters)


QUARTERS = pd.date_range("2016-03-31", periods=28, freq="QE")
TASK = ForecastTask(variable=REVENUE, arm=TargetArm.LOG_DIFF4, horizon=1)
FEATURES = ("growth_yoy_lag1", "growth_yoy_lag5", "sector")
RIDGE = load_models_config(Settings.MODELS_CONFIG_PATH).ridge


@pytest.fixture
def harness() -> EvaluationHarness:
    return EvaluationHarness(
        settings=EvaluationSettings(
            n_origins=4, calibration_window=10, interval_levels=(0.5, 0.8)
        )
    )


@pytest.fixture
def panels() -> dict[str, pd.DataFrame]:
    rng = np.random.default_rng(0)
    season = np.tile([1.0, 1.2, 1.1, 1.3], len(QUARTERS) // 4)
    return {
        ticker: pd.DataFrame({
            "ticker": ticker,
            "sector": sector,
            "date": QUARTERS,
            REVENUE: 100.0
            * season
            * growth ** (np.arange(len(QUARTERS)) / 4)
            * np.exp(rng.normal(0.0, 0.01, len(QUARTERS))),
        })
        for ticker, sector, growth in (
            ("AAA", "Technology", 1.10),
            ("BBB", "Energy", 1.05),
            ("CCC", "Energy", 0.97),
        )
    }


@pytest.fixture
def dataset(panels: dict[str, pd.DataFrame]) -> pd.DataFrame:
    transformer = TargetTransformer(arm=TASK.arm, horizon=TASK.horizon)
    return pd.concat(
        [
            pd.DataFrame({
                "ticker": panel["ticker"],
                "sector": panel["sector"],
                "origin_date": panel["date"],
                "target_date": panel["date"] + pd.offsets.QuarterEnd(1),
                "growth_yoy_lag1": panel[REVENUE].pct_change(4),
                # Blanked at H = 8, though the training rows have it.
                "growth_yoy_lag5": panel[REVENUE].pct_change(4).shift(4),
                "target_level": panel[REVENUE].shift(-1),
                "y": transformer.make(panel[REVENUE], revenue=panel[REVENUE]),
            })
            for panel in panels.values()
        ],
        ignore_index=True,
    )


def test_both_protocols_score_every_row(
    harness: EvaluationHarness,
    panels: dict[str, pd.DataFrame],
    dataset: pd.DataFrame,
) -> None:
    def ridge() -> TabularForecaster[float]:
        return TabularForecaster(RidgeLearner(FEATURES, RIDGE), choices=[])

    protocol_a = harness.evaluate(ridge(), dataset, panels=panels, task=TASK)
    protocol_b = harness.evaluate_new_companies(
        ridge, dataset, panels=panels, task=TASK
    )

    assert protocol_b[0].history == min(EvaluationSettings().histories)
    for evaluation in (protocol_a, *protocol_b):
        assert evaluation.scored["y_hat_scaled"].notna().all()


class _ScoredTickers:
    """A fold's forecaster that remembers which companies it was asked to score."""

    def __init__(self) -> None:
        self.learner = MeanLearner()
        self.scored: set[str] = set()
        self._forecaster = TabularForecaster(self.learner, choices=[])

    def fit(self, train: pd.DataFrame, /) -> Self:
        self._forecaster.fit(train)
        return self

    def predict(
        self, test: pd.DataFrame, /, *, history: int | None = None
    ) -> pd.DataFrame:
        self.scored |= set(test["ticker"])
        return self._forecaster.predict(test, history=history)


def test_a_held_out_company_never_reaches_a_learner(
    harness: EvaluationHarness,
    panels: dict[str, pd.DataFrame],
    dataset: pd.DataFrame,
) -> None:
    folds: list[_ScoredTickers] = []

    def fold() -> _ScoredTickers:
        folds.append(_ScoredTickers())
        return folds[-1]

    harness.evaluate_new_companies(fold, dataset, panels=panels, task=TASK)

    assert folds
    for scored in folds:
        frames = [
            *scored.learner.trial_training,
            *scored.learner.validations,
            *scored.learner.fitted,
        ]
        assert frames
        seen = set(pd.concat(frames)["ticker"])
        assert scored.scored
        assert not seen & scored.scored
