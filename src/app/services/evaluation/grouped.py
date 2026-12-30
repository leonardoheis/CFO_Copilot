from collections.abc import Callable, Mapping
from functools import partial
from typing import Final, Self

import pandas as pd

from app.data.sweep_store import SweepStore
from app.domain import Forecaster

HELD_OUT_GROUPS: Final = 10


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

    ``fits`` saves each group's fit at each origin, for the group's companies and
    for a later run. Give each model, target and horizon a folder of its own.

    Usage::

        fits = SweepStore(folder / "lstm_revenue_usd_m_h1")
        factory = partial(GroupedForecaster, model_factory, groups=groups, fits=fits)
        harness.evaluate_new_companies(factory, rows, panels=panels, task=task)
    """

    def __init__(
        self,
        factory: Callable[[], Forecaster],
        *,
        groups: pd.Series,
        fits: SweepStore,
    ) -> None:
        self._factory = factory
        self._groups = groups
        self._fits = fits
        self._train = pd.DataFrame()
        self._last_used: dict[str, Forecaster] = {}

    def fit(self, train: pd.DataFrame, /) -> Self:
        """Keep the rows: only ``predict`` learns which company is held out.

        Returns:
            This forecaster.
        """
        self._train = train
        self._last_used = {}
        return self

    def predict(
        self, test: pd.DataFrame, /, *, history: int | None = None
    ) -> pd.DataFrame:
        """Forecast one company at one origin, fitting its group's model if needed.

        Returns:
            The model's ``y_hat``, indexed like ``test``.
        """
        group = self._groups[test["ticker"].iloc[0]]
        origin = test["origin_date"].iloc[0]
        piece = f"group_{group}_{origin:%Y-%m-%d}"
        # The harness asks once per history: read the saved fit only the first time.
        if piece not in self._last_used:
            fit = partial(self._fit_without, group)
            self._last_used = {piece: self._fits.load_or_run(piece, fit)}
        return self._last_used[piece].predict(test, history=history)

    def _fit_without(self, group: int) -> Forecaster:
        in_group = self._train["ticker"].map(self._groups).eq(group)
        return self._factory().fit(self._train[~in_group])
