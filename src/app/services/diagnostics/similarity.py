from collections.abc import Callable, Mapping
from typing import Final, NamedTuple, cast

import numpy as np
import numpy.typing as npt
import pandas as pd
from pyrpca import rpca_pcp_ialm
from sklearn.decomposition import PCA

from app.data.dates import QUARTERS_PER_YEAR
from app.domain import TargetVariable
from app.services.diagnostics.correlation import pooled_yoy_changes
from app.services.diagnostics.models import DiagnosticsSettings
from app.services.diagnostics.series import SeriesDiagnostician, stl_remainder
from app.settings import RANDOM_SEED

type _Table = npt.NDArray[np.float64]

SHUFFLES: Final = 1_000
CHANCE_QUANTILE: Final = 0.95
LARGEST_SHOCKS: Final = 20
# A year-over-year change repeats each 2020 quarter with the opposite sign in 2021.
COVID_START: Final = pd.Timestamp("2020-03-31")
COVID_END: Final = pd.Timestamp("2021-12-31")


class SharedMovement(NamedTuple):
    """The movement most companies share, and how much chance alone would give."""

    explained: pd.Series
    chance_limit: pd.Series
    over_time: pd.Series
    weights: pd.Series

    @property
    def is_above_chance(self) -> bool:
        return bool(self.explained.iloc[0] > self.chance_limit.iloc[0])


def complete_changes(
    panels: Mapping[str, pd.DataFrame],
    *,
    variable: TargetVariable,
    start: str,
    end: str,
) -> pd.DataFrame:
    """Put the companies without a missing change side by side, on one scale.

    Returns:
        Quarters by companies, each company with mean 0 and standard deviation 1.
    """
    changes = (
        pooled_yoy_changes(panels, [variable.value])
        .pivot_table(
            index="date", columns="ticker", values=variable.value, dropna=False
        )
        .truncate(before=start, after=end)
        .dropna(axis="columns")
    )
    return (changes - changes.mean()) / changes.std(ddof=0)


def outside_covid(changes: pd.DataFrame) -> pd.DataFrame:
    return changes.loc[(changes.index < COVID_START) | (changes.index > COVID_END)]


def _without_own_shocks(values: _Table) -> _Table:
    # lambda = 1 / sqrt(longest side): the value of Candes et al. (2011).
    shared, _ = rpca_pcp_ialm(values, 1 / np.sqrt(max(values.shape)), verbose=False)
    return cast("_Table", shared)


def _explained(values: _Table) -> _Table:
    return cast(
        "_Table", PCA(random_state=RANDOM_SEED).fit(values).explained_variance_ratio_
    )


def _shifted_in_time(values: _Table, rng: np.random.Generator) -> _Table:
    """Move each company by its own number of quarters, the end joining the start.

    Returns:
        The same patterns, no longer on the same dates.
    """
    quarters, companies = values.shape
    rows = np.arange(quarters)[:, np.newaxis] - rng.integers(quarters, size=companies)
    return cast("_Table", np.take_along_axis(values, rows % quarters, axis=0))


def _movement(
    changes: pd.DataFrame, prepare: Callable[[_Table], _Table], shuffles: int
) -> SharedMovement:
    values = changes.to_numpy(dtype=np.float64)
    rng = np.random.default_rng(RANDOM_SEED)
    # Prepared after the shift, so chance goes through the same steps as the data.
    by_chance = [
        _explained(prepare(_shifted_in_time(values, rng))) for _ in range(shuffles)
    ]
    pca = PCA(random_state=RANDOM_SEED)
    scores = pca.fit_transform(prepare(values))
    first = pca.components_[0]
    # A component's sign is arbitrary: up means that most companies grow.
    direction = 1.0 if np.median(first) >= 0 else -1.0
    components = pd.RangeIndex(1, len(pca.explained_variance_ratio_) + 1)
    return SharedMovement(
        explained=pd.Series(pca.explained_variance_ratio_, index=components),
        chance_limit=pd.Series(
            np.quantile(by_chance, CHANCE_QUANTILE, axis=0), index=components
        ),
        over_time=pd.Series(direction * scores[:, 0], index=changes.index),
        weights=pd.Series(direction * first, index=changes.columns),
    )


def shared_movement(
    changes: pd.DataFrame, *, shuffles: int = SHUFFLES
) -> SharedMovement:
    """Find the main shared movement with PCA, beside what chance would give.

    Returns:
        Each component's share and chance limit; the first one over time, and
        each company's weight in it.
    """
    return _movement(changes, lambda values: values, shuffles)


