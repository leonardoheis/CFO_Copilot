from typing import Final

import matplotlib.pyplot as plt
import pandas as pd
import seaborn as sns
from matplotlib.figure import Figure

_STYLE: Final = "whitegrid"


def mae_by_sector_figure(by_sector: pd.DataFrame, *, title: str) -> Figure:
    """One heatmap per model: MAE by sector and horizon, on one colour scale.

    ``by_sector`` holds ``model, sector, horizon, mae`` for one target.

    Returns:
        The figure, one panel per model in the order they appear.
    """
    models = list(dict.fromkeys(by_sector["model"]))
    with sns.axes_style(_STYLE):
        figure, axes = plt.subplots(
            1,
            len(models),
            figsize=(4 * len(models), 5),
            sharey=True,
            squeeze=False,
        )
        for panel, model in zip(axes[0], models, strict=True):
            table = by_sector[by_sector["model"] == model].pivot_table(
                index="sector", columns="horizon", values="mae"
            )
            sns.heatmap(
                table,
                annot=True,
                fmt=".3f",
                cmap="viridis",
                vmin=by_sector["mae"].min(),
                vmax=by_sector["mae"].max(),
                cbar=False,
                ax=panel,
            )
            panel.set(title=model, xlabel="horizon", ylabel="")
        # Long sector names are drawn wider than measured, under the heatmap.
        axes[0][0].tick_params(axis="y", pad=12)
        figure.suptitle(title)
        figure.set_layout_engine("tight")
    return figure


def coverage_reliability_figure(pooled: pd.DataFrame, *, title: str) -> Figure:
    """Empirical coverage by horizon, one panel per model, one colour per level.

    ``pooled`` holds ``model, horizon, level, coverage``; a dashed line marks
    each nominal level, so a line above it over-covers.

    Returns:
        The figure, one panel per model in the order they appear.
    """
    models = list(dict.fromkeys(pooled["model"]))
    levels = sorted(pooled["level"].unique())
    colours = dict(zip(levels, sns.color_palette(n_colors=len(levels)), strict=True))
    with sns.axes_style(_STYLE):
        figure, axes = plt.subplots(
            1, len(models), figsize=(4 * len(models), 4), sharey=True, squeeze=False
        )
        for panel, model in zip(axes[0], models, strict=True):
            sns.lineplot(
                pooled[pooled["model"] == model],
                x="horizon",
                y="coverage",
                hue="level",
                palette=colours,
                marker="o",
                errorbar=("pi", 100),
                legend=model == models[-1],
                ax=panel,
            )
            for level, colour in colours.items():
                panel.axhline(level, color=colour, linestyle="--", linewidth=1)
            panel.set(
                title=model,
                xlabel="horizon",
                ylabel="empirical coverage",
                xticks=sorted(pooled["horizon"].unique()),
            )
        sns.move_legend(
            axes[0][-1], "center left", bbox_to_anchor=(1, 0.5), title="nominal level"
        )
        # Protocol B scores a horizon once per history: a line is then a mean.
        if pooled.duplicated(["model", "horizon", "level"]).any():
            figure.supxlabel("line: mean; shaded: range over the histories")
        figure.suptitle(title)
        figure.set_layout_engine("tight")
    return figure


def error_by_history_figure(pooled: pd.DataFrame, *, title: str) -> Figure:
    """Protocol B MAE against the quarters of history, one panel per horizon.

    ``pooled`` holds ``model, horizon, history, mae``, with the histories
    in the order they should read, shortest first.

    Returns:
        The figure.
    """
    horizons = sorted(pooled["horizon"].unique())
    with sns.axes_style(_STYLE):
        figure, axes = plt.subplots(
            1, len(horizons), figsize=(4 * len(horizons), 4), sharey=True, squeeze=False
        )
        for panel, horizon in zip(axes[0], horizons, strict=True):
            sns.lineplot(
                pooled[pooled["horizon"] == horizon],
                x="history",
                y="mae",
                hue="model",
                marker="o",
                sort=False,
                legend=horizon == horizons[-1],
                ax=panel,
            )
            panel.set(
                title=f"h = {horizon}", xlabel="quarters of history", ylabel="MAE"
            )
        figure.suptitle(title)
        figure.set_layout_engine("tight")
    return figure
