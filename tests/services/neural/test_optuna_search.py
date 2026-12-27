from pathlib import Path
from unittest.mock import Mock

import pytest

from app.data import SweepStore
from app.services.evaluation import EvaluationError
from app.services.neural import LstmSetting
from app.services.neural.optuna_search import optuna_errors
from app.services.tabular import LstmOptunaConfig

SEARCH = LstmOptunaConfig(
    trials=50,
    lookback=(4, 24),
    hidden_size=(16, 128),
    learning_rate=(0.0001, 0.1),
    steps=(250, 2000),
)
TRIES_BEFORE_THE_STOP = 12
# TPE makes its first ten tries at random, before it learns.
RANDOM_TRIES = 10


class StoppedError(Exception):
    """The author stops the notebook."""


def made_up_error(setting: LstmSetting) -> float:
    """Stand in for an LSTM's error, lowest at a setting inside the ranges.

    Returns:
        A number that depends on every value of the setting.
    """
    return (
        abs(setting.learning_rate - 0.004) * 50
        + abs(setting.lookback - 11) / 20
        + abs(setting.hidden_size - 60) / 200
        + abs(setting.steps - 700) / 3000
    )


def test_every_try_is_inside_its_range(tmp_path: Path) -> None:
    errors = optuna_errors(made_up_error, search=SEARCH, tries=SweepStore(tmp_path))

    outside = [
        (name, value)
        for setting in errors
        for name, value in setting
        if not min(getattr(SEARCH, name)) <= value <= max(getattr(SEARCH, name))
    ]
    assert not outside


def test_the_search_makes_all_its_tries(tmp_path: Path) -> None:
    errors = optuna_errors(made_up_error, search=SEARCH, tries=SweepStore(tmp_path))

    assert len(errors) == SEARCH.trials
    assert errors == {setting: made_up_error(setting) for setting in errors}


def test_the_search_learns_from_the_errors(tmp_path: Path) -> None:
    errors = optuna_errors(
        made_up_error, search=SEARCH, tries=SweepStore(tmp_path / "errors")
    )
    opposite = optuna_errors(
        lambda setting: -made_up_error(setting),
        search=SEARCH,
        tries=SweepStore(tmp_path / "opposite"),
    )

    tried, tried_for_the_opposite = list(errors), list(opposite)
    assert tried[:RANDOM_TRIES] == tried_for_the_opposite[:RANDOM_TRIES]
    assert not set(tried[RANDOM_TRIES:]) & set(tried_for_the_opposite[RANDOM_TRIES:])


def test_a_stopped_search_continues_as_if_it_never_stopped(tmp_path: Path) -> None:
    whole = optuna_errors(
        made_up_error, search=SEARCH, tries=SweepStore(tmp_path / "whole")
    )
    tries = SweepStore(tmp_path / "stopped")
    before_the_stop = list(whole.values())[:TRIES_BEFORE_THE_STOP]
    with pytest.raises(StoppedError):
        optuna_errors(
            Mock(side_effect=[*before_the_stop, StoppedError]),
            search=SEARCH,
            tries=tries,
        )
    next_day = Mock(side_effect=made_up_error)

    continued = optuna_errors(next_day, search=SEARCH, tries=tries)

    assert next_day.call_count == SEARCH.trials - TRIES_BEFORE_THE_STOP
    assert list(continued.items()) == list(whole.items())


def test_a_saved_try_with_another_setting_is_refused(tmp_path: Path) -> None:
    tries = SweepStore(tmp_path)
    optuna_errors(made_up_error, search=SEARCH, tries=tries)
    longer = SEARCH.model_copy(update={"lookback": (30, 40)})

    with pytest.raises(EvaluationError, match="try_00 was saved for another setting"):
        optuna_errors(made_up_error, search=longer, tries=tries)
