"""NB01c's graphics. Each function styles its own figure and returns it."""

from collections.abc import Mapping, Sequence
from typing import Final, cast

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns
from matplotlib.axes import Axes
from matplotlib.figure import Figure
from matplotlib.lines import Line2D
from matplotlib.ticker import PercentFormatter

from app.services.diagnostics.models import DiagnosticsSettings
from app.services.diagnostics.series import stl_components
from app.services.diagnostics.similarity import (
    COVID_END,
    COVID_START,
    ChangeParts,
    SharedMovement,
)
from app.services.diagnostics.similarity_maps import CompanyMap

_STYLE: Final = "whitegrid"
_SMALL_CHARTS_PER_ROW: Final = 8
# Beyond 3 standard deviations every cell has the same colour, so one shock does
# not wash out the others.
_COLOUR_LIMIT: Final = 3
_COMPONENTS_SHOWN: Final = 10
# A sector has its own colour and marker: nine colours alone are hard to tell apart.
_MARKERS: Final = ("o", "s", "^", "D", "v", "P", "X", "*", "<", ">")


def _by_sector(sectors: pd.Series, tickers: pd.Index) -> pd.Series:
    names = sectors.loc[tickers].astype(str)
    return names.sort_index().sort_values(kind="stable")


def _sector_colours(sectors: pd.Series) -> dict[str, tuple[float, float, float]]:
    names = sorted(sectors.astype(str).unique())
    return dict(zip(names, sns.color_palette("tab10", len(names)), strict=True))


def _shade_covid(axes: Axes) -> None:
    # matplotlib converts dates by itself; its types accept only numbers.
    start, end = cast("float", COVID_START), cast("float", COVID_END)
    axes.axvspan(start, end, color="orange", alpha=0.2, linewidth=0)


def _finished(figure: Figure, title: str) -> Figure:
    figure.suptitle(title, x=0.01, ha="left", fontweight="bold")
    figure.set_layout_engine("tight")
    return figure


def every_series(levels: pd.DataFrame, sectors: pd.Series, *, title: str) -> Figure:
    ordered = _by_sector(sectors, levels.columns)
    colours = _sector_colours(ordered)
    rows = int(np.ceil(len(ordered) / _SMALL_CHARTS_PER_ROW))
    with sns.axes_style(_STYLE):
        figure, grid = plt.subplots(
            rows, _SMALL_CHARTS_PER_ROW, figsize=(18, 1.7 * rows + 0.6), squeeze=False
        )
        for axes, (ticker, sector) in zip(grid.flat, ordered.items(), strict=False):
            axes.plot(levels.index, levels[ticker], color=colours[sector], linewidth=1)
            axes.set_title(f"{ticker} ({sector})", fontsize=7)
            axes.tick_params(labelsize=5)
        for axes in grid.flat[len(ordered) :]:
            axes.set_visible(False)
    return _finished(figure, title)


def changes_heatmap(changes: pd.DataFrame, sectors: pd.Series, *, title: str) -> Figure:
    ordered = _by_sector(sectors, changes.columns)
    table = changes[ordered.index].T
    table.columns = pd.Index([f"{date.year} Q{date.quarter}" for date in changes.index])
    with sns.axes_style("white"):
        figure, axes = plt.subplots(figsize=(15, 0.2 * len(ordered) + 1.5))
        sns.heatmap(
            table,
            cmap="RdBu",
            center=0,
            vmin=-_COLOUR_LIMIT,
            vmax=_COLOUR_LIMIT,
            xticklabels=4,
            yticklabels=1,
            cbar_kws={"label": "red: below its average, blue: above"},
            ax=axes,
        )
        axes.tick_params(axis="y", labelsize=6, rotation=0)
        axes.set(xlabel="", ylabel="")
        for sector in ordered.unique():
            row = int(np.argmax(ordered == sector))
            axes.axhline(row, color="black", linewidth=0.8)
            axes.annotate(
                sector,
                (0, row),
                xytext=(-38, -2),
                textcoords="offset points",
                ha="right",
                va="top",
                fontsize=7,
            )
    return _finished(figure, title)


def decomposed_examples(
    levels: pd.DataFrame, examples: pd.Series, *, title: str
) -> Figure:
    period = DiagnosticsSettings().seasonal_period
    with sns.axes_style(_STYLE):
        figure, grid = plt.subplots(
            4, len(examples), figsize=(4.2 * len(examples), 7), sharex=True
        )
        for column, (reason, ticker) in enumerate(examples.items()):
            parts = stl_components(levels[ticker], period)
            parts.insert(0, "level", levels[ticker])
            for axes, (part, values) in zip(
                grid[:, column], parts.items(), strict=True
            ):
                axes.plot(values.index, values, color="steelblue", linewidth=1.2)
                if column == 0:
                    axes.set_ylabel(str(part))
            grid[0, column].set_title(f"{ticker}: {reason}")
    return _finished(figure, title)


def explained_share(movement: SharedMovement, *, title: str) -> Figure:
    explained = movement.explained.head(_COMPONENTS_SHOWN)
    limit = movement.chance_limit.head(_COMPONENTS_SHOWN)
    with sns.axes_style(_STYLE):
        figure, axes = plt.subplots(figsize=(8, 4))
        axes.bar(explained.index, explained, color="steelblue", label="the data")
        axes.plot(
            limit.index,
            limit,
            color="firebrick",
            marker="o",
            label="limit: 95 % of the shuffled tables stay below",
        )
        axes.yaxis.set_major_formatter(PercentFormatter(1.0))
        axes.set(
            xlabel="component",
            ylabel="share of all the changes",
            xticks=list(explained.index),
        )
        axes.legend()
    return _finished(figure, title)