def shared_movement_without_own_shocks(
    changes: pd.DataFrame, *, shuffles: int = SHUFFLES
) -> SharedMovement:
    """Repeat ``shared_movement`` on the shared part of a robust PCA.

    A quarter that is bad for every company is shared, so it stays: only
    ``outside_covid`` shows whether 2020 created the movement.

    Returns:
        The same results, without the shocks of single companies.
    """
    return _movement(changes, _without_own_shocks, shuffles)


class ChangeParts(NamedTuple):
    """Each change as a sum: what most companies share, its own, and shocks."""

    shared: pd.DataFrame
    own: pd.DataFrame
    shocks: pd.DataFrame


def split_into_parts(changes: pd.DataFrame) -> ChangeParts:
    """Split every change with a robust PCA and its first component.

    Returns:
        Three tables of the same shape, which add up to ``changes``.
    """
    without_shocks = _without_own_shocks(changes.to_numpy(dtype=np.float64))
    pca = PCA(n_components=1, random_state=RANDOM_SEED)
    shared = pd.DataFrame(
        pca.fit_transform(without_shocks) @ pca.components_,
        index=changes.index,
        columns=changes.columns,
    )
    shocks = changes - without_shocks
    return ChangeParts(shared=shared, own=changes - shared - shocks, shocks=shocks)


def levels_of(
    panels: Mapping[str, pd.DataFrame], *, variable: TargetVariable, like: pd.DataFrame
) -> pd.DataFrame:
    """Put the values themselves side by side, for the same quarters and companies.

    Returns:
        Quarters by companies, in the variable's own unit.
    """
    return pd.DataFrame({
        ticker: panels[str(ticker)].set_index("date")[variable.value].loc[like.index]
        for ticker in like.columns
    })


def example_companies(levels: pd.DataFrame) -> pd.Series:
    """Choose four different companies to explain the parts of a series.

    Returns:
        The ticker for each reason, chosen by NB01's STL settings.
    """
    settings = DiagnosticsSettings()
    diagnostician = SeriesDiagnostician(settings=settings)
    scores = pd.DataFrame(
        {
            ticker: [
                *diagnostician.seasonal_and_trend_strength(values),
                np.abs(stl_remainder(values, settings.seasonal_period)).max()
                / values.std(),
            ]
            for ticker, values in levels.items()
        },
        index=["seasonal", "trend", "shock"],
    ).T
    rankings = {
        "most seasonal": scores["seasonal"],
        "least seasonal": -scores["seasonal"],
        "strongest trend": scores["trend"],
        "largest shock": scores["shock"],
    }
    chosen: dict[str, str] = {}
    for reason, ranking in rankings.items():
        chosen[reason] = str(ranking.drop(list(chosen.values())).idxmax())
    return pd.Series(chosen, name="ticker")


def own_shocks(changes: pd.DataFrame, *, largest: int = LARGEST_SHOCKS) -> pd.DataFrame:
    """List the largest changes that belong to one company alone.

    Returns:
        ``ticker, date, size``, the largest first, in standard deviations.
    """
    return (
        split_into_parts(changes)
        .shocks.rename_axis(index="date", columns="ticker")
        .melt(ignore_index=False, value_name="size")
        .reset_index()[["ticker", "date", "size"]]
        .sort_values("size", key=abs, ascending=False)
        .head(largest)
        .reset_index(drop=True)
    )


def in_outlier_register(
    shocks: pd.DataFrame, register: pd.DataFrame, *, variable: TargetVariable
) -> pd.Series:
    """Tell which shocks NB01's outlier register already has.

    The register scores changes between quarters. One of them stays in the
    year-over-year change for four quarters, so any entry of those four counts.

    Returns:
        One boolean per shock.
    """
    entries = register.loc[
        register["column"] == variable.value, ["ticker", "date"]
    ].drop_duplicates()
    registered = {
        (ticker, date + pd.offsets.QuarterEnd(later))
        for ticker, date in zip(
            entries["ticker"], pd.to_datetime(entries["date"]), strict=True
        )
        for later in range(QUARTERS_PER_YEAR)
    }
    return pd.Series(
        [
            pair in registered
            for pair in zip(shocks["ticker"], shocks["date"], strict=True)
        ],
        index=shocks.index,
    )
