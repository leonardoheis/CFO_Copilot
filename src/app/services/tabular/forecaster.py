from collections.abc import Hashable
from typing import Final, NamedTuple, Self

import numpy as np
import pandas as pd

from app.services.tabular.grouping import Grouping, company_groups
from app.services.tabular.learners import FittedLearner, Learner

VALIDATION_QUARTERS: Final = 4


class NothingToValidateError(Exception):
    """The training rows span too few target quarters to tune on."""


class Choice(NamedTuple):
    """The setting one fit chose, and whether every group's fit converged."""

    origin: pd.Timestamp
    training_rows: int
    setting: Hashable
    converged: bool


class _GroupTrial[SettingT: Hashable](NamedTuple):
    """One group's validation targets, and every setting's forecasts of them."""

    actual: pd.Series
    forecasts: dict[SettingT, np.ndarray]


def _pooled_errors[SettingT: Hashable](
    trials: list[_GroupTrial[SettingT]],
) -> dict[SettingT, float]:
    actual = pd.concat([trial.actual for trial in trials]).to_numpy()
    return {
        setting: float(
            np.abs(
                np.concatenate([trial.forecasts[setting] for trial in trials]) - actual
            ).mean()
        )
        for setting in trials[0].forecasts
    }


class TabularForecaster[SettingT: Hashable]:
    """Tune on the last four training quarters, then refit on all of them (R5).

    Usage::

        choices: list[Choice] = []
        forecaster = TabularForecaster(learner, choices=choices)
        evaluation = harness.evaluate(forecaster, rows, panels=panels, task=task)
    """

    def __init__(
        self,
        learner: Learner[SettingT],
        *,
        choices: list[Choice],
        grouping: Grouping = Grouping.ALL,
    ) -> None:
        self._learner = learner
        self._grouping = grouping
        # Spec R5 keeps every choice; Protocol B's folds share one list.
        self._choices = choices
        self._groups = pd.Series(dtype=str)
        self._fitted: dict[str, FittedLearner] = {}

    def _trials(
        self, train: pd.DataFrame, groups: pd.Series
    ) -> list[_GroupTrial[SettingT]]:
        last_quarters = np.sort(train["target_date"].unique())[-VALIDATION_QUARTERS:]
        validates = train["target_date"].isin(last_quarters)
        trials: list[_GroupTrial[SettingT]] = []
        for _, rows in train.groupby(train["ticker"].map(groups), sort=False):
            trial_training = rows[~validates.loc[rows.index]]
            validation = rows[validates.loc[rows.index]]
            # A group new in the last quarters, or gone before them, cannot vote.
            if trial_training.empty or validation.empty:
                continue
            forecasts = self._learner.trial_forecasts(trial_training, validation)
            trials.append(_GroupTrial(actual=validation["y"], forecasts=forecasts))
        return trials

    def fit(self, train: pd.DataFrame, /) -> Self:
        """Choose one setting for every group, then refit each group on its rows.

        Returns:
            This forecaster.

        Raises:
            NothingToValidateError: No group has rows before and inside the
                last four target quarters.
        """
        origin = pd.Timestamp(train["target_date"].max())
        groups = company_groups(train, self._grouping)
        trials = self._trials(train, groups)
        if not trials:
            message = f"Training rows up to {origin.date()} span too few quarters"
            raise NothingToValidateError(message)
        errors = _pooled_errors(trials)
        setting = min(errors, key=errors.__getitem__)
        self._groups = groups
        self._fitted = {
            str(label): self._learner.fit(rows, setting)
            for label, rows in train.groupby(train["ticker"].map(groups), sort=False)
        }
        self._choices.append(
            Choice(
                origin=origin,
                training_rows=len(train),
                setting=setting,
                converged=all(fitted.converged for fitted in self._fitted.values()),
            )
        )
        return self

    def _labels(self, test: pd.DataFrame) -> pd.Series:
        # A held-out company has no training rows, but its sector is in its rows.
        if self._grouping in {Grouping.ALL, Grouping.SECTOR}:
            return test["ticker"].map(company_groups(test, self._grouping))
        return test["ticker"].map(self._groups)

    def predict(
        self, test: pd.DataFrame, /, **_already_applied: int | None
    ) -> pd.DataFrame:
        """Forecast each row with its group's model.

        Protocol B's ``history`` arrives in ``_already_applied``: the harness has
        already blanked the features a shorter history lacks.

        Returns:
            ``y_hat`` indexed like ``test``; NaN where it is not finite or the
            row's group has no model.
        """
        y_hat = pd.Series(np.nan, index=test.index)
        labels = self._labels(test)
        for label, fitted in self._fitted.items():
            rows = test[labels.eq(label)]
            if not rows.empty:
                y_hat[rows.index] = fitted.predict(rows)
        return pd.DataFrame({"y_hat": y_hat.where(np.isfinite(y_hat))})
