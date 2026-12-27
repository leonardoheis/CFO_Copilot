from collections.abc import Callable
from functools import partial
from itertools import count
from pathlib import Path
from typing import ClassVar, NamedTuple, Self, override
from unittest.mock import Mock

import pandas as pd
import pytest

from app.data import SweepStore
from app.domain import Forecaster
from app.services.evaluation import (
    EvaluationHarness,
    GroupedForecaster,
    held_out_groups,
)
from tests.services.evaluation.conftest import (
    CALIBRATION_WINDOW,
    N_ORIGINS,
    QUARTERS,
    SEASON,
    TASK,
    Company,
    growing_revenue_panels,
    harness_features,
)

# The 60 companies' sectors (NB05 spec, R4).
SECTOR_SIZES = {
    "Consumer Cyclical": 9,
    "Technology": 9,
    "Healthcare": 9,
    "Industrials": 8,
    "Consumer Defensive": 8,
    "Communication Services": 6,
    "Energy": 5,
    "Materials": 3,
    "Utilities": 3,
}
FOUR_COMPANIES = (
    Company("AAA", "Technology", 1.10),
    Company("BBB", "Energy", 1.05),
    Company("CCC", "Technology", 1.08),
    Company("DDD", "Energy", 1.03),
)
ORIGINS = N_ORIGINS + CALIBRATION_WINDOW
FITS_BEFORE_THE_STOP = 3
MODEL_NUMBERS = count()


class Forecast(NamedTuple):
    """One forecast, the model that made it and the companies it had learned from."""

    model: int
    ticker: str
    origin: pd.Timestamp
    trained_on: frozenset[str]
    history: int | None


class RecordingForecaster(Forecaster):
    # On the class: a model read back from disk is a copy, with its own attributes.
    forecasts: ClassVar[list[Forecast]] = []

    def __init__(self) -> None:
        self._number = next(MODEL_NUMBERS)
        self._trained_on: frozenset[str] = frozenset()

    @override
    def fit(self, train: pd.DataFrame, /) -> Self:
        self._trained_on = frozenset(train["ticker"])
        return self

    @override
    def predict(
        self, test: pd.DataFrame, /, *, history: int | None = None
    ) -> pd.DataFrame:
        self.forecasts.extend(
            Forecast(self._number, ticker, origin, self._trained_on, history)
            for ticker, origin in zip(test["ticker"], test["origin_date"], strict=True)
        )
        return pd.DataFrame({"y_hat": 0.0}, index=test.index)


class StoppedError(Exception):
    """The author stops the notebook."""


class MeanForecaster(Forecaster):
    """Predicts the mean of the rows it learned from."""

    def __init__(self) -> None:
        self._mean = 0.0

    @override
    def fit(self, train: pd.DataFrame, /) -> Self:
        self._mean = train["y"].mean()
        return self

    @override
    def predict(
        self, test: pd.DataFrame, /, *, history: int | None = None
    ) -> pd.DataFrame:
        return pd.DataFrame({"y_hat": self._mean}, index=test.index)


@pytest.fixture
def sixty_companies() -> dict[str, pd.DataFrame]:
    return {
        f"{sector} {number}": pd.DataFrame({"sector": [sector]})
        for sector, size in SECTOR_SIZES.items()
        for number in range(size)
    }


@pytest.fixture
def four_panels() -> dict[str, pd.DataFrame]:
    return growing_revenue_panels(QUARTERS, FOUR_COMPANIES, SEASON)


def test_no_group_has_two_companies_of_one_sector(
    sixty_companies: dict[str, pd.DataFrame],
) -> None:
    sectors = pd.Series({
        ticker: panel["sector"].iloc[0] for ticker, panel in sixty_companies.items()
    })

    groups = held_out_groups(sixty_companies)

    by_group = sectors.groupby(groups)
    assert list(by_group.groups) == list(range(1, 11))
    assert by_group.size().eq(6).all()
    assert by_group.nunique().eq(6).all()


