from collections.abc import Callable, Mapping
from typing import Final, Self

import pandas as pd

from app.domain import Forecaster

HELD_OUT_GROUPS: Final = 10

# Each group's fit at each origin, shared by the group's companies.
type GroupFits = dict[tuple[int, pd.Timestamp], Forecaster]


def held_out_groups(
    panels: Mapping[str, pd.DataFrame], *, n_groups: int = HELD_OUT_GROUPS
) -> pd.Series:
    """Deal the companies, sorted by sector and ticker, into groups (NB05 R4).

    Returns:
        The group's number, from 1, indexed by ticker.
    """
    by_sector = sorted(
        panels, key=lambda ticker: (panels[ticker]["sector"].iloc[0], ticker)
    )
    return pd.Series(
        [position % n_groups + 1 for position in range(len(by_sector))],
        index=by_sector,
    )


class GroupedForecaster:
    """Forecast a held-out company with a model that never saw its group.

    Share ``fits`` among the forecasters of one target and horizon.

    Usage::

        fits: GroupFits = {}
        factory = partial(GroupedForecaster, model_factory, groups=groups, fits=fits)
        harness.evaluate_new_companies(factory, rows, panels=panels, task=task)
    """

    def __init__(
        self,
        factory: Callable[[], Forecaster],
        *,
        groups: pd.Series,
        fits: GroupFits,
    ) -> None:
        self._factory = factory
        self._groups = groups
        self._fits = fits
        self._train = pd.DataFrame()

    def fit(self, train: pd.DataFrame, /) -> Self:
        """Keep the rows: only ``predict`` learns which company is held out.

        Returns:
            This forecaster.
        """
        self._train = train
        return self

    def predict(
        self, test: pd.DataFrame, /, *, history: int | None = None
    ) -> pd.DataFrame:
        """Forecast one company at one origin, fitting its group's model if needed.

        Returns:
            The model's ``y_hat``, indexed like ``test``.
        """
        group = self._groups[test["ticker"].iloc[0]]
        key = (group, test["origin_date"].iloc[0])
        if key not in self._fits:
            in_group = self._train["ticker"].map(self._groups).eq(group)
            self._fits[key] = self._factory().fit(self._train[~in_group])
        return self._fits[key].predict(test, history=history)