def _in_the_direction_of(reference: pd.Series, movement: pd.Series) -> pd.Series:
    # PCA gives each movement an arbitrary sign; opposite signs would look different.
    return -movement if reference.corr(movement) < 0 else movement


def movements_over_time(
    movements: Mapping[str, SharedMovement], *, title: str
) -> Figure:
    reference = next(iter(movements.values())).over_time
    with sns.axes_style(_STYLE):
        figure, axes = plt.subplots(figsize=(12, 4))
        for label, movement in movements.items():
            line = _in_the_direction_of(reference, movement.over_time)
            # Reindexed so that quarters left out show as a gap, not as a line.
            scaled = (line / line.std()).reindex(reference.index)
            axes.plot(scaled.index, scaled, label=label, linewidth=1.5)
        _shade_covid(axes)
        axes.axhline(0, color="black", linewidth=0.5)
        axes.set_ylabel("standard deviations")
        axes.legend()
    return _finished(figure, title)


def company_weights(
    movement: SharedMovement, sectors: pd.Series, *, title: str
) -> Figure:
    names = sectors.loc[movement.weights.index].astype(str).rename("sector")
    table = pd.concat([movement.weights.rename("weight"), names], axis=1)
    table = table.sort_values(["sector", "weight"])
    colours = _sector_colours(names)
    with sns.axes_style(_STYLE):
        figure, axes = plt.subplots(figsize=(8, 0.19 * len(table) + 1.2))
        for sector, group in table.groupby("sector"):
            axes.barh(
                group.index, group["weight"], color=colours[str(sector)], label=sector
            )
        axes.axvline(0, color="black", linewidth=0.8)
        axes.tick_params(axis="y", labelsize=6)
        axes.margins(y=0.01)
        axes.set_xlabel("weight in the shared movement")
        axes.legend(fontsize=7)
    return _finished(figure, title)


def example_parts(parts: ChangeParts, examples: pd.Series, *, title: str) -> Figure:
    colours = {"shared": "steelblue", "own": "silver", "shocks": "firebrick"}
    with sns.axes_style(_STYLE):
        figure, grid = plt.subplots(
            len(examples),
            1,
            figsize=(12, 2.4 * len(examples)),
            sharex=True,
            squeeze=False,
        )
        for axes, (reason, ticker) in zip(grid[:, 0], examples.items(), strict=True):
            for part, table in parts._asdict().items():
                axes.plot(table.index, table[ticker], color=colours[part], label=part)
            axes.set_title(f"{ticker}: {reason}")
            axes.set_ylabel("std. deviations")
        grid[0, 0].legend(ncols=3, fontsize=8)
    return _finished(figure, title)


def maps_by_sector(
    maps: Sequence[CompanyMap], sectors: pd.Series, *, title: str
) -> Figure:
    names = sectors.loc[maps[0].points.index].astype(str)
    colours = _sector_colours(names)
    markers = dict(zip(colours, _MARKERS, strict=False))
    with sns.axes_style("white"):
        figure, grid = plt.subplots(
            1, len(maps), figsize=(6.2 * len(maps), 6.4), squeeze=False
        )
        for axes, company_map in zip(grid[0], maps, strict=True):
            for ticker, x, y in company_map.points.itertuples():
                sector = names[ticker]
                axes.scatter(x, y, color=colours[sector], marker=markers[sector], s=45)
                axes.annotate(
                    str(ticker),
                    (x, y),
                    xytext=(4, 3),
                    textcoords="offset points",
                    fontsize=6,
                )
            axes.set_title(
                f"{company_map.method} "
                f"(close neighbours kept: {company_map.trustworthiness:.0%})".replace(
                    "%", " %"
                )
            )
            # The axes of these maps have no unit; only who is near whom counts.
            axes.set(xticks=[], yticks=[])
        handles = [
            Line2D([], [], color=colour, marker=markers[sector], linestyle="")
            for sector, colour in colours.items()
        ]
        figure.legend(
            handles, list(colours), loc="outside lower center", ncols=5, fontsize=8
        )
        figure.suptitle(title, x=0.01, ha="left", fontweight="bold")
        # "outside" legends need the constrained layout, not the tight one.
        figure.set_layout_engine("constrained")
    return figure


def pair_series(changes: pd.DataFrame, pairs: pd.DataFrame, *, title: str) -> Figure:
    with sns.axes_style(_STYLE):
        figure, grid = plt.subplots(
            len(pairs), 1, figsize=(12, 2.8 * len(pairs)), sharex=True, squeeze=False
        )
        for axes, (kind, left, right) in zip(
            grid[:, 0], pairs[["left", "right"]].itertuples(), strict=True
        ):
            axes.plot(changes.index, changes[left], label=left)
            axes.plot(changes.index, changes[right], label=right)
            axes.set_title(f"{kind}: {left} and {right}")
            axes.set_ylabel("std. deviations")
            axes.legend(fontsize=8)
    return _finished(figure, title)
