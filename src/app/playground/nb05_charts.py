"""NB05's charts, drawn from the report tables (spec R10)."""

from typing import Final

import matplotlib.pyplot as plt
import pandas as pd
import seaborn as sns
from matplotlib.figure import Figure

from app.playground.nb05_pieces import (
    LIGHTGBM_GROUPED,
    LSTM,
    OTHER_SEEDS,
    SCORED_SEED,
)
from app.playground.nb05_reports import BASELINE, ETS, LIGHTGBM

MODEL_ORDER: Final = [LSTM, LIGHTGBM, LIGHTGBM_GROUPED, ETS, BASELINE]


def _every_model(compared: pd.DataFrame) -> pd.DataFrame:
    """Put the LSTM and the models it is compared with one under the other.

    Returns:
        The rows of ``compared`` with ``model`` and ``mae`` of each of them.
    """
    lstm = compared.drop_duplicates([
        column for column in ("variable", "horizon", "history") if column in compared
    ]).assign(model=LSTM)
    others = compared.assign(model=compared["against"], mae=compared["against_mae"])
    models = pd.concat([lstm, others], ignore_index=True)
    return models.assign(
        model=pd.Categorical(
            models["model"],
            [model for model in MODEL_ORDER if model in set(models["model"])],
        )
    )


def _mae_lines(rows: pd.DataFrame, x: str, *, title: str) -> Figure:
    models = _every_model(rows)
    panels = sorted(models["horizon"].unique()) if x == "history" else [None]
    with sns.axes_style("whitegrid"):
        figure, axes = plt.subplots(
            1,
            len(panels),
            figsize=(4 * len(panels) + 2, 4),
            sharey=True,
            squeeze=False,
        )
        for axis, horizon in zip(axes[0], panels, strict=True):
            sns.lineplot(
                models if horizon is None else models[models["horizon"].eq(horizon)],
                x=x,
                y="mae",
                hue="model",
                style="model",
                markers=True,
                sort=False,
                legend=axis is axes[0][-1],
                ax=axis,
            )
            axis.set(
                title="" if horizon is None else f"h = {horizon}",
                xlabel=x.replace("history", "quarters of history"),
                ylabel="MAE",
            )
            if horizon is None:
                axis.set_xticks(sorted(models["horizon"].unique()))
        sns.move_legend(
            axes[0][-1], "center left", bbox_to_anchor=(1, 0.5), title="model"
        )
        figure.suptitle(title)
        figure.set_layout_engine("tight")
    return figure


def mae_by_horizon_figure(rows: pd.DataFrame, *, title: str) -> Figure:
    """Draw one target's Protocol A errors, every model on one chart.

    Returns:
        The figure.
    """
    return _mae_lines(rows, "horizon", title=title)


def mae_by_history_figure(rows: pd.DataFrame, *, title: str) -> Figure:
    """Draw one target's Protocol B errors, one panel per horizon.

    Returns:
        The figure.
    """
    return _mae_lines(rows, "history", title=title)


def seeds_figure(seeds: pd.DataFrame, *, title: str) -> Figure:
    """Draw one target's five seeds beside LightGBM (R7).

    Returns:
        The figure.
    """
    with sns.axes_style("whitegrid"):
        figure, axis = plt.subplots(figsize=(6, 4))
        for seed in (SCORED_SEED, *OTHER_SEEDS.values()):
            scored = seed == SCORED_SEED
            axis.scatter(
                seeds["horizon"],
                seeds[f"seed_{seed}"],
                color="C0" if scored else "0.6",
                zorder=3 if scored else 2,
                label=f"seed {seed}, scored" if scored else f"seed {seed}",
            )
        axis.plot(
            seeds["horizon"],
            seeds["lightgbm_mae"],
            color="C1",
            marker="_",
            markersize=16,
            linestyle="none",
            label=LIGHTGBM,
        )
        axis.set(
            title=title, xlabel="horizon", ylabel="MAE", xticks=sorted(seeds["horizon"])
        )
        axis.legend(loc="center left", bbox_to_anchor=(1, 0.5))
        figure.set_layout_engine("tight")
    return figure
