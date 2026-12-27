from typing import Self, override

import numpy as np
import pandas as pd
import pytest

from app.domain import Forecaster, TargetVariable
from app.services.evaluation import EvaluationError, ForecastTask
from app.services.features import TargetArm
from app.services.neural import (
    CHOOSING_ORIGINS,
    LAST_CHOOSING_TARGET,
    LstmSetting,
    choosing_error,
    lowest_error,
)

QUARTERS = pd.date_range("2010-03-31", "2018-12-31", freq="QE")
TICKERS = ("AAA", "BBB", "CCC")
TASK = ForecastTask(variable=TargetVariable.REVENUE, arm=TargetArm.LOG_DIFF4, horizon=1)
SMALL = LstmSetting(lookback=8, hidden_size=32, learning_rate=0.001, steps=250)
LARGE = LstmSetting(lookback=8, hidden_size=128, learning_rate=0.001, steps=250)
LONG = LstmSetting(lookback=16, hidden_size=32, learning_rate=0.001, steps=250)


class RecordingForecaster(Forecaster):
    """Predicts the last training mean and remembers every row it was given."""

    def __init__(self) -> None:
        self.trained_on: list[pd.DataFrame] = []
        self.tested_on: list[pd.DataFrame] = []

    @override
    def fit(self, train: pd.DataFrame, /) -> Self:
        self.trained_on.append(train)
        return self

    @override
    def predict(
        self, test: pd.DataFrame, /, *, history: int | None = None
    ) -> pd.DataFrame:
        self.tested_on.append(test)
        mean = self.trained_on[-1]["y"].mean()
        return pd.DataFrame({"y_hat": mean}, index=test.index)


class ZeroForecaster(RecordingForecaster):
    """Predicts zero, except for the companies it skips."""

    def __init__(self, *, skipped: tuple[str, ...] = ()) -> None:
        super().__init__()
        self.skipped = skipped

    @override
    def predict(
        self, test: pd.DataFrame, /, *, history: int | None = None
    ) -> pd.DataFrame:
        y_hat = pd.Series(0.0, index=test.index)
        return y_hat.mask(test["ticker"].isin(self.skipped)).to_frame("y_hat")


@pytest.fixture(params=[1, 4])
def dataset(request: pytest.FixtureRequest) -> pd.DataFrame:
    """Build three companies' rows from 2010 to 2018, one or four quarters ahead.

    Returns:
        One row per company and quarter: keys, one feature and the target.
    """
    rows = pd.MultiIndex.from_product(
        [TICKERS, QUARTERS], names=["ticker", "origin_date"]
    ).to_frame(index=False)
    rng = np.random.default_rng(0)
    return rows.assign(
        target_date=rows["origin_date"] + pd.offsets.QuarterEnd(request.param),
        growth_yoy_lag1=rng.normal(size=len(rows)),
        target_level=rng.normal(100.0, 10.0, len(rows)),
        y=rng.normal(size=len(rows)),
    )


def test_only_targets_up_to_2015_are_used(dataset: pd.DataFrame) -> None:
    later = dataset["target_date"].gt(LAST_CHOOSING_TARGET)
    changed = dataset.assign(y=dataset["y"].mask(later, 1_000.0))
    recorder = RecordingForecaster()

    error = choosing_error(recorder, changed)

    seen = pd.concat([*recorder.trained_on, *recorder.tested_on])
    assert error == choosing_error(RecordingForecaster(), dataset)
    assert seen["target_date"].max() == LAST_CHOOSING_TARGET


def test_the_last_eight_origins_are_scored(dataset: pd.DataFrame) -> None:
    recorder = RecordingForecaster()

    choosing_error(recorder, dataset)

    scored = [rows["target_date"].unique().tolist() for rows in recorder.tested_on]
    last_eight = pd.date_range(end="2015-12-31", periods=8, freq="QE")
    assert len(recorder.trained_on) == CHOOSING_ORIGINS
    assert scored == [[quarter] for quarter in last_eight]


def test_the_forecaster_is_not_shown_the_answers(dataset: pd.DataFrame) -> None:
    recorder = RecordingForecaster()

    choosing_error(recorder, dataset)

    shown = {column for rows in recorder.tested_on for column in rows.columns}
    assert shown == set(dataset.columns) - {"y", "target_level"}


def test_the_error_is_the_mean_over_all_rows(dataset: pd.DataFrame) -> None:
    # One company misses a quarter, so a mean of the origins' means would differ.
    gap = dataset["ticker"].eq("AAA") & dataset["target_date"].eq("2015-06-30")
    uneven = dataset.assign(y=dataset["y"].mask(gap))

    error = choosing_error(ZeroForecaster(), uneven)

    scored = uneven[uneven["target_date"].between("2014-03-31", "2015-12-31")]
    assert error == pytest.approx(scored["y"].abs().mean())


def test_a_missing_forecast_is_refused(dataset: pd.DataFrame) -> None:
    forecaster = ZeroForecaster(skipped=("BBB",))

    with pytest.raises(EvaluationError, match="8 of 24 rows have no forecast"):
        choosing_error(forecaster, dataset)


def test_the_lowest_error_wins_and_a_tie_goes_to_the_first() -> None:
    errors = {SMALL: 0.3, LARGE: 0.1, LONG: 0.1}

    chosen = lowest_error(TASK, errors)

    assert (chosen.variable, chosen.horizon) == (TASK.variable, TASK.horizon)
    assert (chosen.setting, chosen.mae) == (LARGE, errors[LARGE])