def test_companies_are_dealt_by_sector_then_ticker(
    sixty_companies: dict[str, pd.DataFrame],
) -> None:
    reversed_companies = dict(reversed(sixty_companies.items()))

    groups = held_out_groups(sixty_companies)

    # Six companies come before Consumer Cyclical, so its fifth is dealt eleventh.
    dealt = {
        "Communication Services 0": 1,
        "Communication Services 5": 6,
        "Consumer Cyclical 0": 7,
        "Consumer Cyclical 4": 1,
    }
    assert groups[list(dealt)].to_dict() == dealt
    pd.testing.assert_series_equal(
        held_out_groups(reversed_companies).sort_index(), groups.sort_index()
    )


@pytest.fixture
def groups(four_panels: dict[str, pd.DataFrame]) -> pd.Series:
    return held_out_groups(four_panels, n_groups=2)


@pytest.fixture
def forecasts(
    harness: EvaluationHarness,
    four_panels: dict[str, pd.DataFrame],
    groups: pd.Series,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> list[Forecast]:
    made: list[Forecast] = []
    monkeypatch.setattr(RecordingForecaster, "forecasts", made)
    harness.evaluate_new_companies(
        partial(
            GroupedForecaster,
            RecordingForecaster,
            groups=groups,
            fits=SweepStore(tmp_path),
        ),
        harness_features(four_panels),
        panels=four_panels,
        task=TASK,
    )
    return made


def test_a_fit_never_sees_the_scored_company_s_group(
    forecasts: list[Forecast], groups: pd.Series
) -> None:
    trained_on = {(forecast.ticker, forecast.trained_on) for forecast in forecasts}

    assert groups.to_dict() == {"BBB": 1, "DDD": 2, "AAA": 1, "CCC": 2}
    assert trained_on == {
        ("AAA", frozenset({"CCC", "DDD"})),
        ("BBB", frozenset({"CCC", "DDD"})),
        ("CCC", frozenset({"AAA", "BBB"})),
        ("DDD", frozenset({"AAA", "BBB"})),
    }


def test_a_group_shares_one_fit_at_each_origin(
    forecasts: list[Forecast], groups: pd.Series, tmp_path: Path
) -> None:
    models = {
        (groups[forecast.ticker], forecast.origin, forecast.model)
        for forecast in forecasts
    }

    saved = {path.stem for path in tmp_path.iterdir()}
    assert len(models) == groups.nunique() * ORIGINS
    assert saved == {
        f"group_{group}_{origin:%Y-%m-%d}" for group, origin, _model in models
    }


def test_the_history_reaches_the_model(forecasts: list[Forecast]) -> None:
    histories = {forecast.history for forecast in forecasts}

    assert histories == {8, 12, 20, 40, None}


def test_a_stopped_evaluation_continues_from_its_saved_fits(
    harness: EvaluationHarness,
    four_panels: dict[str, pd.DataFrame],
    groups: pd.Series,
    tmp_path: Path,
) -> None:
    def forecast_with(factory: Callable[[], Forecaster], folder: str) -> pd.DataFrame:
        evaluations = harness.evaluate_new_companies(
            partial(
                GroupedForecaster,
                factory,
                groups=groups,
                fits=SweepStore(tmp_path / folder),
            ),
            harness_features(four_panels),
            panels=four_panels,
            task=TASK,
        )
        return pd.concat(evaluation.scored for evaluation in evaluations)

    whole = forecast_with(MeanForecaster, "whole")
    before_the_stop = [MeanForecaster() for _ in range(FITS_BEFORE_THE_STOP)]
    with pytest.raises(StoppedError):
        forecast_with(Mock(side_effect=[*before_the_stop, StoppedError]), "stopped")
    next_day = Mock(side_effect=MeanForecaster)

    continued = forecast_with(next_day, "stopped")

    fits_in_total = groups.nunique() * ORIGINS
    assert next_day.call_count == fits_in_total - FITS_BEFORE_THE_STOP
    pd.testing.assert_frame_equal(continued, whole)
